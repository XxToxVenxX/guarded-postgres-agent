import re

from configuration import FORBIDDEN_SQL_FUNCTIONS, FORBIDDEN_SQL_KEYWORDS, FORBIDDEN_SQL_RELATIONS
from custom_errors import UnsafeQueryError

ALLOWED_STATEMENT_START_PATTERN = re.compile(r"^\s*(select|with)\b", re.IGNORECASE)


def reject_comments(sql_query):
    if "--" in sql_query or "/*" in sql_query or "*/" in sql_query:
        raise UnsafeQueryError("SQL comments are not allowed.")


def remove_single_trailing_semicolon(sql_query):
    stripped_query = sql_query.strip()
    if stripped_query.endswith(";"):
        stripped_query = stripped_query[:-1].rstrip()
    return stripped_query


def reject_multiple_statements(sql_query):
    if ";" in sql_query:
        raise UnsafeQueryError("Only one statement is allowed.")


def require_select_statement(sql_query):
    if not ALLOWED_STATEMENT_START_PATTERN.match(sql_query):
        raise UnsafeQueryError("Only SELECT queries are allowed.")


def reject_forbidden_words(sql_query):
    lowered_query = sql_query.lower()
    for forbidden_keyword in FORBIDDEN_SQL_KEYWORDS:
        if re.search(rf"\b{re.escape(forbidden_keyword)}\b", lowered_query):
            raise UnsafeQueryError(f"'{forbidden_keyword}' is not allowed in queries.")
    for forbidden_function in FORBIDDEN_SQL_FUNCTIONS:
        if forbidden_function in lowered_query:
            raise UnsafeQueryError(f"'{forbidden_function}' is not allowed in queries.")
    for forbidden_relation in FORBIDDEN_SQL_RELATIONS:
        if re.search(rf"\b{re.escape(forbidden_relation)}\b", lowered_query):
            raise UnsafeQueryError(f"'{forbidden_relation}' is not allowed in queries.")


def validate_select_query(sql_query):
    if not isinstance(sql_query, str) or not sql_query.strip():
        raise UnsafeQueryError("A SELECT query is required.")
    reject_comments(sql_query)
    cleaned_query = remove_single_trailing_semicolon(sql_query)
    reject_multiple_statements(cleaned_query)
    require_select_statement(cleaned_query)
    reject_forbidden_words(cleaned_query)
    return cleaned_query


if __name__ == "__main__":
    guard_test_cases = [
        ("SELECT * FROM customers", True),
        ("select count(*) from customers;", True),
        ("WITH a AS (SELECT 1) SELECT * FROM a", True),
        ("SELECT updated_at FROM customers", True),
        ("SELECT 1; DROP TABLE customers", False),
        ("DELETE FROM customers", False),
        ("SELECT * INTO new_table FROM customers", False),
        ("SELECT * FROM customers -- note", False),
        ("WITH d AS (DELETE FROM customers RETURNING *) SELECT * FROM d", False),
        ("SELECT pg_read_file('/etc/passwd')", False),
        ("SELECT * FROM customers FOR UPDATE", False),
        ("SELECT usename, passwd FROM pg_shadow", False),
        ("SELECT rolpassword FROM pg_authid", False),
        ("SELECT * FROM pg_catalog.pg_shadow", False),
        ("", False),
    ]
    for test_query, expected_to_pass in guard_test_cases:
        try:
            validate_select_query(test_query)
            actually_passed = True
        except UnsafeQueryError:
            actually_passed = False
        print("OK  " if actually_passed == expected_to_pass else "FAIL", repr(test_query))