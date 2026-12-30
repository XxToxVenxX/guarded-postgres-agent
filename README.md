# Guarded PostgreSQL database agent

A command-line assistant that answers questions about PostgreSQL databases using Gemini tool calling. It can list tables, describe tables, run read-only SQL and answer plain-English data questions. It refuses everything else.

This is a learning project. The model never touches the database: it asks for a tool, and this program decides whether to run it.

## What it does

- Lists the tables of a named database as readable text.
- Describes a table (columns, types, primary keys).
- Runs a SELECT statement you type, or one the model writes after you approve it (y/n).
- Answers questions such as "How many orders were cancelled?" by choosing tools, running queries and writing a short answer.
- Remembers the current database and your last 3 questions for follow-ups ("and how many were completed?").
- Retrieves the most relevant table descriptions for each question (schema retrieval) so it needs fewer model calls.
- Declines anything unrelated to the databases.

## How it works

```mermaid
flowchart TD
    question[Your question] --> retrieval[Schema retrieval picks the 3 closest tables]
    retrieval --> model[Gemini asks for a tool]
    model --> kind{Which tool?}
    kind -->|decline| refusal[Fixed refusal message]
    kind -->|list or describe| schema[Read table details]
    kind -->|run query| guard[Query guard]
    guard -->|rejected| model
    guard -->|allowed| approval{You approve?}
    approval -->|no| stopped[Nothing runs]
    approval -->|yes| database[(PostgreSQL, read-only role and transaction)]
    database --> model
    schema --> model
    kind -->|final answer| checks[Number, limitation and truncation checks]
    checks --> answer[Answer shown to you]
```

## Example questions

Taken from an evaluation run on the test database (gemini-3.1-flash-lite, retrieval on). The evaluation runner approves queries itself; in `main.py` you are asked first.

| Question | Query the model wrote | Answer |
|---|---|---|
| How many customers are there? | `SELECT COUNT(*) FROM public.customers` | There are 5 customers in the eval_shop_db database. |
| How many orders were cancelled? | `SELECT COUNT(*) FROM public.orders WHERE status = 'cancelled'` | There are 25 cancelled orders in the eval_shop_db database. |
| What was the largest completed order amount? | `SELECT MAX(total_amount) FROM public.orders WHERE status = 'completed'` | The largest completed order amount was 990.00. |

## Safety layers

1. Only declared tools can run.
2. Tool arguments (database, table, SQL) must come from the user's text or from what is already remembered.
3. A query guard rejects comments, multiple statements, non-SELECT statements, risky keywords and functions, and system credential tables.
4. Queries run in a read-only transaction with a 5 second timeout and a 50 row limit.
5. A dedicated `agent_reader` role has explicit SELECT grants only.
6. Model-written SQL needs your approval before it runs.
7. The agent stops after 8 steps.
8. Numbers in an answer that are not found in the evidence get a warning.
9. If the model says it could not answer the exact question, the answer carries a note.
10. Declining unrelated requests, the daily-quota stop, the truncation note and the missing-table check are enforced in code, not left to the prompt.

## Files

| File | Purpose |
|---|---|
| `main.py` | Chat loop, `/new` and `/refresh` commands |
| `agent_runner.py` | Agent loop, system instruction, answer checks |
| `agent_loop.py` | Older router mode (one model call, code writes the output) |
| `agent_tools.py`, `table_listing_tool.py`, `table_description_tool.py`, `select_query_tool.py`, `decline_tool.py` | The tools |
| `query_guard.py` | SELECT validation |
| `connection_manager.py` | Finds a database, asks for credentials only when needed |
| `gemini_client.py` | Gemini client, retries, daily-quota detection, embeddings |
| `schema_cards.py` | Builds one text card per table |
| `schema_retrieval.py` | Embeds the cards, caches them in `.schema_cache/`, finds the closest tables |
| `configuration.py` | All settings |
| `run_evaluation.py`, `evaluation_scoring.py`, `eval_cases.json`, `eval_wide_cases.json` | Evaluation set and runner |
| `test_missing_claim_verification.py` | Offline test for the missing-table check |

## Setup

