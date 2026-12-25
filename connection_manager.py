import getpass
import re
import sys

import psycopg2

from configuration import (
    CONNECTION_TIMEOUT_SECONDS,
    DATABASE_CONNECTION_SETTINGS,
    DATABASE_NAME_PATTERN,
    MAXIMUM_CONNECTION_ATTEMPTS,
    DEFAULT_SERVER_SETTINGS,
)
from custom_errors import (
    DatabaseConnectionFailedError,
    InvalidDatabaseNameError,
    UserCancelledError,
)

from logging_setup import get_logger
from session_state import read_last_database_name

connection_settings_remembered_this_session = {}
connection_logger = get_logger("connection_manager")


def validate_database_name(database_name):
    if not isinstance(database_name, str) or not re.match(DATABASE_NAME_PATTERN, database_name):
        raise InvalidDatabaseNameError(
            "Database names may only contain letters, digits and underscores (maximum 63 characters)."
        )
    return database_name


def are_connection_settings_complete(connection_settings):
    required_keys = ("host", "port", "dbname", "user", "password")
    return all(connection_settings.get(required_key) for required_key in required_keys)


def is_default_server_configured():
    return all(DEFAULT_SERVER_SETTINGS.get(required_key) for required_key in ("host", "port", "user", "password"))


def find_matching_database_name_on_default_server(database_name):
    maintenance_settings = {**DEFAULT_SERVER_SETTINGS, "dbname": "postgres"}
    maintenance_connection = open_database_connection_with_settings(maintenance_settings)
    try:
        with maintenance_connection.cursor() as query_cursor:
            query_cursor.execute(
                "SELECT datname FROM pg_database WHERE lower(datname) = lower(%s)",
                (database_name,),
            )
            matching_database_names = [database_row[0] for database_row in query_cursor.fetchall()]
    except psycopg2.Error as query_error:
        raise DatabaseConnectionFailedError(f"Could not check the default server: {query_error}") from query_error
    finally:
        maintenance_connection.close()
    if database_name in matching_database_names:
        return database_name
    if len(matching_database_names) == 1:
        return matching_database_names[0]
    return None


def find_default_server_settings_for_database(database_name):
    if not is_default_server_configured():
        return None
    try:
        matching_database_name = find_matching_database_name_on_default_server(database_name)
    except DatabaseConnectionFailedError as server_check_error:
        connection_logger.warning("could not check the default server: %r", str(server_check_error))
        print(f"\nCould not check the default server: {server_check_error}")
        return None
    if matching_database_name is None:
        return None
    found_message = f"Found '{matching_database_name}' on the default server ({DEFAULT_SERVER_SETTINGS['host']}:{DEFAULT_SERVER_SETTINGS['port']})."
    if matching_database_name != database_name:
        print(f"\nNo exact match for '{database_name}'. Using '{matching_database_name}' instead.\n{found_message}")
    elif matching_database_name != read_last_database_name():
        print(f"\n{found_message}")
    return {**DEFAULT_SERVER_SETTINGS, "dbname": matching_database_name}


def find_saved_connection_settings(database_name):
    if database_name in connection_settings_remembered_this_session:
        return connection_settings_remembered_this_session[database_name]
    registry_settings = DATABASE_CONNECTION_SETTINGS.get(database_name)
    if registry_settings and are_connection_settings_complete(registry_settings):
        return dict(registry_settings)
    return find_default_server_settings_for_database(database_name)

def remember_connection_for_session(database_name, connection_settings):
    connection_settings_remembered_this_session[database_name] = connection_settings


def read_text_from_terminal(question_text, default_value=None):
    suffix = f" [{default_value}]" if default_value else ""
    typed_text = input(f"{question_text}{suffix}: ").strip()
    return typed_text or default_value


def read_port_number_from_terminal():
    while True:
        typed_port = read_text_from_terminal("Port", DEFAULT_SERVER_SETTINGS["port"])
        if typed_port and typed_port.isdigit() and 1 <= int(typed_port) <= 65535:
            return typed_port
        print("Enter a number between 1 and 65535.")


