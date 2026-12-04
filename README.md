# FlyRank Internship Backend

W3 — **SQLite-backed Task API** (the earlier archive, including its AI rematch notes) — lives in [`FlyRank Internship Backend W3/`](<./FlyRank Internship Backend W3/>).

A3 — **Containerize your stack** (Postgres in Docker behind the unchanged task API) — lives in [`FlyRank Internship Backend W3 A3/`](<./FlyRank Internship Backend W3 A3/>).

BE-03 — **Auth: Login & Protect** (Supabase Auth + FastAPI bearer-protected routes) — lives in [`FlyRank Internship Backend W4 BE-03/`](<./FlyRank Internship Backend W4 BE-03/>).

BE-05 — **The polite scraper** (Books to Scrape → validated JSON with cache, delay and run report) — lives in [`FlyRank Internship Backend W5 BE-05/`](<./FlyRank Internship Backend W5 BE-05/>).

BE-07 — **Put an LLM behind your API** (book record → validated category, summary and confidence via local Ollama) — lives in [`FlyRank Internship Backend W6 BE-07/`](<./FlyRank Internship Backend W6 BE-07/>).

BE-06 - **Your first background job** (instant `202`, Inngest worker, status polling, retries, alerts, a cron heartbeat, plus idempotency and concurrency extras) - lives in [`FlyRank Internship Backend W6 BE-06/`](<./FlyRank Internship Backend W6 BE-06/>).

BE-08 - **PDF report generator** (SQLite aggregations -> branded HTML -> Playwright PDF, generate/download endpoints, same-day idempotency, plus async Inngest job and Monday cron) - lives in [`FlyRank Internship Backend W6 BE-08/`](<./FlyRank Internship Backend W6 BE-08/>).

BE-09 - **AI decision flow** (React Flow YES/NO canvas -> Inngest step per node -> local Ollama decisions -> live trace, logs, history and JSON import/export) - lives in [`FlyRank Internship Backend W6 BE-09/`](<./FlyRank Internship Backend W6 BE-09/>).

From the repository root:

W3 (SQLite archive):

```cmd
cd "FlyRank Internship Backend W3"
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload
```

A3:

```cmd
cd "FlyRank Internship Backend W3 A3"
copy .env.example .env
docker compose up
```

BE-03:

```cmd
cd "FlyRank Internship Backend W4 BE-03"
copy .env.example .env
python -m pip install -r requirements.txt
python run.py
```

BE-05:

```cmd
cd "FlyRank Internship Backend W5 BE-05"
python -m pip install -r requirements.txt
python src/main.py
```

BE-07 (needs local Ollama; no paid key):

```cmd
cd "FlyRank Internship Backend W6 BE-07"
copy .env.example .env
python -m pip install -r requirements.txt
ollama pull qwen2.5:3b
python -m uvicorn src.main:app --reload --port 8010
```

BE-06 (needs local Ollama and Node.js; two terminals):

```cmd
cd "FlyRank Internship Backend W6 BE-06"
python -m pip install -r requirements.txt
set INNGEST_DEV=1
python -m uvicorn src.main:app --port 8000
```

```cmd
cd "FlyRank Internship Backend W6 BE-06"
npx inngest-cli@latest dev -u http://localhost:8000/api/inngest --no-discovery
```

BE-08:

```cmd
cd "FlyRank Internship Backend W6 BE-08"
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m src.seed
python -m uvicorn src.main:app --port 8000
```

BE-09 (needs local Ollama and Node.js; two terminals):

```cmd
cd "FlyRank Internship Backend W6 BE-09"
npm install
copy .env.example .env.local
ollama pull qwen2.5:3b
npm run dev
```

```cmd
cd "FlyRank Internship Backend W6 BE-09"
npm run inngest
```

Each folder has its own `README.md` with the full setup, proofs and evidence.

`FlyRank Internship Backend W2/` is an archived local snapshot and is gitignored. `FlyRank Internship Backend W3/` is now published here as a readable archive; its `tasks.db`, PDF and caches stay gitignored.
