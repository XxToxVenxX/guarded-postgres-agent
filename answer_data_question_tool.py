import textwrap

from configuration import MAXIMUM_QUESTION_CHARACTERS, REQUIRE_QUERY_CONFIRMATION
from connection_manager import run_with_database_connection
from custom_errors import QuestionNotAnswerableError, UnsafeQueryError
from query_guard import validate_select_query
from schema_context import build_schema_text, fetch_schema_rows
from select_query_tool import build_query_runner, format_query_result_as_readable_text
from session_state import remember_last_database_name
from sql_generation import generate_select_query
from table_description_tool import resolve_database_name_for_description
from query_approval import request_query_approval


def build_answer_data_question_tool_definition():
    return {
        "name": "answer_data_question",
        "description": (
            "Answers a plain-English question about the data in a PostgreSQL database, such as "
            "counts, totals, averages, latest rows or which rows match a condition. "
            "Use it only when the user message contains no SQL. "
            "Pass database_name only if the user wrote one, otherwise leave it out because "
            "the program remembers the database."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "question": {
                    "type": "string",
                    "description": "The user's question about the data.",
                },
                "database_name": {
                    "type": "string",
                    "description": "Exact database name, only if the user wrote one.",
                },
            },
            "required": ["question"],
        },
    }


def validate_question_text(question_text):
    if not isinstance(question_text, str) or not question_text.strip():
        raise ValueError("A question is required.")
    if len(question_text) > MAXIMUM_QUESTION_CHARACTERS:
        raise ValueError(f"Questions may be at most {MAXIMUM_QUESTION_CHARACTERS} characters long.")
    return question_text.strip()


def validate_generated_query(generated_query):
    try:
        return validate_select_query(generated_query)
    except UnsafeQueryError as safety_error:
        raise UnsafeQueryError(
            f"The generated query was rejected by the safety check ({safety_error}) "
            f"Generated SQL: {generated_query}"
        ) from safety_error


def build_final_answer(validated_query, database_name, column_names, fetched_rows):
    result_text = format_query_result_as_readable_text(database_name, column_names, fetched_rows)
    return f"SQL that ran:\n{textwrap.indent(validated_query, '  ')}\n\n{result_text}"


def generate_confirmed_query(user_question, schema_text, database_name):
    try:
        validated_query = validate_generated_query(generate_select_query(user_question, schema_text))
    except QuestionNotAnswerableError:
        return None, (
            f"I could not answer that from the tables I can read in '{database_name}'. "
            f"Ask me to list the tables or describe one, then rephrase your question."
        )
    if REQUIRE_QUERY_CONFIRMATION and not request_query_approval(validated_query):
        return None, "Cancelled. The query was not run."
    return validated_query, None


def execute_answer_data_question_tool(tool_input):
    user_question = validate_question_text(tool_input.get("question"))
    requested_database_name = resolve_database_name_for_description(tool_input)
    actual_database_name, schema_rows = run_with_database_connection(requested_database_name, fetch_schema_rows)
    remember_last_database_name(actual_database_name)
    schema_text = build_schema_text(schema_rows)
    if not schema_text:
        return f"No tables that I can read were found in '{actual_database_name}'."
    validated_query, message_without_query = generate_confirmed_query(user_question, schema_text, actual_database_name)
    if validated_query is None:
        return message_without_query
    _, query_result = run_with_database_connection(actual_database_name, build_query_runner(validated_query))
    column_names, fetched_rows = query_result
    return build_final_answer(validated_query, actual_database_name, column_names, fetched_rows)