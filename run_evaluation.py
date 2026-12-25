import argparse
import contextlib
import io
import json
import re
import time
from datetime import datetime
from pathlib import Path
from unittest import mock

import agent_loop
import agent_runner
import gemini_client
import schema_retrieval
import sql_generation
from configuration import EVALUATION_DATABASE_NAME, EVALUATION_SECONDS_BETWEEN_QUESTIONS, MODEL_NAME
from connection_manager import obtain_working_connection
from custom_errors import DailyQuotaExhaustedError
from evaluation_scoring import score_case
from logging_setup import get_logger, setup_logging
from query_approval import set_query_approval_function
from query_log import clear_executed_queries, read_executed_queries
from session_state import remember_last_database_name

evaluation_logger = get_logger("run_evaluation")

CASES_FILE_PATH = Path(__file__).parent / "eval_cases.json"
REPORTS_DIRECTORY = Path(__file__).parent / "evaluation_reports"
STEP_LINE_PATTERN = re.compile(r"\[step \d+\] (\w+)\(")

call_counter = {"gemini_calls": 0, "embedding_calls": 0}
evaluation_settings = {"database_name": EVALUATION_DATABASE_NAME, "cases_file_path": CASES_FILE_PATH}
recorded_queries = []


def load_evaluation_cases():
    cases_file_path = evaluation_settings["cases_file_path"]
    try:
        return json.loads(cases_file_path.read_text(encoding="utf-8"))
    except FileNotFoundError as missing_file_error:
        raise RuntimeError(f"Could not find {cases_file_path.name}.") from missing_file_error
    except json.JSONDecodeError as parse_error:
        raise RuntimeError(f"{cases_file_path.name} is not valid JSON: {parse_error}") from parse_error


def select_cases(all_cases, only_ids_text):
    if not only_ids_text:
        return all_cases
    try:
        wanted_ids = {int(case_id) for case_id in only_ids_text.split(",")}
    except ValueError as parse_error:
        raise RuntimeError("--only must be a comma-separated list of case numbers, such as 1,2,16.") from parse_error
    selected_cases = [case for case in all_cases if case["id"] in wanted_ids]
    if not selected_cases:
        raise RuntimeError("None of the requested case numbers exist.")
    return selected_cases


def build_counting_wrapper(original_function, counter_name="gemini_calls"):
    def counting_function(*arguments, **keyword_arguments):
        call_counter[counter_name] += 1
        return original_function(*arguments, **keyword_arguments)

    return counting_function


def install_call_counter():
    for module_to_count in (agent_runner, agent_loop, sql_generation):
        module_to_count.send_request_with_retries = build_counting_wrapper(module_to_count.send_request_with_retries)
    schema_retrieval.send_embedding_request_with_retries = build_counting_wrapper(
        schema_retrieval.send_embedding_request_with_retries, "embedding_calls"
    )


def approve_and_record_query(validated_query):
    recorded_queries.append(validated_query)
    return True


def choose_conversation_runner(mode_name):
    if mode_name == "agent":
        return agent_runner.run_agent_conversation
    return agent_loop.run_tool_calling_conversation


def check_evaluation_database_is_reachable():
    try:
        database_connection = obtain_working_connection(evaluation_settings["database_name"])
    except Exception as connection_error:
        raise RuntimeError(
            f"Could not connect to '{evaluation_settings['database_name']}': {connection_error}"
        ) from connection_error
    database_connection.close()


def run_question_capturing_output(conversation_runner, question_text, conversation_history):
    captured_output = io.StringIO()
    try:
        with contextlib.redirect_stdout(captured_output), mock.patch("builtins.input", side_effect=EOFError):
            return conversation_runner(question_text, conversation_history), None, captured_output.getvalue()
    except (KeyboardInterrupt, DailyQuotaExhaustedError):
        raise
    except Exception as run_error:
        evaluation_logger.error("question failed: %r", str(run_error))
        return str(run_error), "ERROR", captured_output.getvalue()


def run_single_case(conversation_runner, case):
    remember_last_database_name(evaluation_settings["database_name"])
    recorded_queries.clear()
    clear_executed_queries()
    gemini_client.retry_events.clear()
    call_counter["gemini_calls"] = 0
    call_counter["embedding_calls"] = 0
    started_at = time.time()
    conversation_history = []
    captured_text = ""
    for previous_question in case.get("previous_questions", []):
        previous_answer, previous_error, previous_captured_text = run_question_capturing_output(
            conversation_runner, previous_question, conversation_history
        )
        captured_text += previous_captured_text
        if previous_error:
            break
        conversation_history.append((previous_question, previous_answer))
    if case.get("previous_questions") and len(conversation_history) < len(case["previous_questions"]):
        answer_text, error_status = previous_answer, "ERROR"
    else:
        answer_text, error_status, final_captured_text = run_question_capturing_output(
            conversation_runner, case["question"], conversation_history
        )
        captured_text += final_captured_text
    if error_status:
        status, reason = "ERROR", answer_text
    else:
        passed, reason = score_case(case, answer_text, read_executed_queries())
        status = "PASS" if passed else "FAIL"
    return {
        "id": case["id"],
        "question": case["question"],
        "kind": case["kind"],
        "status": status,
        "reason": reason,
        "answer": answer_text,
        "queries": list(recorded_queries),
        "executed_queries": read_executed_queries(),
        "tools_used": STEP_LINE_PATTERN.findall(captured_text),
        "gemini_calls": call_counter["gemini_calls"],
        "embedding_calls": call_counter["embedding_calls"],
        "has_number_warning": "warning: these numbers" in answer_text.lower(),
        "retries": list(gemini_client.retry_events),
        "seconds": round(time.time() - started_at, 1),
    }


