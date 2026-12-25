import tempfile
from pathlib import Path
from unittest import mock

import psycopg2
from google.genai import errors

import agent_runner
import connection_manager
import gemini_client
import schema_retrieval
from configuration import LOG_FILE_NAME
from custom_errors import DatabaseConnectionFailedError
from logging_setup import remove_log_file_handlers, setup_logging

SAMPLE_PASSWORD = "not-a-real-password"


def read_log_text(temporary_directory):
    return (temporary_directory / LOG_FILE_NAME).read_text(encoding="utf-8")


def check_failed_tool_is_logged(temporary_directory):
    function_call = mock.MagicMock()
    function_call.name = "unknown_tool"
    function_call.args = {}
    function_call.id = "call-1"
    agent_runner.build_function_response_part(function_call, "question", [])
    log_text = read_log_text(temporary_directory)
    return "| WARNING | guarded_agent.agent_runner | tool unknown_tool failed with ValueError" in log_text


def check_failed_gemini_request_is_logged(temporary_directory):
    def send_rejected_request():
        raise errors.APIError(400, {"error": {"message": "bad request"}})

    try:
        gemini_client.run_request_with_retries(send_rejected_request, "test-model")
    except RuntimeError:
        return "| ERROR | guarded_agent.gemini_client | request to test-model failed with HTTP 400" in read_log_text(
            temporary_directory
        )
    return False


def check_failed_connection_is_logged_without_password(temporary_directory):
    connection_settings = {"dbname": "eval_shop_db", "password": SAMPLE_PASSWORD}
    rejection = psycopg2.OperationalError("FATAL:  password authentication failed")
    with mock.patch.object(connection_manager.psycopg2, "connect", side_effect=rejection):
        try:
            connection_manager.open_database_connection_with_settings(connection_settings)
        except DatabaseConnectionFailedError:
            log_text = read_log_text(temporary_directory)
            return "connection to database 'eval_shop_db' failed" in log_text and SAMPLE_PASSWORD not in log_text
    return False


def check_only_a_damaged_cache_is_logged(temporary_directory):
    schema_retrieval.read_cache_payload(temporary_directory / "missing.json")
    damaged_cache_file = temporary_directory / "damaged.json"
    damaged_cache_file.write_text("not json", encoding="utf-8")
    schema_retrieval.read_cache_payload(damaged_cache_file)
    log_text = read_log_text(temporary_directory)
    return "damaged.json" in log_text and "missing.json" not in log_text


if __name__ == "__main__":
    test_scenarios = [
        ("a failed tool call is logged as a warning", check_failed_tool_is_logged),
        ("a failed Gemini request is logged as an error", check_failed_gemini_request_is_logged),
        ("a failed connection is logged without the password", check_failed_connection_is_logged_without_password),
        ("a damaged schema cache is logged and a missing one is not", check_only_a_damaged_cache_is_logged),
    ]
    for scenario_name, check_scenario in test_scenarios:
        with tempfile.TemporaryDirectory() as temporary_directory_name:
            setup_logging(Path(temporary_directory_name))
            is_passing = check_scenario(Path(temporary_directory_name))
            remove_log_file_handlers()
        print("OK  " if is_passing else "FAIL", scenario_name)
