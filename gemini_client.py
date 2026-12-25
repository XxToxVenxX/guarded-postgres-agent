import os
import time

from google import genai
from google.genai import errors, types

from configuration import EMBEDDING_DIMENSIONS, EMBEDDING_MODEL_NAME, MODEL_NAME, REQUEST_TIMEOUT_MILLISECONDS
from custom_errors import DailyQuotaExhaustedError
from logging_setup import get_logger

RETRYABLE_STATUS_CODES = (429, 500, 503, 504)
DAILY_QUOTA_PHRASES = ("per day", "perday")
MAXIMUM_REQUEST_ATTEMPTS = 3
SECONDS_TO_WAIT_PER_ATTEMPT = 15

retry_events = []
gemini_logger = get_logger("gemini_client")


def create_gemini_client():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set. Add it to your .env file.")
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MILLISECONDS),
    )


client = create_gemini_client()


def wait_before_retrying(attempt_number, status_code):
    wait_seconds = SECONDS_TO_WAIT_PER_ATTEMPT * attempt_number
    retry_events.append({"status_code": status_code, "wait_seconds": wait_seconds})
    gemini_logger.warning("HTTP %s, retrying in %s seconds", status_code, wait_seconds)
    print(f"Gemini is busy or rate limited. Waiting {wait_seconds} seconds before retrying...")
    time.sleep(wait_seconds)


def build_readable_network_error_message(network_error):
    lowered_message = str(network_error).lower()
    if "getaddrinfo failed" in lowered_message or "name or service not known" in lowered_message:
        return "No internet connection. Check your network and try again."
    if "timed out" in lowered_message or "timeout" in lowered_message:
        return "Gemini took too long to respond. Try again in a moment."
    return f"Could not reach Gemini: {network_error}"


def is_daily_quota_exhausted(api_error):
    if api_error.code != 429:
        return False
    lowered_message = str(api_error.message).lower()
    return any(phrase in lowered_message for phrase in DAILY_QUOTA_PHRASES)


def run_request_with_retries(send_request, model_name_for_messages):
    last_api_error = None
    for attempt_number in range(1, MAXIMUM_REQUEST_ATTEMPTS + 1):
        try:
            return send_request()
        except errors.APIError as api_error:
            last_api_error = api_error
            if is_daily_quota_exhausted(api_error):
                gemini_logger.error("daily quota used up for %s", model_name_for_messages)
                raise DailyQuotaExhaustedError(
                    f"The daily free-tier quota for {model_name_for_messages} is used up. "
                    "Try again after it resets, or use a different model."
                ) from api_error
            is_last_attempt = attempt_number == MAXIMUM_REQUEST_ATTEMPTS
            if api_error.code not in RETRYABLE_STATUS_CODES or is_last_attempt:
                break
            wait_before_retrying(attempt_number, api_error.code)
        except Exception as unexpected_error:
            gemini_logger.error(
                "request to %s failed with %s: %r",
                model_name_for_messages, type(unexpected_error).__name__, str(unexpected_error),
            )
            raise RuntimeError(build_readable_network_error_message(unexpected_error)) from unexpected_error
    gemini_logger.error(
        "request to %s failed with HTTP %s: %r",
        model_name_for_messages, last_api_error.code, str(last_api_error.message),
    )
    raise RuntimeError(
        f"Gemini request failed (HTTP {last_api_error.code}): {last_api_error.message}"
    ) from last_api_error


def send_request_with_retries(conversation_contents, generation_config):
    return run_request_with_retries(
        lambda: client.models.generate_content(
            model=MODEL_NAME,
            contents=conversation_contents,
            config=generation_config,
        ),
        MODEL_NAME,
    )


def send_embedding_request_with_retries(texts_to_embed, task_type):
    return run_request_with_retries(
        lambda: client.models.embed_content(
            model=EMBEDDING_MODEL_NAME,
            contents=texts_to_embed,
            config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=EMBEDDING_DIMENSIONS),
        ),
        EMBEDDING_MODEL_NAME,
    )
