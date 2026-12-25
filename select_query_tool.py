import psycopg2
from psycopg2 import errors as postgres_errors

from configuration import MAXIMUM_CELL_CHARACTERS, MAXIMUM_RESULT_ROWS, QUERY_TIMEOUT_MILLISECONDS
from connection_manager import run_with_database_connection
from query_guard import validate_select_query
from query_log import record_executed_query
from session_state import remember_last_database_name
from table_description_tool import resolve_database_name_for_description

QUERY_CURSOR_NAME = "guarded_select_cursor"


def build_run_select_query_tool_definition():
    return {
        "name": "run_select_query",
        "description": (
            "Runs one read-only SQL SELECT statement that the user typed and returns up to "
            f"{MAXIMUM_RESULT_ROWS} rows. Copy the SQL exactly as the user wrote it. "
            "Never write, fix or rewrite SQL. Pass database_name only if the user wrote one, "
            "otherwise leave it out because the program remembers the database."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sql_query": {
                    "type": "string",
                    "description": "The SELECT statement, copied exactly as the user typed it.",
                },
                "database_name": {
                    "type": "string",
                    "description": "Exact database name, only if the user wrote one.",
                },
            },
            "required": ["sql_query"],
        },
    }


def read_first_message_line(database_error):
    message_lines = str(database_error).strip().splitlines()
    return message_lines[0] if message_lines else "unknown error"


def build_query_runner(validated_query):
    def run_query(database_connection):
        try:
            database_connection.set_session(readonly=True)
            with database_connection.cursor() as settings_cursor:
                settings_cursor.execute(f"SET statement_timeout = {int(QUERY_TIMEOUT_MILLISECONDS)}")
            query_cursor = database_connection.cursor(name=QUERY_CURSOR_NAME)
            record_executed_query(validated_query)
            query_cursor.execute(validated_query)
            fetched_rows = query_cursor.fetchmany(MAXIMUM_RESULT_ROWS + 1)
            column_names = [column_description[0] for column_description in (query_cursor.description or [])]
            return column_names, fetched_rows
        except postgres_errors.QueryCanceled as timeout_error:
            raise RuntimeError(
                f"The query was stopped after {QUERY_TIMEOUT_MILLISECONDS // 1000} seconds."
            ) from timeout_error
        except psycopg2.Error as query_error:
            raise RuntimeError(f"The database rejected the query: {read_first_message_line(query_error)}") from query_error

    return run_query


def trim_cell_text(cell_value):
    cell_text = "NULL" if cell_value is None else str(cell_value).replace("\n", " ")
    if len(cell_text) > MAXIMUM_CELL_CHARACTERS:
        return cell_text[: MAXIMUM_CELL_CHARACTERS - 3] + "..."
    return cell_text


def build_row_count_label(row_count):
    return f"{row_count} row" if row_count == 1 else f"{row_count} rows"


def build_column_widths(column_names, text_rows):
    return [
        max([len(column_name)] + [len(text_row[column_index]) for text_row in text_rows])
        for column_index, column_name in enumerate(column_names)
    ]


def build_text_table_lines(column_names, text_rows):
    column_widths = build_column_widths(column_names, text_rows)
    header_line = " | ".join(name.ljust(width) for name, width in zip(column_names, column_widths))
    separator_line = "-+-".join("-" * width for width in column_widths)
    row_lines = [
        " | ".join(cell_text.ljust(width) for cell_text, width in zip(text_row, column_widths))
        for text_row in text_rows
    ]
    return [header_line, separator_line] + row_lines


def format_query_result_as_readable_text(database_name, column_names, fetched_rows):
    visible_rows = fetched_rows[:MAXIMUM_RESULT_ROWS]
    result_header = f"Result from '{database_name}':"
    if not visible_rows:
        return f"{result_header}\nNo rows returned."
    text_rows = [[trim_cell_text(cell_value) for cell_value in row_values] for row_values in visible_rows]
    if len(fetched_rows) > MAXIMUM_RESULT_ROWS:
        footer_line = f"Showing the first {MAXIMUM_RESULT_ROWS} rows. More rows exist."
    else:
        footer_line = build_row_count_label(len(visible_rows))
    return "\n".join([result_header, ""] + build_text_table_lines(column_names, text_rows) + ["", footer_line])


def execute_run_select_query_tool(tool_input):
    validated_query = validate_select_query(tool_input.get("sql_query"))
    requested_database_name = resolve_database_name_for_description(tool_input)
    actual_database_name, query_result = run_with_database_connection(
        requested_database_name, build_query_runner(validated_query)
    )
    remember_last_database_name(actual_database_name)
    column_names, fetched_rows = query_result
    return format_query_result_as_readable_text(actual_database_name, column_names, fetched_rows)


if __name__ == "__main__":
    try:
        print(execute_run_select_query_tool({
            "sql_query": "SELECT * FROM public.customers",
            "database_name": "multi_schema_test_db",
        }))
    except Exception as readable_error:
        print(f"Failed: {readable_error}")