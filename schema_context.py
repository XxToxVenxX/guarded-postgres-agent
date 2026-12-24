import psycopg2

from configuration import MAXIMUM_SCHEMA_COLUMNS_PER_TABLE, MAXIMUM_SCHEMA_TABLES

SCHEMA_CONTEXT_QUERY = """
    SELECT c.table_schema, c.table_name, c.column_name, c.data_type
    FROM information_schema.columns c
    JOIN information_schema.tables t
      ON t.table_schema = c.table_schema AND t.table_name = c.table_name
    WHERE t.table_type = 'BASE TABLE'
      AND c.table_schema NOT IN ('pg_catalog', 'information_schema')
    ORDER BY c.table_schema, c.table_name, c.ordinal_position;
"""


def fetch_schema_rows(database_connection):
    try:
        with database_connection.cursor() as query_cursor:
            query_cursor.execute(SCHEMA_CONTEXT_QUERY)
            return query_cursor.fetchall()
    except psycopg2.Error as query_error:
        raise RuntimeError(f"Could not read the schema: {query_error}") from query_error


def group_schema_rows_by_table(schema_rows):
    columns_by_table = {}
    for schema_name, table_name, column_name, data_type in schema_rows:
        columns_by_table.setdefault(f"{schema_name}.{table_name}", []).append(f"{column_name} {data_type}")
    return columns_by_table


def build_table_schema_line(qualified_table_name, column_descriptions):
    visible_columns = column_descriptions[:MAXIMUM_SCHEMA_COLUMNS_PER_TABLE]
    more_columns_suffix = ", ..." if len(column_descriptions) > MAXIMUM_SCHEMA_COLUMNS_PER_TABLE else ""
    return f"{qualified_table_name}({', '.join(visible_columns)}{more_columns_suffix})"


def build_schema_text(schema_rows):
    columns_by_table = group_schema_rows_by_table(schema_rows)
    visible_tables = list(columns_by_table.items())[:MAXIMUM_SCHEMA_TABLES]
    table_lines = [build_table_schema_line(table_name, columns) for table_name, columns in visible_tables]
    if len(columns_by_table) > MAXIMUM_SCHEMA_TABLES:
        table_lines.append("... more tables not shown")
    return "\n".join(table_lines)


if __name__ == "__main__":
    from connection_manager import run_with_database_connection

    try:
        _, test_schema_rows = run_with_database_connection("multi_schema_test_db", fetch_schema_rows)
        print(build_schema_text(test_schema_rows))
    except Exception as readable_error:
        print(f"Failed: {readable_error}")