import tempfile
from pathlib import Path
from unittest import mock

import agent_runner
import query_approval
from configuration import LOG_FILE_NAME, LOG_VALUE_MAXIMUM_CHARACTERS
from logging_setup import remove_log_file_handlers, setup_logging, shorten_for_log

SECRET_ANSWER_TEXT = "Asha Rao lives in India"


def build_fake_response(tool_name, tool_arguments):
    function_call = mock.MagicMock()
    function_call.name = tool_name
    function_call.args = tool_arguments
    function_call.id = "call-1"
    model_response = mock.MagicMock()
    model_response.function_calls = [function_call]
    return model_response


def read_log_text(temporary_directory):
    return (temporary_directory / LOG_FILE_NAME).read_text(encoding="utf-8")


def check_question_tool_and_status_are_logged(temporary_directory):
    model_responses = [
        build_fake_response("list_tables", {"database_name": "eval_shop_db"}),
        build_fake_response("final_answer", {"answer": SECRET_ANSWER_TEXT, "answers_exact_question": True}),
    ]
    with mock.patch.object(agent_runner, "build_schema_search_text", return_value=""), \
            mock.patch.object(agent_runner, "read_last_database_name", return_value="eval_shop_db"), \
            mock.patch.object(agent_runner, "request_agent_response", side_effect=model_responses), \
            mock.patch.object(agent_runner, "run_non_terminal_tool", return_value="customers"), \
            mock.patch.object(agent_runner, "SHOW_AGENT_STEPS", False), \
            mock.patch.object(agent_runner.types, "Content"):
        agent_runner.run_agent_conversation("List the tables")
    log_text = read_log_text(temporary_directory)
    expected_texts = ("question: 'List the tables'", "step 1: tool list_tables", "finished: answered")
    return all(text in log_text for text in expected_texts) and SECRET_ANSWER_TEXT not in log_text


def check_approval_decision_is_logged(temporary_directory):
    with mock.patch.object(query_approval, "approval_function", return_value=False):
        query_approval.request_query_approval("SELECT 1")
    return "query not approved" in read_log_text(temporary_directory)


def check_long_values_are_shortened(temporary_directory):
    return len(shorten_for_log("x" * 5000)) == LOG_VALUE_MAXIMUM_CHARACTERS


if __name__ == "__main__":
    test_scenarios = [
        ("question, tool call and status are logged without the answer text", check_question_tool_and_status_are_logged),
        ("a refused approval is logged", check_approval_decision_is_logged),
        ("long values are shortened", check_long_values_are_shortened),
    ]
    for scenario_name, check_scenario in test_scenarios:
        with tempfile.TemporaryDirectory() as temporary_directory_name:
            setup_logging(Path(temporary_directory_name))
            is_passing = check_scenario(Path(temporary_directory_name))
            remove_log_file_handlers()
        print("OK  " if is_passing else "FAIL", scenario_name)
