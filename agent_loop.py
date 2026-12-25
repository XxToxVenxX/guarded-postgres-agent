from google.genai import types

from answer_data_question_tool import build_answer_data_question_tool_definition, execute_answer_data_question_tool
from configuration import MAXIMUM_OUTPUT_TOKENS, UNSUPPORTED_REQUEST_MESSAGE
from custom_errors import MissingDatabaseContextError
from decline_tool import build_decline_tool_definition, execute_decline_tool
from gemini_client import send_request_with_retries
from select_query_tool import build_run_select_query_tool_definition, execute_run_select_query_tool
from table_description_tool import build_describe_table_tool_definition, execute_describe_table_tool
from table_listing_tool import build_list_tables_tool_definition, execute_list_tables_tool
from logging_setup import get_logger, shorten_for_log

router_logger = get_logger("agent_loop")

ROUTER_SYSTEM_INSTRUCTION = (
    "You are a request router for a PostgreSQL inspection program. Never answer in text. "
    "If the user asks to list the tables of one or more named databases, call list_tables once "
    "for each database name, using each exact name. "
    "If the user asks to describe a table or show its columns, call describe_table with the exact "
    "table name as written. Include database_name only if the user wrote one, otherwise leave it out. "
    "If the user message contains a SQL SELECT statement, call run_select_query with that statement "
    "copied exactly as written. Never write, fix or rewrite SQL yourself. "
    "If the user asks a question about the data in plain English with no SQL, such as counts, totals, "
    "averages, latest rows or matching rows, call answer_data_question with the question. "
    "For database_name in any tool, include it only if the user wrote one. "
    "For anything else, including general knowledge and chat, call decline_unsupported_request."
)


def build_available_tool_definitions():
    return [
        build_list_tables_tool_definition(),
        build_describe_table_tool_definition(),
        build_run_select_query_tool_definition(),
        build_answer_data_question_tool_definition(),
        build_decline_tool_definition(),
    ]


def build_function_declaration(tool_definition):
    function_declaration = {
        "name": tool_definition["name"],
        "description": tool_definition["description"],
    }
    if tool_definition["input_schema"]["properties"]:
        function_declaration["parameters"] = tool_definition["input_schema"]
    return function_declaration


def build_generation_config():
    tool_definitions = build_available_tool_definitions()
    return types.GenerateContentConfig(
        system_instruction=ROUTER_SYSTEM_INSTRUCTION,
        tools=[types.Tool(function_declarations=[build_function_declaration(definition) for definition in tool_definitions])],
        tool_config=types.ToolConfig(
            function_calling_config=types.FunctionCallingConfig(
                mode="ANY",
                allowed_function_names=[definition["name"] for definition in tool_definitions],
            )
        ),
        max_output_tokens=MAXIMUM_OUTPUT_TOKENS,
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )


def execute_tool_by_name(tool_name, tool_input):
    tool_executors = {
        "list_tables": execute_list_tables_tool,
        "describe_table": execute_describe_table_tool,
        "run_select_query": execute_run_select_query_tool,
        "answer_data_question": execute_answer_data_question_tool,
        "decline_unsupported_request": execute_decline_tool,
    }
    if tool_name not in tool_executors:
        raise ValueError(f"Unknown tool requested by model: {tool_name}")
    return tool_executors[tool_name](tool_input)


def request_model_response(conversation_contents):
    return send_request_with_retries(conversation_contents, build_generation_config())


def normalize_text_for_comparison(text):
    return " ".join(text.lower().split())


def is_value_mentioned_by_user(value, user_question):
    return isinstance(value, str) and normalize_text_for_comparison(value) in normalize_text_for_comparison(user_question)


def is_optional_database_name_grounded(tool_input, user_question):
    written_database_name = tool_input.get("database_name")
    return not written_database_name or is_value_mentioned_by_user(written_database_name, user_question)


def are_tool_arguments_grounded_in_question(tool_name, tool_input, user_question):
    if tool_name == "list_tables":
        return is_value_mentioned_by_user(tool_input.get("database_name"), user_question)
    if tool_name == "describe_table":
        return (
            is_value_mentioned_by_user(tool_input.get("table_name"), user_question)
            and is_optional_database_name_grounded(tool_input, user_question)
        )
    if tool_name == "run_select_query":
        return (
            is_value_mentioned_by_user(tool_input.get("sql_query"), user_question)
            and is_optional_database_name_grounded(tool_input, user_question)
        )
    if tool_name == "answer_data_question":
        return is_optional_database_name_grounded(tool_input, user_question)
    return True


def prepare_tool_input(function_call, user_question):
    tool_input = dict(function_call.args or {})
    if function_call.name == "answer_data_question":
        tool_input["question"] = user_question
    return tool_input


def build_tool_result_block(function_call, user_question):
    tool_input = prepare_tool_input(function_call, user_question)
    try:
        if not are_tool_arguments_grounded_in_question(function_call.name, tool_input, user_question):
            return UNSUPPORTED_REQUEST_MESSAGE
        return execute_tool_by_name(function_call.name, tool_input)
    except MissingDatabaseContextError as missing_context_error:
        return str(missing_context_error)
    except Exception as tool_error:
        router_logger.warning(
            "tool %s failed with %s: %r", function_call.name, type(tool_error).__name__, str(tool_error)
        )
        return f"Could not complete the request: {tool_error}"


def run_tool_calling_conversation(user_question, ignored_conversation_history=None):
    router_logger.info("question: %s", shorten_for_log(user_question))
    conversation_contents = [types.Content(role="user", parts=[types.Part(text=user_question)])]
    model_response = request_model_response(conversation_contents)
    requested_function_calls = model_response.function_calls
    if not requested_function_calls:
        router_logger.info("finished: declined, the model called no tool")
        return UNSUPPORTED_REQUEST_MESSAGE
    result_blocks = []
    for function_call in requested_function_calls:
        router_logger.info("tool %s %s", function_call.name, shorten_for_log(dict(function_call.args or {})))
        result_blocks.append(build_tool_result_block(function_call, user_question))
    router_logger.info("finished: answered")
    return "\n\n".join(result_blocks)