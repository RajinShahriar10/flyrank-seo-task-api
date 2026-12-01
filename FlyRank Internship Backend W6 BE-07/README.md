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
