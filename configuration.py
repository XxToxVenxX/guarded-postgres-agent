import os
from pathlib import Path

from dotenv import load_dotenv

def load_environment_settings():
    default_environment_file_path = Path.home() / ".guarded_postgres_agent" / ".env"
    environment_file_path = Path(os.environ.get("GUARDED_AGENT_ENV_FILE", default_environment_file_path))
    try:
        settings_were_loaded = load_dotenv(environment_file_path)
    except (OSError, UnicodeDecodeError) as load_error:
        raise RuntimeError(f"Could not read {environment_file_path}: {load_error}")
    if not settings_were_loaded:
        print(f"No settings found at {environment_file_path}")

load_environment_settings()

MODEL_NAME = "gemini-3.1-flash-lite"
MAXIMUM_OUTPUT_TOKENS = 2048
MAXIMUM_TOOL_ROUNDS = 5
MAXIMUM_CONNECTION_ATTEMPTS = 3
CONNECTION_TIMEOUT_SECONDS = 5
REQUEST_TIMEOUT_MILLISECONDS = 60000
MAXIMUM_RESULT_ROWS = 50
QUERY_TIMEOUT_MILLISECONDS = 5000
MAXIMUM_CELL_CHARACTERS = 40
REQUIRE_QUERY_CONFIRMATION = True
MAXIMUM_QUESTION_CHARACTERS = 500
MAXIMUM_SCHEMA_TABLES = 60
MAXIMUM_SCHEMA_COLUMNS_PER_TABLE = 40
MAXIMUM_SAMPLED_ROWS_PER_COLUMN = 10000
MAXIMUM_CATEGORICAL_VALUES = 10
MAXIMUM_SAMPLE_VALUE_CHARACTERS = 20
EMBEDDING_MODEL_NAME = "gemini-embedding-001"
EMBEDDING_DIMENSIONS = 768
EMBEDDING_BATCH_SIZE = 50
RETRIEVED_TABLE_COUNT = 3
SCHEMA_RETRIEVAL_ENABLED = True
SAMPLED_VALUES_ALLOWED_DATABASES = ("eval_shop_db", "multi_schema_test_db")
SCHEMA_CACHE_DIRECTORY_NAME = ".schema_cache"
SCHEMA_CACHE_MAXIMUM_AGE_SECONDS = 86400
LOG_DIRECTORY_NAME = "logs"
LOG_FILE_NAME = "agent.log"
LOG_FILE_MAXIMUM_BYTES = 1_000_000
LOG_FILE_BACKUP_COUNT = 3
LOG_LEVEL_NAME = "INFO"
LOG_VALUE_MAXIMUM_CHARACTERS = 300
AGENT_MODE_ENABLED = True
SHOW_AGENT_STEPS = True
MAXIMUM_AGENT_STEPS = 8
MAXIMUM_ROWS_SENT_TO_MODEL = 20
MAXIMUM_FINAL_ANSWER_CHARACTERS = 1500
MAXIMUM_HISTORY_TURNS = 3
MAXIMUM_HISTORY_ANSWER_CHARACTERS = 600
EVALUATION_DATABASE_NAME = "eval_shop_db"
EVALUATION_SECONDS_BETWEEN_QUESTIONS = 10
DATABASE_NAME_PATTERN = r"^[A-Za-z0-9_]{1,63}$"
TABLE_NAME_PATTERN = r"^[A-Za-z0-9_]{1,63}$"

DATABASE_CONNECTION_SETTINGS = {}

DEFAULT_SERVER_SETTINGS = {
    "host": os.environ.get("POSTGRES_HOST", "localhost"),
    "port": os.environ.get("POSTGRES_PORT", "5434"),
    "user": os.environ.get("POSTGRES_READ_ONLY_USER"),
    "password": os.environ.get("POSTGRES_READ_ONLY_PASSWORD"),
}

UNSUPPORTED_REQUEST_MESSAGE = (
    "I can list tables, describe a table, run a SELECT query, or answer a question about your data. "
    "Try: List the tables in <database_name>, Describe <table_name>, "
    "SELECT * FROM <table_name>, or: How many rows are in <table_name>?"
)

FORBIDDEN_SQL_KEYWORDS = (
    "insert", "update", "delete", "merge", "into", "drop",
    "alter", "create", "truncate", "grant", "revoke", "copy",
)

FORBIDDEN_SQL_FUNCTIONS = (
    "pg_read_file", "pg_read_binary_file", "pg_ls_dir", "pg_stat_file",
    "lo_import", "lo_export", "dblink", "pg_sleep",
    "pg_terminate_backend", "pg_cancel_backend", "set_config", "pg_reload_conf",
)

FORBIDDEN_SQL_RELATIONS = (
    "pg_shadow", "pg_authid", "pg_user_mapping",
    "pg_hba_file_rules", "pg_file_settings", "pg_largeobject",
)