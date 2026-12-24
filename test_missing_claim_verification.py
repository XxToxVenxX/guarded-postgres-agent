from types import SimpleNamespace
from unittest import mock

import agent_runner

LIMITATION_ARGUMENTS = {
    "answer": "There is no table for 2022.",
    "answers_exact_question": False,
    "limitation_note": "No 2022 table exists.",
}
NORMAL_ARGUMENTS = {"answer": "There are many orders.", "answers_exact_question": True}
FULL_TABLE_LIST_TEXT = "Tables in 'db': orders_2023, orders_2024, orders_2025"


def build_fake_response(function_name, arguments, call_id="call-1"):
    function_call = SimpleNamespace(name=function_name, args=arguments, id=call_id)
    return SimpleNamespace(function_calls=[function_call], candidates=[SimpleNamespace(content="model content")])


def run_scenario(fake_responses, schema_search_text="cards text", list_tables_result=FULL_TABLE_LIST_TEXT):
    list_tables_mock = mock.Mock(side_effect=list_tables_result if isinstance(list_tables_result, Exception) else None,
                                 return_value=None if isinstance(list_tables_result, Exception) else list_tables_result)
    request_mock = mock.Mock(side_effect=fake_responses)
    with mock.patch.object(agent_runner, "request_agent_response", request_mock), \
            mock.patch.object(agent_runner, "build_schema_search_text", return_value=schema_search_text), \
            mock.patch.object(agent_runner, "execute_list_tables_tool", list_tables_mock), \
            mock.patch.object(agent_runner, "read_last_database_name", return_value="db"), \
            mock.patch.object(agent_runner, "SHOW_AGENT_STEPS", False):
        answer_text = agent_runner.run_agent_conversation("How many orders were placed in 2022?")
    return answer_text, request_mock.call_count, list_tables_mock.call_count


def report_result(scenario_name, is_passing):
    print(f"{'OK  ' if is_passing else 'FAIL'} {scenario_name}")


def run_all_scenarios():
    answer_text, request_count, list_count = run_scenario(
        [build_fake_response("final_answer", LIMITATION_ARGUMENTS), build_fake_response("final_answer", LIMITATION_ARGUMENTS)]
    )
    report_result(
        "limitation without a schema check triggers one table-list check, then is accepted",
        request_count == 2 and list_count == 1 and "no table for 2022" in answer_text,
    )

    answer_text, request_count, list_count = run_scenario(
        [
            build_fake_response("list_tables", {"database_name": "db"}),
            build_fake_response("final_answer", LIMITATION_ARGUMENTS),
        ]
    )
    report_result(
        "limitation after the model already called list_tables is accepted without a second check",
        request_count == 2 and list_count == 1,
    )

    answer_text, request_count, list_count = run_scenario([build_fake_response("final_answer", NORMAL_ARGUMENTS)])
    report_result("a normal answer is accepted at once", request_count == 1 and list_count == 0)

    answer_text, request_count, list_count = run_scenario(
        [build_fake_response("final_answer", LIMITATION_ARGUMENTS)], list_tables_result=RuntimeError("no connection")
    )
    report_result(
        "if the table-list check fails the original answer is accepted",
        request_count == 1 and list_count == 1 and "no table for 2022" in answer_text,
    )

    answer_text, request_count, list_count = run_scenario(
        [build_fake_response("final_answer", LIMITATION_ARGUMENTS)], schema_search_text=""
    )
    report_result("without schema cards no extra check is made", request_count == 1 and list_count == 0)


if __name__ == "__main__":
    try:
        run_all_scenarios()
    except Exception as unexpected_error:
        print(f"Test run failed: {type(unexpected_error).__name__}: {unexpected_error}")
