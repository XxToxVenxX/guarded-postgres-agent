import textwrap

APPROVAL_PROMPT_TEXT = "\nRun this query? (y/n): "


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
    return approval_function(validated_query)