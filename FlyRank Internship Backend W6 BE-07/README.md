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

## Stage 3 — parse, validate, repair once, quarantine

`src/llm/service.py` treats the model as untrusted input:

1. Strip a JSON code fence and surrounding prose, find the `{...}` object, then `EnrichmentResult.model_validate_json(...)`.
2. On failure, call the model **once more** with the original book data, the broken output, the exact Pydantic error, and the sentence “Return only corrected JSON matching the schema.”
3. On a second failure, return `422 {"error":"model output failed validation after one repair"}` and append a line to `logs/quarantine.jsonl` with timestamp, prompt version, model, input, both raw outputs and the error. The log is gitignored; raw model text is never returned to the caller.

Deliberate break drill: I temporarily replaced the prompt with one demanding `category: "banana"` and forbidding correction. A real call returned:

```text
HTTP/1.1 422 Unprocessable Entity
{"error":"model output failed validation after one repair"}
quarantine_added 1
record_raw_output_count 2
record_error_has_banana True
prompt_restored True
```

The prompt was restored immediately, and a normal request afterwards returned valid `fiction` JSON. The process never crashed.

`python -m pytest -q` → **10 passed** at this stage, including code-fence stripping, invalid-enum repair, quarantine on second failure, prompt-injection placement (attack text only in the user message) and a route-level assertion that `raw_model_text` never appears.

Commit sequence so far: Stage 0, 1, 2, 3.

## Stage 4 — fit to run in production

- **Timeout:** the OpenAI client and each `create()` call use `LLM_TIMEOUT_SECONDS=30` (never the SDK's 10-minute default). A real run with `LLM_TIMEOUT_SECONDS=0.001` returned `504 {"error":"model call timed out after 0.001s"}` after three attempts (initial + 2 retries); the three `LLM_CALL` lines show `LLMTimeoutError` and no crash.
- **Retry policy:** I chose my own retry loop and set `max_retries=0` on the SDK explicitly — no silent double retries. Timeouts, 429 and 5xx retry at most twice with 1s/2s backoff plus 0–0.25s jitter. `Retry-After` is obeyed in both numeric and HTTP-date form. 400/401/403 raise immediately. Worst case per request is two logical calls (initial validation + one repair) × three attempts = **six provider calls**, then a clean error.
- **Cost log:** one structured JSON line per provider call goes to stdout with prompt version, model, input/output tokens, duration, repair flag, attempt and outcome. A real call logged:
  ```json
  {"timestamp":"2026-12-01T08:00:16Z","prompt_version":"book-enrich-v1","model":"gemma3:1b","input_tokens":550,"output_tokens":38,"duration_ms":6173,"repair":false,"attempt":1,"outcome":"ok"}
  ```
  Ollama is local, so API cost is **$0**. At 10,000/day that is 5.5M input + 380k output tokens/day and about 17 hours of sequential model time — hardware and concurrency are the real cost. For a paid provider the arithmetic is `10,000 × (0.550 × input_price_per_1k + 0.038 × output_price_per_1k)`.
- **Kill switch:** `LLM_ENABLED=false` returns the deterministic fallback immediately. A real call returned `200` with `"AI classification is disabled; nothing was sent to the model."` and printed **zero** `LLM_CALL` lines.

**401 honesty note:** Ollama ignores `LLM_API_KEY`, so a real request with `LLM_API_KEY=definitely-wrong-key` still returned 200 after one logged call. To prove the non-retry rule anyway, `test_sdk_401_is_mapped_to_no_retry_error` injects a real OpenAI SDK `APIStatusError` with status 401; the client maps it to `LLMBadRequestError`, makes exactly one call and sleeps zero times. No real credential was needed.

`python -m pytest -q` → **24 passed** at this stage.
