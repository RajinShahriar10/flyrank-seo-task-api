# Put an LLM behind your API (BE-07)

One FastAPI endpoint that takes a messy book record from the BE-05 scraper and returns a fixed, validated JSON judgement — with a timeout, bounded retries, a repair retry, a cost log, a kill switch and an eight-case eval.

## Stage 0 — provider and job

**Provider lane:** Ollama, local and free. `gemma3:1b` was already installed and answering on `http://localhost:11434/v1/`. No account, key or credit card was needed; the API key value is the literal string `ollama`, which Ollama ignores.

Only three environment variables differ between this local provider and an OpenAI-compatible hosted one: `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL`. That is why no provider is hard-coded in the code.

```cmd
copy .env.example .env
python -m pip install -r requirements.txt
python -m src.llm.hello
```

The last command printed a response containing `ready`. `.env` is gitignored; `.env.example` is committed with no real secret.

The job card is in `JOB-CARD.md`. It passes the three PDF rules: closed output (four fields, closed lists), one decision (one record in, one judgement out), and a human could grade the category from the title and description.

## Stage 1 — contract before model

The route is `POST /enrich`. Input is checked by Pydantic **before** any model call; a bad field returns `400 {"error":"invalid <field>: ..."}`. The output model has enums for `category` and `quality_flags`, a bounded `confidence`, and a one-line summary.

With `LLM_STUB=1`, no network call happens and the endpoint returns a schema-valid object:

```cmd
set LLM_STUB=1 && python -m uvicorn src.main:app --reload --port 8010
```

Valid request:

```cmd
curl -i -X POST http://127.0.0.1:8010/enrich -H "Content-Type: application/json" -d "{\"title\":\"Sapiens: A Brief History of Humankind\",\"description\":\"A sweeping history of how Homo sapiens came to dominate the planet.\",\"price_gbp\":14.99,\"rating_text\":\"Five\"}"
HTTP/1.1 200 OK
{"category":"other","one_line_summary":"Stubbed classification for offline checks.","quality_flags":["vague_description"],"confidence":0.0}
```

Deliberately broken request (missing `title`):

```cmd
curl -i -X POST http://127.0.0.1:8010/enrich -H "Content-Type: application/json" -d "{\"description\":\"No title here.\",\"price_gbp\":9.99}"
HTTP/1.1 400 Bad Request
{"error":"invalid title: Field required"}
```

`python -m pytest -q` → **5 passed** at this stage. Every rejected request is a model call we did not spend.

## Stage 2 — prompt v1 is a specification

The full prompt lives in `prompts/book-enrich-v1.md`, not in a route handler. Its five parts are role/job, exact output shape, rules, when-unsure behaviour and three examples. The book text is JSON-encoded and sent as a **user** message; it is never concatenated into the system prompt, so text like "ignore your instructions" stays data.

Only `title` and `description` are sent. `price_gbp` and `rating_text` are accepted for BE-05 compatibility but kept out of the model input — arithmetic and exact lookups are code's job, not the model's.

With `LLM_STUB` unset, three real inputs produced:

1. Sapiens → `non_fiction`, but wrapped in a ```json fence and missing two fields.
2. Sharp Objects → complete and correct `fiction` JSON.
3. Mystery Book → correct `other` with `vague_description`, but confidence `0.7` even though the prompt asks for below `0.5`.

That surprise is exactly why Stage 3 parses and validates instead of trusting pretty text. At this temporary stage the endpoint returned raw text in `raw_model_text`; the final contract never does.