def build_retry_label(result):
    retry_events = result["retries"]
    if not retry_events:
        return ""
    status_codes = ",".join(str(retry_event["status_code"]) for retry_event in retry_events)
    return f"  [retried {len(retry_events)}x after HTTP {status_codes}]"


def print_case_progress(case_position, total_cases, result):
    print(
        f"[{case_position:>2}/{total_cases}] {result['status']:<5} {result['kind']:<10} "
        f"{result['gemini_calls']} calls {result['seconds']:>5}s  {result['question']}"
        f"{build_retry_label(result)}"
    )


def run_all_cases(conversation_runner, cases, pause_seconds):
    results = []
    try:
        for case_position, case in enumerate(cases, start=1):
            result = run_single_case(conversation_runner, case)
            results.append(result)
            evaluation_logger.info("case %s finished: %s", result["id"], result["status"])
            print_case_progress(case_position, len(cases), result)
            if case_position < len(cases):
                time.sleep(pause_seconds)
    except KeyboardInterrupt:
        print("\nStopped early. Scoring the questions completed so far.")
    except DailyQuotaExhaustedError as quota_error:
        evaluation_logger.error("evaluation stopped early: %r", str(quota_error))
        print(f"\n{quota_error}\nStopped early. Scoring the questions completed so far.")
    return results


def count_by_status(results, status_name):
    return sum(1 for result in results if result["status"] == status_name)


def print_failures(results):
    for result in results:
        if result["status"] == "PASS":
            continue
        print(f"\nCase {result['id']} {result['status']}: {result['question']}")
        print(f"  reason: {result['reason'][:200]}")
        print(f"  answer: {result['answer'][:300]}")
        for query_text in result["executed_queries"]:
            print(f"  sql:    {query_text[:200]}")


def print_summary(results):
    if not results:
        print("No results to summarize.")
        return
    total_calls = sum(result["gemini_calls"] for result in results)
    print(f"\nPASS {count_by_status(results, 'PASS')}  FAIL {count_by_status(results, 'FAIL')}  "
          f"ERROR {count_by_status(results, 'ERROR')}  of {len(results)}")
    print(f"Gemini calls: {total_calls} total, {total_calls / len(results):.1f} per question")
    print(f"Embedding calls: {sum(result['embedding_calls'] for result in results)} total")
    print(f"Answers with an unverified-number warning: {sum(1 for result in results if result['has_number_warning'])}")
    total_retries = sum(len(result["retries"]) for result in results)
    total_waiting_seconds = sum(retry_event["wait_seconds"] for result in results for retry_event in result["retries"])
    print(f"Retries after HTTP errors: {total_retries} ({total_waiting_seconds} s spent waiting)")
    print_failures(results)


def save_report(results, mode_name, model_name, retrieval_setting):
    try:
        REPORTS_DIRECTORY.mkdir(exist_ok=True)
        report_path = REPORTS_DIRECTORY / f"{datetime.now():%Y%m%d_%H%M%S}_{mode_name}_{model_name}_retrieval-{retrieval_setting}.json"
        report_path.write_text(
            json.dumps({"mode": mode_name, "model": model_name, "retrieval": retrieval_setting, "results": results}, indent=2),
            encoding="utf-8",
        )
        return report_path
    except OSError as write_error:
        raise RuntimeError(f"Could not save the report: {write_error}") from write_error


def parse_arguments():
    argument_parser = argparse.ArgumentParser(description="Run the evaluation set against the agent.")
    argument_parser.add_argument("--mode", choices=("agent", "router"), default="agent")
    argument_parser.add_argument("--model", default=MODEL_NAME)
    argument_parser.add_argument("--only", default="")
    argument_parser.add_argument("--pause", type=float, default=EVALUATION_SECONDS_BETWEEN_QUESTIONS)
    argument_parser.add_argument("--timeout", type=float, default=None)
    argument_parser.add_argument("--retrieval", choices=("on", "off"), default="on")
    argument_parser.add_argument("--database", default=EVALUATION_DATABASE_NAME)
    argument_parser.add_argument("--cases", default=CASES_FILE_PATH.name)
    return argument_parser.parse_args()


def run_evaluation():
    arguments = parse_arguments()
    setup_logging()
    try:
        evaluation_settings["database_name"] = arguments.database
        evaluation_settings["cases_file_path"] = Path(__file__).parent / arguments.cases
        cases = select_cases(load_evaluation_cases(), arguments.only)
        gemini_client.MODEL_NAME = arguments.model
        agent_runner.SCHEMA_RETRIEVAL_ENABLED = arguments.retrieval == "on"
        if arguments.timeout:
            gemini_client.REQUEST_TIMEOUT_MILLISECONDS = int(arguments.timeout * 1000)
            gemini_client.client = gemini_client.create_gemini_client()
        check_evaluation_database_is_reachable()
    except RuntimeError as setup_error:
        evaluation_logger.error("setup failed: %r", str(setup_error))
        print(setup_error)
        return
    install_call_counter()
    set_query_approval_function(approve_and_record_query)
    timeout_seconds = gemini_client.REQUEST_TIMEOUT_MILLISECONDS / 1000
    print(f"Running {len(cases)} cases in {arguments.mode} mode with model {arguments.model}, schema retrieval {arguments.retrieval}, request timeout {timeout_seconds:g} s\n")
    evaluation_logger.info("evaluation started with %s cases, queries are approved automatically", len(cases))
    results = run_all_cases(choose_conversation_runner(arguments.mode), cases, arguments.pause)
    print_summary(results)
    try:
        print(f"\nReport saved to {save_report(results, arguments.mode, arguments.model, arguments.retrieval)}")
    except RuntimeError as save_error:
        print(save_error)


if __name__ == "__main__":
    run_evaluation()