import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from configuration import (
    LOG_DIRECTORY_NAME,
    LOG_FILE_BACKUP_COUNT,
    LOG_FILE_MAXIMUM_BYTES,
    LOG_FILE_NAME,
    LOG_LEVEL_NAME,
    LOG_VALUE_MAXIMUM_CHARACTERS,
)

BASE_LOGGER_NAME = "guarded_agent"
LOG_LINE_FORMAT = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
LOG_DIRECTORY = Path(__file__).parent / LOG_DIRECTORY_NAME

base_logger = logging.getLogger(BASE_LOGGER_NAME)
base_logger.addHandler(logging.NullHandler())
base_logger.propagate = False


def get_logger(module_name):
    return base_logger.getChild(module_name)


def shorten_for_log(value):
    value_text = repr(value)
    if len(value_text) > LOG_VALUE_MAXIMUM_CHARACTERS:
        return value_text[: LOG_VALUE_MAXIMUM_CHARACTERS - 3] + "..."
    return value_text


def build_log_file_handler(log_directory):
    log_directory.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        log_directory / LOG_FILE_NAME,
        maxBytes=LOG_FILE_MAXIMUM_BYTES,
        backupCount=LOG_FILE_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(logging.Formatter(LOG_LINE_FORMAT))
    return file_handler


def remove_log_file_handlers():
    for existing_handler in list(base_logger.handlers):
        if isinstance(existing_handler, RotatingFileHandler):
            base_logger.removeHandler(existing_handler)
            existing_handler.close()


def setup_logging(log_directory=LOG_DIRECTORY):
    remove_log_file_handlers()
    try:
        file_handler = build_log_file_handler(log_directory)
    except OSError as log_file_error:
        print(f"Logging is off. Could not open the log file: {log_file_error}")
        return False
    base_logger.addHandler(file_handler)
    base_logger.setLevel(LOG_LEVEL_NAME)
    return True
