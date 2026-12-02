# Your first background job (BE-06)

A small FastAPI report service where slow work leaves the request:

- `POST /reports` answers `202 Accepted` immediately with a report id.
- An Inngest function does the slow work: an 8-second sleep step, then a real
  local AI call (the same Ollama/OpenAI-compatible pattern as BE-07).
- `GET /reports/{id}` reports `pending` first, then `done` with the result, or
  `failed` with the error.
- A cron heartbeats every minute and logs pending/done/failed counts.
- Failed jobs retry twice (three attempts), then write an alert.
- Bad input is rejected with `400` before any job exists.

The report store is in memory. Restarting the API forgets reports; that is the
same small-service trade-off used in the first API assignment, not an accident.

## What you need

- Python 3.10+
- Node.js (for the Inngest Dev Server via `npx`)
- Ollama running locally with a model, for example `qwen2.5:3b`

```cmd
ollama pull qwen2.5:3b
```

Copy `.env.example` to `.env` if you want different model settings:

```text
LLM_BASE_URL=http://localhost:11434/v1/
LLM_API_KEY=ollama
LLM_MODEL=qwen2.5:3b
LLM_TIMEOUT_SECONDS=30
```

## Run it — two terminals

**Terminal 1, the API (PowerShell):**

```powershell
cd "FlyRank Internship Backend W6 BE-06"
python -m pip install -r requirements.txt
$env:INNGEST_DEV = "1"
python -m uvicorn src.main:app --port 8000
```

`INNGEST_DEV=1` tells the Python SDK to use local dev mode. On `cmd.exe` the
equivalent is `set INNGEST_DEV=1` before the `uvicorn` line.

**Terminal 2, the Inngest Dev Server:**

```cmd
cd "FlyRank Internship Backend W6 BE-06"
npx inngest-cli@latest dev -u http://localhost:8000/api/inngest --no-discovery
```

Open the dashboard at <http://localhost:8288>. The API is at
<http://localhost:8000>, and interactive API docs are at
<http://localhost:8000/docs>.

## Endpoints and functions

| Kind | Name | What it does |
| --- | --- | --- |
| Endpoint | `GET /health` | `{"status":"ok"}` |
| Endpoint | `POST /reports` | Validates `topic`, saves `pending`, sends `report/requested`, returns `202 {"id","status":"pending"}` |
| Endpoint | `GET /reports/{id}` | `pending`, `done` + `result`, or `failed` + `error`; unknown id is `404` |
| Endpoint | `GET /alerts` | Recent failure alerts from `logs/alerts.jsonl` |
| Endpoint | `/api/inngest` | Inngest discovery and execution path |
| Function | `say-hello` | Stage 1 warm-up: sleeps 5 seconds and returns a message |
| Function | `make-report` | Event `report/requested`; `do-the-slow-work` sleep, then `build-report` AI call |
| Function | `heartbeat` | Cron `* * * * *`; logs `heartbeat pending=… done=… failed=…` |

## The 202 proof

Command:

```cmd
curl -i -X POST http://localhost:8000/reports -H "Content-Type: application/json" -d "{\"topic\":\"cats\"}"
```

Real result on 2026-12-02:

```text
HTTP/1.1 202 Accepted
{"id":"edbd918976cb460486f2aba852497989","status":"pending"}
```

Measured with an HTTP client: **3 ms** from request to `202`. The model call
takes about 20 seconds and happens after the response.

Two polls of the same id:

```text
GET /reports/edbd918976cb460486f2aba852497989
HTTP/1.1 200 OK
{"id":"edbd918976cb460486f2aba852497989","topic":"cats","status":"pending", ...}

GET /reports/edbd918976cb460486f2aba852497989   # ~20 seconds later
HTTP/1.1 200 OK
{"id":"edbd918976cb460486f2aba852497989","topic":"cats","status":"done",
 "result":{"title":"Cats","summary":"Cats are popular pets ...",
           "key_points":["Cats are popular pets","Independent and affectionate",
                          "Vary in breed and temperament"],
           "model":"qwen2.5:3b"}}
```

Unknown id:

```text
GET /reports/not-a-real-id → 404 {"detail":"report not found"}
```

## Stage 3 — retries and validation

`make-report` is configured with `retries=2`, so a failing run gets exactly
three attempts. The special topic `fail` raises
`RuntimeError("The report oven is broken!")` inside `build-report`. The run
ends `Failed`, the status endpoint says `failed`, and the failure handler writes
an alert with the report id, topic and error. `GET /alerts` returns the same
information without opening a log file.

```text
POST {"topic":""}          → 400 {"detail":"topic is required"}   (no job)
POST {"topic":"fail"}      → 202 pending
after 3 attempts           → {"status":"failed","error":"The report oven is broken!"}
GET /alerts                → alert for that report id
```

**The sentence:** a temporary failure such as a dropped network connection or
a model timeout deserves a retry, but bad input such as a missing topic must be
rejected at the door with `400` because retrying it can never succeed.

## Stage 4 — the cron heartbeat

`heartbeat` has `inngest.TriggerCron(cron="* * * * *")`; no endpoint and no
event start it. Two real runs, one minute apart, each logged:

```text
heartbeat pending=0 done=0 failed=0
heartbeat pending=0 done=0 failed=0
```

**Every day at 08:00:** `0 8 * * *` (UTC unless the scheduler timezone says
otherwise).

**Every Sunday at 22:00:** `0 22 * * 0` (day-of-week `0` is Sunday).

## Dashboard evidence

The runs list shows completed reports, the failed report and the heartbeat
cron runs:

![Inngest runs list](docs/dashboard-runs.png)

The failed `make-report` run shows both steps and the error after its retries:

![Failed run with steps](docs/dashboard-failed-run.png)

All registered functions:

![Inngest functions](docs/dashboard-functions.png)

## Tests

```cmd
cd "FlyRank Internship Backend W6 BE-06"
python -m pytest -q
```

Current result: **9 passed**.

The tests cover the `202` contract, pending → done polling, `404`, missing-topic
`400` with no event sent, the `fail` worker path, the failure alert, and the
heartbeat counts. The AI call is faked in tests so the suite needs no network.

## Evidence files

| Path | What it proves |
| --- | --- |
| `docs/dashboard-runs.png` | Completed, failed and cron runs in the dashboard |
| `docs/dashboard-failed-run.png` | The two steps and the final failed error |
| `docs/dashboard-functions.png` | All registered Inngest functions |
| `logs/alerts.jsonl` | Runtime failure alerts (ignored by Git) |

## Notes and limits

- Reports and alerts are intentionally in-memory/local; a real service would
  use a database and a log sink.
- The model is local, so there is no paid API key and no credit card.
- Inngest owns retries and backoff. The AI client has SDK retries disabled, so
  there is exactly one model attempt per Inngest attempt.
- Stop each terminal with `Ctrl-C`.
