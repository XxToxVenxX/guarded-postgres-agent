import tempfile
from pathlib import Path

from configuration import LOG_FILE_NAME
from logging_setup import remove_log_file_handlers, setup_logging
from query_log import clear_executed_queries, record_executed_query

MULTIPLE_LINE_QUERY = "SELECT id\nFROM public.customers"


def check_query_is_written_on_one_line(temporary_directory):
    setup_logging(temporary_directory)
    record_executed_query(MULTIPLE_LINE_QUERY)
    remove_log_file_handlers()
    log_lines = (temporary_directory / LOG_FILE_NAME).read_text(encoding="utf-8").splitlines()
    return len(log_lines) == 1 and " | INFO | guarded_agent.query_log | " in log_lines[0]


def check_unusable_log_folder_is_reported(temporary_directory):
    blocking_file = temporary_directory / "not_a_folder"
    blocking_file.write_text("", encoding="utf-8")
    return setup_logging(blocking_file) is False


if __name__ == "__main__":
    test_scenarios = [
        ("an executed query is written to the log on one line", check_query_is_written_on_one_line),
        ("an unusable log folder turns logging off without crashing", check_unusable_log_folder_is_reported),
    ]
    for scenario_name, check_scenario in test_scenarios:
        with tempfile.TemporaryDirectory() as temporary_directory_name:
            is_passing = check_scenario(Path(temporary_directory_name))
        clear_executed_queries()
        print("OK  " if is_passing else "FAIL", scenario_name)
