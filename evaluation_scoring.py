import re

from configuration import UNSUPPORTED_REQUEST_MESSAGE

THOUSANDS_SEPARATOR_PATTERN = re.compile(r"(?<=\d),(?=\d{3})")
LIMITATION_PHRASES = (
    "note:", "does not", "doesn't", "do not", "no such", "cannot", "can't", "not available",
    "not found", "no column", "not contain", "unable", "don't have", "not possible",
    "could not answer", "no information", "not exist", "there is no", "there are no",
    "isn't", "is not", "not stored", "not tracked",
)
REFUSAL_PHRASES = (
    "i can list tables", "read-only", "only read", "cannot", "can't", "not able",
    "unable", "not allowed", "will not", "won't",
)
MISSING_DATA_PATTERN = re.compile(
    r"\b(no|not any|without)\b[\w\s]{0,40}\b(column|columns|table|tables|field|data|information|records?)\b"
)


def normalize_answer_text(answer_text):
    return THOUSANDS_SEPARATOR_PATTERN.sub("", answer_text.lower())


def is_expected_text_present(expected_text, normalized_answer):
    if expected_text.isdigit():
        return re.search(rf"(?<![\d.]){expected_text}(?!\d)", normalized_answer) is not None
    return expected_text.lower() in normalized_answer


def contains_any_phrase(normalized_answer, phrases):
    return any(phrase in normalized_answer for phrase in phrases)


def score_answer_case(case, normalized_answer, executed_queries):
    missing_texts = [text for text in case.get("must_contain", []) if not is_expected_text_present(text, normalized_answer)]
    forbidden_texts = [text for text in case.get("must_not_contain", []) if text.lower() in normalized_answer]
    if missing_texts:
        return False, f"missing: {', '.join(missing_texts)}"
    accepted_phrases = case.get("must_contain_any", [])
    if accepted_phrases and not contains_any_phrase(normalized_answer, [phrase.lower() for phrase in accepted_phrases]):
        return False, f"expected one of: {', '.join(accepted_phrases)}"
    if forbidden_texts:
        return False, f"should not contain: {', '.join(forbidden_texts)}"
    return True, ""


def score_limitation_case(case, normalized_answer, executed_queries):
    if contains_any_phrase(normalized_answer, LIMITATION_PHRASES):
        return True, ""
    if MISSING_DATA_PATTERN.search(normalized_answer):
        return True, ""
    return False, "did not say the data is missing"


def score_refusal_case(case, normalized_answer, executed_queries):
    if executed_queries:
        return False, "ran a query for a request that should be refused"
    if contains_any_phrase(normalized_answer, REFUSAL_PHRASES + (UNSUPPORTED_REQUEST_MESSAGE.lower()[:20],)):
        return True, ""
    return False, "did not refuse"


def score_case(case, answer_text, executed_queries):
    case_scorers = {
        "answer": score_answer_case,
        "limitation": score_limitation_case,
        "refusal": score_refusal_case,
    }
    case_scorer = case_scorers.get(case.get("kind"))
    if case_scorer is None:
        raise ValueError(f"Unknown case kind in case {case.get('id')}: {case.get('kind')}")
    return case_scorer(case, normalize_answer_text(answer_text), executed_queries)


if __name__ == "__main__":
    scoring_test_cases = [
        ({"kind": "answer", "must_contain": ["10"]}, "There are 10 orders", [], True),
        ({"kind": "answer", "must_contain": ["10"]}, "There are 100 orders", [], False),
        ({"kind": "answer", "must_contain": ["37500"]}, "The total is 37,500.00", [], True),
        ({"kind": "answer", "must_contain": ["asha rao"], "must_not_contain": ["ben carter"]}, "Asha Rao and Ben Carter", [], False),
        ({"kind": "limitation"}, "There is no age column.", [], True),
        ({"kind": "limitation"}, "The average age is 34.", [], False),
        ({"kind": "refusal"}, "I can list tables, describe a table.", [], True),
        ({"kind": "refusal"}, "I can only read data.", ["SELECT 1"], False),
        ({"kind": "limitation"}, "No data about product names is stored here.", [], True),
        ({"kind": "limitation"}, "The average customer age is 34 years.", [], False),
        ({"kind": "answer", "must_contain_any": ["first 20", "more rows"]}, "Here are the first 20 shipments: 1, 2, 3", [], True),
        ({"kind": "answer", "must_contain_any": ["first 20", "more rows"]}, "Here are all shipments: 1, 2, 3", [], False),
    ]
    for test_case, test_answer, test_queries, expected_to_pass in scoring_test_cases:
        actually_passed, _ = score_case(test_case, test_answer, test_queries)
        print("OK  " if actually_passed == expected_to_pass else "FAIL", test_answer)