import textwrap

from logging_setup import get_logger

APPROVAL_PROMPT_TEXT = "\nRun this query? (y/n): "
approval_logger = get_logger("query_approval")


def ask_user_to_confirm_query(validated_query):
    print("\nGenerated SQL:\n")
    print(textwrap.indent(validated_query, "  "))
    try:
        user_reply = input(APPROVAL_PROMPT_TEXT).strip().lower()
    except (KeyboardInterrupt, EOFError):
        print()
        return False
    return user_reply in ("y", "yes")


approval_function = ask_user_to_confirm_query


def set_query_approval_function(new_approval_function):
    global approval_function
    approval_function = new_approval_function


def request_query_approval(validated_query):
    was_approved = approval_function(validated_query)
    approval_logger.info("query %s", "approved" if was_approved else "not approved")
    return was_approved