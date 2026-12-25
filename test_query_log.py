from unittest import mock

import psycopg2

from query_log import clear_executed_queries, read_executed_queries, record_executed_query
from select_query_tool import build_query_runner

SAMPLE_QUERY = "SELECT count(*) FROM public.customers"


def build_fake_connection(query_error=None):
    database_connection = mock.MagicMock()
    query_cursor = mock.MagicMock()
    query_cursor.execute.side_effect = query_error
    query_cursor.fetchmany.return_value = [(5,)]
    query_cursor.description = [("count",)]
    settings_cursor = mock.MagicMock()
    database_connection.cursor.side_effect = lambda name=None: query_cursor if name else settings_cursor
    return database_connection


def check_record_read_and_clear():
    clear_executed_queries()
    record_executed_query(SAMPLE_QUERY)
    copied_queries = read_executed_queries()
    clear_executed_queries()
    return copied_queries == [SAMPLE_QUERY] and read_executed_queries() == []


def check_runner_records_executed_query():
    clear_executed_queries()
    build_query_runner(SAMPLE_QUERY)(build_fake_connection())
    return read_executed_queries() == [SAMPLE_QUERY]


def check_unrun_query_is_not_recorded():
    clear_executed_queries()
    build_query_runner(SAMPLE_QUERY)
    return read_executed_queries() == []


def check_rejected_query_is_recorded():
    clear_executed_queries()
    try:
        build_query_runner(SAMPLE_QUERY)(build_fake_connection(psycopg2.Error("relation does not exist")))
    except RuntimeError:
        return read_executed_queries() == [SAMPLE_QUERY]
    return False


if __name__ == "__main__":
    test_scenarios = [
        ("queries can be recorded, read and cleared", check_record_read_and_clear),
        ("running a query records it", check_runner_records_executed_query),
        ("building a runner without running it records nothing", check_unrun_query_is_not_recorded),
        ("a query the database rejects is still recorded", check_rejected_query_is_recorded),
    ]
    for scenario_name, check_scenario in test_scenarios:
        print("OK  " if check_scenario() else "FAIL", scenario_name)