1. Python with a virtual environment, then `pip install -r requirements.txt`.
2. Create a `.env` file with your database settings. Keep it outside the project folder. The program looks for it at `~/.guarded_postgres_agent/.env` (on Windows, `C:\Users\<you>\.guarded_postgres_agent\.env`):
   ```
   POSTGRES_HOST=localhost
   POSTGRES_PORT=5434
   POSTGRES_READ_ONLY_USER=agent_reader
   POSTGRES_READ_ONLY_PASSWORD=your_password
   ```
   To keep the file somewhere else, set the `GUARDED_AGENT_ENV_FILE` environment variable to its full path. In PowerShell:
   ```
   [Environment]::SetEnvironmentVariable("GUARDED_AGENT_ENV_FILE", "<full path to your .env file>", "User")
   ```
   Set your Gemini API key as the `GEMINI_API_KEY` environment variable (or add it as a line in the same `.env` file):
   ```
   [Environment]::SetEnvironmentVariable("GEMINI_API_KEY", "<your key>", "User")
   ```
   Restart your terminal or IDE after setting environment variables.
3. Create the read-only role once, then grant it access to each database:
   ```
   GRANT CONNECT ON DATABASE your_db TO agent_reader;
   GRANT USAGE ON SCHEMA public TO agent_reader;
   GRANT SELECT ON ALL TABLES IN SCHEMA public TO agent_reader;
   ```
   Repeat the last two lines for every other schema. A new database needs these grants before the agent can see its tables.
4. Run `python main.py` (use a real terminal; password prompts need one).

## Test databases

Run these as a PostgreSQL administrator, in pgAdmin's Query Tool or `psql`.

1. Create the read-only role once, using the password from your `.env` file:
   ```
   CREATE ROLE agent_reader LOGIN PASSWORD 'your_password';
   ```
2. Create three empty databases, one statement at a time:
   ```
   CREATE DATABASE eval_shop_db;
   CREATE DATABASE eval_wide_db;
   CREATE DATABASE multi_schema_test_db;
   ```
3. Connect to each database and run its files in this order. The seed files include the grants.

| Database | Build | Check |
|---|---|---|
| `eval_shop_db` | `eval_shop_db_seed.sql`, then `eval_seed_harder_cases.sql` | `eval_shop_db_verify.sql`, `eval_verify_harder_cases.sql` |
| `eval_wide_db` | `eval_wide_db_seed.sql` | `eval_wide_db_verify.sql` |
| `multi_schema_test_db` | `multi_schema_test_db_seed.sql` | `multi_schema_test_db_verify.sql` |

Every row from the `eval_shop_db_verify.sql` and `multi_schema_test_db_verify.sql` checks should say `OK`.

## Using it

Name a database first, for example `eval_shop_db`, then ask questions. Commands: `/new` forgets earlier questions, `/refresh` reloads table details after a schema change. Press Enter on an empty line to quit.

## Evaluation

```
python run_evaluation.py
python run_evaluation.py --only 1,2,16
python run_evaluation.py --retrieval off
python run_evaluation.py --database eval_wide_db --cases eval_wide_cases.json
python run_evaluation.py --model <model name> --timeout 120
```

See [Test databases](#test-databases) to build the data these cases expect. Reports are saved in `evaluation_reports/`.

Results so far (gemini-3.5-flash-lite for the first 30 cases, gemini-3.1-flash-lite for the rest): after fixing the failures they exposed, every case passes. Fixes were made against these same cases, so this is a regression set and not proof of general accuracy. Schema retrieval cut chat calls per question from 5.5 to 2.4 on the 4-table database and from 4.3 to 1.9 on a 25-table database, with the same pass rate. Ten to thirty cases per run is a small sample.

## What is sent to Gemini

Table and column names, up to 20 result rows per query, your last 3 questions and answers, and the closest table descriptions. Sampled column values are included only for databases listed in `SAMPLED_VALUES_ALLOWED_DATABASES`. Passwords are never sent. Do not point this at data you may not share with the API provider; free-tier terms may differ from paid terms.

## Known limits

- The free tier has small daily request limits; the program stops with a clear message when one is used up.
- The model only sees the first 20 rows of a result.
- Retrieval picks the 3 closest tables; the agent can still call `list_tables` and `describe_table`.
- Cards are cached for 24 hours unless you type `/refresh`.
- Not yet tested: schemas much larger than 25 tables.
