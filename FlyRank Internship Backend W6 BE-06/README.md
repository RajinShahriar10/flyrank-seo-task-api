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
- Duplicate events for the same report id build once (idempotency), at most two
  reports build at a time (concurrency), and a finished job writes an outbox
  file even if the API restarts mid-run.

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
| Endpoint | `GET /reports` | Every known report and its status (`{"reports":[...]}`) |
| Endpoint | `GET /reports/{id}` | `pending`, `done` + `result`, or `failed` + `error`; unknown id is `404` |
| Endpoint | `GET /alerts` | Recent failure alerts from `logs/alerts.jsonl` |
| Endpoint | `/api/inngest` | Inngest discovery and execution path |
| Function | `say-hello` | Stage 1 warm-up: sleeps 5 seconds and returns a message |
| Function | `make-report` | Event `report/requested`; `do-the-slow-work` sleep, `build-report` AI call, `write-outbox` file |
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

Measured with an HTTP client: **3 ms** from request to `202` on a warmed API
with an idle dev server. Under load the local dev server's event handoff can add
a second or two, still far below the model call. The model call takes about 20
seconds and happens after the response.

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

## Extras — idempotency, concurrency, outbox, durability

**Same event twice, one build.** `make-report` sets
`idempotency="event.data.id"`, so Inngest keys the run on the report id rather
than trusting the caller. Two `report/requested` events were sent with the same
`data.id` (`idem-20261203094752`) and different event ids; the second event id
(`01M8X083RRHSC9RYMS8P40132Z`) produced no second run. The dashboard shows one
run (`01M8X083T95YF5PPZP7HSJMN75`), completed, and `outbox/` contains exactly
one `idem-20261203094752.txt`. Re-sending a request is safe.

**Five reports, two at a time.** `make-report` also sets
`concurrency=[inngest.Concurrency(limit=2)]`. Five `POST /reports` calls all
returned `202` and all five events queued. The sleep step is cheap, so the
interesting queueing shows at the AI step: measured from the end of each 8-second
sleep, the five `build-report` steps started at **0 s, 0 s, 10 s, 20 s and
34 s**. The later three waited for a slot instead of hitting the model together:

```text
run 1  sleep ends 03:48:39  build starts 03:48:39  (0 s wait)
run 2  sleep ends 03:48:41  build starts 03:48:41  (0 s wait)
run 3  sleep ends 03:48:43  build starts 03:48:53  (10 s wait)
run 4  sleep ends 03:48:45  build starts 03:49:05  (20 s wait)
run 5  sleep ends 03:48:47  build starts 03:49:21  (34 s wait)
```

**When would you want a queue to be slow?** When the work is expensive or
finite — a local model with one GPU, a paid API with a rate limit, or a database
that falls over under parallel writes. A slow queue is backpressure: requests
still get `202` immediately, but the expensive step runs at a rate the resource
can survive instead of timing out or spending money in a thundering herd.

**Restart in the middle, finish anyway.** For the durability proof the function
got a third step, `write-outbox` (`src/outbox.py`), and the API was stopped
during the 8-second sleep and started again. Run
`01M8WZZRZFG7VDMET1GXY8490D` still ended `COMPLETED`, and its trace has a single
`do-the-slow-work` span: the sleep was not started over. The AI step failed once
while the API was down, then succeeded on its Inngest retry and wrote
`outbox/29da4a7e1c1649eca506c01dfbc77b9e.txt`. `GET /reports/29da4a7e…`
returned `404` afterwards because the store is in memory, which is the point —
the job's progress lived in Inngest, not in the API process. Duplicate spans in
the trace are replay records; the sleep ran once and the outbox file exists
once.

![Durable run after an API restart](docs/dashboard-durable-run.png)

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

Current result: **12 passed**.

The tests cover the `202` contract, pending → done polling, `404`, missing-topic
`400` with no event sent, the `fail` worker path, the failure alert, the
heartbeat counts, the idempotency key and concurrency limit config, the
idempotent outbox file, and `GET /reports`. The AI call is faked in tests so the
suite needs no network.

## Evidence files

| Path | What it proves |
| --- | --- |
| `docs/dashboard-runs.png` | Completed, failed and cron runs in the dashboard |
| `docs/dashboard-failed-run.png` | The two steps and the final failed error |
| `docs/dashboard-functions.png` | All registered Inngest functions |
| `docs/dashboard-durable-run.png` | The run that survived an API restart |
| `logs/alerts.jsonl` | Runtime failure alerts (ignored by Git) |
| `outbox/<id>.txt` | Finished reports written by the job (ignored by Git) |

## Notes and limits

- Reports and alerts are intentionally in-memory/local; a real service would
  use a database and a log sink.
- The model is local, so there is no paid API key and no credit card.
- Inngest owns retries and backoff. The AI client has SDK retries disabled, so
  there is exactly one model attempt per Inngest attempt.
- Idempotency and concurrency are Inngest function config, not application
  locks, so they still hold if the API process dies and comes back.
- The outbox file is the job's observable side effect: the same report id always
  overwrites the same file, so a retry cannot duplicate it.
- Stop each terminal with `Ctrl-C`.
