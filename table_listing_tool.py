import psycopg2

from connection_manager import run_with_database_connection, validate_database_name
from session_state import remember_last_database_name

TABLE_LISTING_QUERY = """
    SELECT table_schema, table_name
    FROM information_schema.tables
    WHERE table_type = 'BASE TABLE'
      AND table_schema NOT IN ('pg_catalog', 'information_schema')
    ORDER BY table_schema, table_name;
"""


def build_list_tables_tool_definition():
    return {
        "name": "list_tables",
        "description": (
            "Lists every base table in the named PostgreSQL database, grouped by schema. "
            "Use this when the user asks which tables exist in a database. "
            "If the database is not saved, the program asks the user for connection details itself, "
            "so never ask the user for credentials and never guess them."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "database_name": {
                    "type": "string",
                    "description": "Exact database name as written by the user, for example eval_shop_db.",
                },
            },
            "required": ["database_name"],
        },
    }


def fetch_base_table_rows(database_connection):
    try:
        with database_connection.cursor() as query_cursor:
            query_cursor.execute(TABLE_LISTING_QUERY)
            return query_cursor.fetchall()
    except psycopg2.Error as query_error:
        raise RuntimeError(f"Could not read the table list: {query_error}") from query_error


def group_table_names_by_schema(table_rows):
    table_names_by_schema = {}
    for schema_name, table_name in table_rows:
        table_names_by_schema.setdefault(schema_name, []).append(table_name)
    return table_names_by_schema


def build_table_count_label(table_count):
    return f"{table_count} table" if table_count == 1 else f"{table_count} tables"


def format_tables_as_readable_text(database_name, table_names_by_schema):
    if not table_names_by_schema:
        return f"No tables found in '{database_name}'. The database exists but is empty."
    text_lines = [f"Tables in '{database_name}':"]
    for schema_name, table_names in table_names_by_schema.items():
        text_lines.append(f"\nSchema '{schema_name}' ({build_table_count_label(len(table_names))}):")
        text_lines.extend(f"  - {table_name}" for table_name in table_names)
    return "\n".join(text_lines)


def execute_list_tables_tool(tool_input):
    requested_database_name = validate_database_name(tool_input.get("database_name"))
    actual_database_name, table_rows = run_with_database_connection(requested_database_name, fetch_base_table_rows)
    remember_last_database_name(actual_database_name)
    return format_tables_as_readable_text(actual_database_name, group_table_names_by_schema(table_rows))