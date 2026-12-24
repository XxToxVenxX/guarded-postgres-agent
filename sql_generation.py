from google.genai import types

from configuration import MAXIMUM_OUTPUT_TOKENS
from custom_errors import QuestionNotAnswerableError
from gemini_client import send_request_with_retries

SQL_GENERATION_SYSTEM_INSTRUCTION = (
    "You write exactly one PostgreSQL SELECT statement that answers the user's question. "
    "Use only the tables and columns listed in the schema. Use schema-qualified table names "
    "and double-quote any identifier that contains uppercase letters. "
    "Output only the SQL, with no explanation, no markdown and no comments. "
    "Never write statements that change data. "
    "If the question cannot be answered from the schema, output exactly CANNOT_ANSWER."
)


def build_sql_generation_config():
    return types.GenerateContentConfig(
        system_instruction=SQL_GENERATION_SYSTEM_INSTRUCTION,
        temperature=0,
        max_output_tokens=MAXIMUM_OUTPUT_TOKENS,
    )


def build_sql_generation_contents(user_question, schema_text):
    prompt_text = f"Schema:\n{schema_text}\n\nQuestion: {user_question}"
    return [types.Content(role="user", parts=[types.Part(text=prompt_text)])]


def strip_code_fences(generated_text):
    stripped_text = generated_text.strip()
    if not stripped_text.startswith("```"):
        return stripped_text
    text_lines = stripped_text.splitlines()[1:]
    if text_lines and text_lines[-1].strip().startswith("```"):
        text_lines = text_lines[:-1]
    return "\n".join(text_lines).strip()


def generate_select_query(user_question, schema_text):
    model_response = send_request_with_retries(
        build_sql_generation_contents(user_question, schema_text),
        build_sql_generation_config(),
    )
    generated_text = model_response.text
    if not generated_text:
        raise RuntimeError("Gemini returned no SQL. It may have been blocked or cut off. Try rephrasing.")
    cleaned_query = strip_code_fences(generated_text)
    if cleaned_query.upper().startswith("CANNOT_ANSWER"):
        raise QuestionNotAnswerableError("That question cannot be answered from the available tables.")
    return cleaned_query


if __name__ == "__main__":
    try:
        sample_schema_text = "sales.orders(id integer, customer_id integer)\npublic.customers(id integer, email character varying)"
        print(generate_select_query("how many orders does each customer have", sample_schema_text))
    except Exception as readable_error:
        print(f"Failed: {readable_error}")