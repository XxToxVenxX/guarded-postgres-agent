from configuration import (
    AGENT_MODE_ENABLED,
    MAXIMUM_HISTORY_TURNS,
    MAXIMUM_ROWS_SENT_TO_MODEL,
    UNSUPPORTED_REQUEST_MESSAGE,
)
from logging_setup import get_logger, setup_logging

main_logger = get_logger("main")

NEW_CONVERSATION_COMMAND = "/new"
REFRESH_SCHEMA_COMMAND = "/refresh"


def choose_conversation_runner():
    if AGENT_MODE_ENABLED:
        from agent_runner import run_agent_conversation
        return run_agent_conversation
    from agent_loop import run_tool_calling_conversation
    return run_tool_calling_conversation


def refresh_schema_cards():
    from schema_retrieval import load_cards_with_vectors
    from session_state import read_last_database_name

    remembered_database_name = read_last_database_name()
    if not remembered_database_name:
        return "No database selected yet. Name one first, for example: List the tables in my_database."
    try:
        refreshed_cards = load_cards_with_vectors(remembered_database_name, force_refresh=True)
    except Exception as refresh_error:
        main_logger.error("schema refresh failed: %r", str(refresh_error))
        return f"Could not refresh the schema cards: {refresh_error}"
    return f"Refreshed {len(refreshed_cards)} schema cards for '{remembered_database_name}'."


def build_startup_notice():
    if AGENT_MODE_ENABLED:
        return (
            f"Agent mode is on. Table names, column names, up to {MAXIMUM_ROWS_SENT_TO_MODEL} "
            f"result rows per query and your last {MAXIMUM_HISTORY_TURNS} questions and answers are sent to Gemini. "
            f"Type {NEW_CONVERSATION_COMMAND} to forget earlier questions or {REFRESH_SCHEMA_COMMAND} to reload table details."
        )
    return "Router mode is on. Only table and column names are sent to Gemini."


def read_user_question():
    try:
        return input("\nYou: ").strip()
    except (KeyboardInterrupt, EOFError):
        return ""


def answer_question_safely(conversation_runner, user_question, conversation_history):
    try:
        answer_text = conversation_runner(user_question, conversation_history)
        return answer_text, answer_text != UNSUPPORTED_REQUEST_MESSAGE
    except KeyboardInterrupt:
        main_logger.info("request cancelled by the user")
        return "Request cancelled.", False
    except RuntimeError as readable_error:
        main_logger.error("question failed: %r", str(readable_error))
        return str(readable_error), False
    except Exception:
        main_logger.exception("unexpected error")
        raise


def run_chat_session():
    try:
        conversation_runner = choose_conversation_runner()
    except RuntimeError as startup_error:
        main_logger.error("startup failed: %r", str(startup_error))
        print(startup_error)
        return
    print(build_startup_notice())
    print("Ask about your databases. Press Enter on an empty line to quit.")
    conversation_history = []
    main_logger.info("chat session started")
    while True:
        user_question = read_user_question()
        if not user_question:
            main_logger.info("chat session ended")
            break
        if user_question.lower() == REFRESH_SCHEMA_COMMAND:
            main_logger.info("schema refresh requested")
            print(f"\n{refresh_schema_cards()}")
            continue
        if user_question.lower() == NEW_CONVERSATION_COMMAND:
            conversation_history.clear()
            main_logger.info("new conversation started")
            print("\nStarted a new conversation.")
            continue
        answer_text, should_remember_turn = answer_question_safely(conversation_runner, user_question, conversation_history)
        print(f"\nAssistant: {answer_text}")
        if should_remember_turn:
            conversation_history.append((user_question, answer_text))


if __name__ == "__main__":
    setup_logging()
    run_chat_session()