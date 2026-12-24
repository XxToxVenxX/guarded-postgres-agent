import re

import psycopg2

from configuration import TABLE_NAME_PATTERN
from connection_manager import run_with_database_connection, validate_database_name
from custom_errors import InvalidTableNameError, MissingDatabaseContextError
from session_state import read_last_database_name, remember_last_database_name

COLUMN_DESCRIPTION_QUERY = """
    SELECT c.table_schema, c.table_name, c.column_name, c.data_type,
           c.character_maximum_length, c.is_nullable,
           EXISTS (
               SELECT 1
               FROM pg_index primary_index
               JOIN pg_class primary_table ON primary_table.oid = primary_index.indrelid
               JOIN pg_namespace primary_schema ON primary_schema.oid = primary_table.relnamespace
               JOIN pg_attribute primary_column
                 ON primary_column.attrelid = primary_table.oid
                AND primary_column.attnum = ANY (primary_index.indkey)
               WHERE primary_index.indisprimary
                 AND primary_schema.nspname = c.table_schema
                 AND primary_table.relname = c.table_name
                 AND primary_column.attname = c.column_name
           ) AS is_primary_key
    FROM information_schema.columns c
    JOIN information_schema.tables t
      ON t.table_schema = c.table_schema AND t.table_name = c.table_name
    WHERE t.table_type = 'BASE TABLE'
      AND c.table_schema NOT IN ('pg_catalog', 'information_schema')
      AND lower(c.table_name) = lower(%s)
      AND (%s IS NULL OR lower(c.table_schema) = lower(%s))
    ORDER BY c.table_schema, c.table_name, c.ordinal_position;
"""


def build_describe_table_tool_definition():
    return {
        "name": "describe_table",
        "description": (
            "Shows the columns, data types, nullability and primary key flags of one table. "
            "Pass table_name exactly as the user wrote it, optionally as schema.table. "
            "Pass database_name only if the user wrote a database name. Otherwise leave it out, "
            "because the program remembers the database from the previous request."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "table_name": {
                    "type": "string",
                    "description": "Exact table name as written by the user, for example extracted_files_record.",
                },
                "database_name": {
                    "type": "string",
                    "description": "Exact database name, only if the user wrote one.",
                },
            },
            "required": ["table_name"],
        },
    }


def split_table_reference(table_reference):
    if not isinstance(table_reference, str):
        raise InvalidTableNameError("A table name is required.")
    reference_parts = table_reference.split(".")
    if len(reference_parts) > 2 or not all(re.match(TABLE_NAME_PATTERN, part) for part in reference_parts):
        raise InvalidTableNameError(
            "Table names may only contain letters, digits and underscores, optionally written as schema.table."
        )
    if len(reference_parts) == 1:
        return None, reference_parts[0]
    return reference_parts[0], reference_parts[1]


def resolve_database_name_for_description(tool_input):
    written_database_name = tool_input.get("database_name")
    if written_database_name:
        return validate_database_name(written_database_name)
    remembered_database_name = read_last_database_name()
    if remembered_database_name is None:
        raise MissingDatabaseContextError(
            "No database selected yet. Say which one, for example: List the tables in my_database."
        )
    return remembered_database_name


def build_column_fetcher(schema_name, table_name):
    def fetch_column_rows(database_connection):
        try:
            with database_connection.cursor() as query_cursor:
                query_cursor.execute(COLUMN_DESCRIPTION_QUERY, (table_name, schema_name, schema_name))
                return query_cursor.fetchall()
        except psycopg2.Error as query_error:
            raise RuntimeError(f"Could not read the column list: {query_error}") from query_error

    return fetch_column_rows


def group_column_rows_by_table(column_rows):
    columns_by_table = {}
    for schema_name, table_name, column_name, data_type, maximum_length, is_nullable, is_primary_key in column_rows:
        columns_by_table.setdefault((schema_name, table_name), []).append(
            {
                "name": column_name,
                "type": f"{data_type}({maximum_length})" if maximum_length else data_type,
                "nullable": is_nullable == "YES",
                "primary_key": is_primary_key,
            }
        )
    return columns_by_table


def build_column_count_label(column_count):
    return f"{column_count} column" if column_count == 1 else f"{column_count} columns"


def build_column_description_line(column_details):
    nullability_label = "nullable" if column_details["nullable"] else "not null"
    description_parts = [column_details["type"], nullability_label]
    if column_details["primary_key"]:
        description_parts.append("primary key")
    return f"  - {column_details['name']}: {', '.join(description_parts)}"


def format_table_descriptions_as_readable_text(database_name, requested_table_name, columns_by_table):
    if not columns_by_table:
        return (
            f"Table '{requested_table_name}' was not found in '{database_name}'. "
            f"Ask me to list the tables in '{database_name}' to see what exists."
        )
    text_blocks = []
    for (schema_name, table_name), column_details_list in columns_by_table.items():
        header_line = (
            f"Table '{schema_name}.{table_name}' in '{database_name}' "
            f"({build_column_count_label(len(column_details_list))}):"
        )
        column_lines = [build_column_description_line(column_details) for column_details in column_details_list]
        text_blocks.append("\n".join([header_line] + column_lines))
    return "\n\n".join(text_blocks)


def execute_describe_table_tool(tool_input):
    schema_name, table_name = split_table_reference(tool_input.get("table_name"))
    requested_database_name = resolve_database_name_for_description(tool_input)
    actual_database_name, column_rows = run_with_database_connection(
        requested_database_name, build_column_fetcher(schema_name, table_name)
    )
    remember_last_database_name(actual_database_name)
    return format_table_descriptions_as_readable_text(
        actual_database_name, tool_input["table_name"], group_column_rows_by_table(column_rows)
    )
