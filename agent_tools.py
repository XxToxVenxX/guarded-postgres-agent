from query_approval import request_query_approval
from configuration import MAXIMUM_ROWS_SENT_TO_MODEL
from connection_manager import run_with_database_connection
from query_guard import validate_select_query
from select_query_tool import build_query_runner, format_query_result_as_readable_text
from session_state import remember_last_database_name
from table_description_tool import resolve_database_name_for_description
from custom_errors import QueryDeclinedByUserError


def build_final_answer_tool_definition():
    return {
        "name": "final_answer",
        "description": (
            "Ends the task and shows your answer to the user. Call it when the tool results contain "
            "the answer, when the results show the answer cannot be found, or when you must ask the "
            "user something, such as which database to use. State only facts that appear in the tool results."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "answer": {
                    "type": "string",
                    "description": "The answer for the user in plain words. Include the key numbers or names from the results.",
                },
                "answers_exact_question": {
                    "type": "boolean",
                    "description": (
                        "True only if the tool results directly answer the exact question, using the exact "
                        "measure the user named. False if you substituted a different measure or table, "
                        "or the data needed does not exist."
                    ),
                },
                "limitation_note": {
                    "type": "string",
                    "description": "When answers_exact_question is false, one sentence on what is missing or what was substituted.",
                },
            },
            "required": ["answer", "answers_exact_question"],
        },
    }

def build_run_agent_query_tool_definition():
    return {
        "name": "run_agent_query",
        "description": (
            "Runs one read-only PostgreSQL SELECT statement that you wrote and returns the first rows "
            "of the result. The user approves the SQL before it runs. Use only tables and columns you have "
            "seen in list_tables or describe_table results, with schema-qualified table names. "
            "Pass database_name only if the user wrote one."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "sql_query": {"type": "string", "description": "One SELECT statement."},
                "database_name": {"type": "string", "description": "Exact database name, only if the user wrote one."},
            },
            "required": ["sql_query"],
        },
    }


def build_truncation_notice():
    return f"Only the first {MAXIMUM_ROWS_SENT_TO_MODEL} rows are shown to you. More rows exist."


def build_rows_for_model_text(database_name, column_names, fetched_rows):
    rows_for_model = fetched_rows[:MAXIMUM_ROWS_SENT_TO_MODEL]
    result_text = format_query_result_as_readable_text(database_name, column_names, rows_for_model)
    if len(fetched_rows) > MAXIMUM_ROWS_SENT_TO_MODEL:
        result_text += "\n" + build_truncation_notice()
    return result_text


def execute_run_agent_query_tool(tool_input, is_approval_needed):
    validated_query = validate_select_query(tool_input.get("sql_query"))
    requested_database_name = resolve_database_name_for_description(tool_input)
    if is_approval_needed and not request_query_approval(validated_query):
        raise QueryDeclinedByUserError("Cancelled. The query was not run.")
    actual_database_name, query_result = run_with_database_connection(
        requested_database_name, build_query_runner(validated_query)
    )
    remember_last_database_name(actual_database_name)
    column_names, fetched_rows = query_result
    print(f"\n{format_query_result_as_readable_text(actual_database_name, column_names, fetched_rows)}")
    return build_rows_for_model_text(actual_database_name, column_names, fetched_rows)