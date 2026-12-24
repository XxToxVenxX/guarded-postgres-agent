from configuration import UNSUPPORTED_REQUEST_MESSAGE


def build_decline_tool_definition():
    return {
        "name": "decline_unsupported_request",
        "description": (
            "Call this for every user message that is not a request to list the tables "
            "of a named database. This includes general questions, chat, explanations "
            "and anything else."
        ),
        "input_schema": {"type": "object", "properties": {}},
    }


def execute_decline_tool(tool_input):
    return UNSUPPORTED_REQUEST_MESSAGE