def read_required_text_from_terminal(question_text):
    while True:
        typed_text = read_text_from_terminal(question_text)
        if typed_text:
            return typed_text
        print("This field cannot be empty.")


def prompt_for_connection_details(database_name):
    print(f"\n'{database_name}' is not available on the default server. Enter its connection details.")
    try:
        return {
            "host": read_text_from_terminal("Host", DEFAULT_SERVER_SETTINGS["host"]),
            "port": read_port_number_from_terminal(),
            "dbname": database_name,
            "user": read_required_text_from_terminal("Username"),
            "password": read_password_from_terminal(),
        }
    except (KeyboardInterrupt, EOFError) as cancel_signal:
        print()
        raise UserCancelledError("You cancelled entering the connection details.") from cancel_signal


def extract_server_reason(first_message_line):
    if "FATAL:" in first_message_line:
        return first_message_line.split("FATAL:", 1)[1].strip()
    return first_message_line


UNREACHABLE_SERVER_PHRASES = (
    "timeout",
    "could not connect",
    "connection refused",
    "could not translate host name",
    "name or service not known",
    "getaddrinfo failed",
    "no route to host",
    "network is unreachable",
)


def build_readable_connection_error(database_error):
    first_message_line = str(database_error).strip().splitlines()[0]
    lowered_message = first_message_line.lower()
    if "password authentication failed" in lowered_message:
        return "Sign-in was rejected. Check the username and password.", True
    if "does not exist" in lowered_message:
        return "That database does not exist on the server.", False
    if "not currently accepting connections" in lowered_message:
        return "That database is a system template and does not accept connections.", False
    if "timeout" in lowered_message or "could not connect" in lowered_message:
        return "The server could not be reached. Check the host, the port and your network.", False
    if any(phrase in lowered_message for phrase in UNREACHABLE_SERVER_PHRASES):
        return "The server could not be reached. Check the host, the port and that PostgreSQL is running.", False
    return f"Connection failed: {extract_server_reason(first_message_line)}", False


def open_database_connection_with_settings(connection_settings):
    try:
        return psycopg2.connect(**connection_settings, connect_timeout=CONNECTION_TIMEOUT_SECONDS)
    except psycopg2.OperationalError as database_error:
        readable_message, is_authentication_failure = build_readable_connection_error(database_error)
        connection_logger.error(
            "connection to database %r failed: %r", connection_settings.get("dbname"), readable_message
        )
        raise DatabaseConnectionFailedError(readable_message, is_authentication_failure) from database_error


def obtain_working_connection(database_name):
    saved_settings = find_saved_connection_settings(database_name)
    if saved_settings:
        return open_database_connection_with_settings(saved_settings)
    for attempt_number in range(1, MAXIMUM_CONNECTION_ATTEMPTS + 1):
        typed_settings = prompt_for_connection_details(database_name)
        try:
            database_connection = open_database_connection_with_settings(typed_settings)
        except DatabaseConnectionFailedError as connection_error:
            is_last_attempt = attempt_number == MAXIMUM_CONNECTION_ATTEMPTS
            if not connection_error.is_authentication_failure or is_last_attempt:
                raise
            print(f"{connection_error} Attempt {attempt_number} of {MAXIMUM_CONNECTION_ATTEMPTS}.")
            continue
        remember_connection_for_session(database_name, typed_settings)

        return database_connection

def read_password_from_terminal():
    if sys.stdin.isatty():
        return getpass.getpass("Password (hidden): ")
    print("Warning: this console cannot hide input, so the password will be visible.")
    return input("Password: ")


def run_with_database_connection(requested_database_name, work_function):
    database_connection = obtain_working_connection(requested_database_name)
    try:
        actual_database_name = database_connection.info.dbname
        return actual_database_name, work_function(database_connection)
    finally:
        database_connection.close()