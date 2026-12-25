import json
import math
import sys
import time
from pathlib import Path

from configuration import (
    EMBEDDING_BATCH_SIZE,
    EMBEDDING_DIMENSIONS,
    EMBEDDING_MODEL_NAME,
    MAXIMUM_QUESTION_CHARACTERS,
    RETRIEVED_TABLE_COUNT,
    SCHEMA_CACHE_DIRECTORY_NAME,
    SCHEMA_CACHE_MAXIMUM_AGE_SECONDS,
)
from connection_manager import validate_database_name
from gemini_client import send_embedding_request_with_retries
from logging_setup import get_logger
from schema_cards import build_schema_cards

retrieval_logger = get_logger("schema_retrieval")

SCHEMA_CACHE_DIRECTORY = Path(__file__).parent / SCHEMA_CACHE_DIRECTORY_NAME
DOCUMENT_TASK_TYPE = "RETRIEVAL_DOCUMENT"
QUERY_TASK_TYPE = "RETRIEVAL_QUERY"


def build_cache_file_path(validated_database_name):
    return SCHEMA_CACHE_DIRECTORY / f"{validated_database_name.lower()}.json"


def read_cache_payload(cache_file_path):
    try:
        return json.loads(cache_file_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (json.JSONDecodeError, OSError) as read_error:
        retrieval_logger.warning("could not read schema cache %s: %r", cache_file_path.name, str(read_error))
        return None


def write_cache_payload(cache_file_path, cache_payload):
    try:
        cache_file_path.parent.mkdir(exist_ok=True)
        cache_file_path.write_text(json.dumps(cache_payload), encoding="utf-8")
        return True
    except OSError as write_error:
        retrieval_logger.warning("could not write schema cache %s: %r", cache_file_path.name, str(write_error))
        return False


def are_cached_vectors_compatible(cache_payload):
    if not isinstance(cache_payload, dict):
        return False
    is_same_model = cache_payload.get("model") == EMBEDDING_MODEL_NAME
    is_same_size = cache_payload.get("dimensions") == EMBEDDING_DIMENSIONS
    return is_same_model and is_same_size and bool(cache_payload.get("cards"))


def is_cache_payload_usable(cache_payload):
    if not are_cached_vectors_compatible(cache_payload):
        return False
    age_seconds = time.time() - cache_payload.get("created_at", 0)
    return age_seconds < SCHEMA_CACHE_MAXIMUM_AGE_SECONDS


def embed_texts(texts_to_embed, task_type):
    vectors = []
    for batch_start in range(0, len(texts_to_embed), EMBEDDING_BATCH_SIZE):
        text_batch = texts_to_embed[batch_start : batch_start + EMBEDDING_BATCH_SIZE]
        embedding_response = send_embedding_request_with_retries(text_batch, task_type)
        batch_vectors = [list(embedding.values) for embedding in (embedding_response.embeddings or [])]
        if len(batch_vectors) != len(text_batch):
            raise RuntimeError("The embedding service returned a different number of vectors than requested.")
        vectors.extend(batch_vectors)
    return vectors


def build_cards_with_vectors(requested_database_name, previous_cards):
    _, schema_cards = build_schema_cards(requested_database_name)
    previous_vectors_by_text = {card["text"]: card["vector"] for card in (previous_cards or [])}
    texts_needing_vectors = [card["text"] for card in schema_cards if card["text"] not in previous_vectors_by_text]
    new_vectors = embed_texts(texts_needing_vectors, DOCUMENT_TASK_TYPE) if texts_needing_vectors else []
    previous_vectors_by_text.update(dict(zip(texts_needing_vectors, new_vectors)))
    return [{**card, "vector": previous_vectors_by_text[card["text"]]} for card in schema_cards]


def load_cards_with_vectors(requested_database_name, force_refresh=False):
    validated_database_name = validate_database_name(requested_database_name)
    cache_file_path = build_cache_file_path(validated_database_name)
    cache_payload = read_cache_payload(cache_file_path)
    if not force_refresh and is_cache_payload_usable(cache_payload):
        return cache_payload["cards"]
    previous_cards = cache_payload["cards"] if are_cached_vectors_compatible(cache_payload) else None
    cards_with_vectors = build_cards_with_vectors(validated_database_name, previous_cards)
    write_cache_payload(
        cache_file_path,
        {
            "model": EMBEDDING_MODEL_NAME,
            "dimensions": EMBEDDING_DIMENSIONS,
            "created_at": time.time(),
            "cards": cards_with_vectors,
        },
    )
    return cards_with_vectors


def calculate_cosine_similarity(first_vector, second_vector):
    dot_product = sum(first * second for first, second in zip(first_vector, second_vector))
    first_length = math.sqrt(sum(value * value for value in first_vector))
    second_length = math.sqrt(sum(value * value for value in second_vector))
    if first_length == 0 or second_length == 0:
        return 0.0
    return dot_product / (first_length * second_length)


def retrieve_relevant_cards(requested_database_name, question_text, force_refresh=False, table_count=RETRIEVED_TABLE_COUNT):
    if not isinstance(question_text, str) or not question_text.strip():
        raise RuntimeError("A question is required to look up relevant tables.")
    cards_with_vectors = load_cards_with_vectors(requested_database_name, force_refresh)
    question_vector = embed_texts([question_text.strip()[:MAXIMUM_QUESTION_CHARACTERS]], QUERY_TASK_TYPE)[0]
    scored_cards = [
        (card, calculate_cosine_similarity(question_vector, card["vector"])) for card in cards_with_vectors
    ]
    scored_cards.sort(key=lambda scored_card: scored_card[1], reverse=True)
    return scored_cards[:table_count]


RETRIEVAL_TEST_QUESTIONS = [
    ("How many customers are from India?", "public.customers"),
    ("What is the total value of completed orders?", "public.orders"),
    ("How many shipments did DHL handle?", "public.shipments"),
    ("Why were orders archived?", "archive.orders"),
    ("Which carrier shipped order 40?", "public.shipments"),
    ("Show all customer emails", "public.customers"),
]


def run_retrieval_self_test(database_name_to_test, should_refresh):
    top_one_hits = 0
    for question_index, (test_question, expected_table) in enumerate(RETRIEVAL_TEST_QUESTIONS):
        ranked_cards = retrieve_relevant_cards(database_name_to_test, test_question, force_refresh=should_refresh and question_index == 0)
        ranking_text = ", ".join(f"{card['table']} ({score:.3f})" for card, score in ranked_cards)
        is_hit = ranked_cards[0][0]["table"] == expected_table
        top_one_hits += int(is_hit)
        print(f"{'HIT ' if is_hit else 'MISS'} {test_question}\n     expected {expected_table}; got {ranking_text}")
    print(f"\nTop-1 hits: {top_one_hits} of {len(RETRIEVAL_TEST_QUESTIONS)}")


def run_single_question_lookup(database_name_to_test, question_text, should_refresh):
    ranked_cards = retrieve_relevant_cards(database_name_to_test, question_text, force_refresh=should_refresh, table_count=5)
    for card, score in ranked_cards:
        print(f"{score:.3f}  {card['table']}")


def read_value_after_flag(flag_name):
    if flag_name not in sys.argv:
        return None
    flag_position = sys.argv.index(flag_name)
    return sys.argv[flag_position + 1] if flag_position + 1 < len(sys.argv) else None


if __name__ == "__main__":
    asked_question = read_value_after_flag("--ask")
    command_line_arguments = [
        argument for argument in sys.argv[1:] if not argument.startswith("--") and argument != asked_question
    ]
    database_name_to_test = command_line_arguments[0] if command_line_arguments else "eval_shop_db"
    try:
        if asked_question:
            run_single_question_lookup(database_name_to_test, asked_question, "--refresh" in sys.argv)
        else:
            run_retrieval_self_test(database_name_to_test, "--refresh" in sys.argv)
    except Exception as readable_error:
        print(f"Failed: {readable_error}")
