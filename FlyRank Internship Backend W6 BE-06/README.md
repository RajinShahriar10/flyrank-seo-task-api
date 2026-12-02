# Your first background job (BE-06)

A small FastAPI service where slow work leaves the request: the endpoint answers `202` immediately, an Inngest function does the work, and a status endpoint reports progress. A cron function also runs on the clock with no request at all.

The slow work is a real AI call: the same local Ollama pattern used in BE-07 turns a topic into a short structured report.

## Stage 0 — hello server

Every job system starts as a normal API.

```cmd
cd "FlyRank Internship Backend W6 BE-06"
python -m pip install -r requirements.txt
python -m uvicorn src.main:app --reload --port 8000
```

In a second terminal:

```cmd
curl -i http://localhost:8000/health
```

Real result:

```text
HTTP/1.1 200 OK
{"status":"ok"}
```

`python -m pytest -q` → 9 passed.

## Stage 2 — 202 now, report later

`POST /reports` only writes a pending row and sends `report/requested`. The
`make-report` function sleeps, calls the local `qwen2.5:3b` model, and saves the
result. `GET /reports/{id}` reports `pending` first, then `done` with the result.

Real run on 2026-12-02:

```text
POST /reports 202 in 3 ms
{"id":"edbd918976cb460486f2aba852497989","status":"pending"}

GET /reports/edbd...  → status: pending
GET /reports/edbd...  → status: done
result.title = "Cats"
result.model = "qwen2.5:3b"
```

The request is milliseconds even though the model call takes about 20 seconds.

## Stage 3 — retries and the two kinds of failure

`make-report` has `retries=2`, so a failing job gets three attempts with
backoff. The `fail` topic raises `RuntimeError("The report oven is broken!")`
inside `build-report`; the run ends `Failed` and the failure handler marks the
report failed and writes `logs/alerts.jsonl`. `GET /alerts` shows the alert.

```text
POST {"topic":""} → 400 {"detail":"topic is required"} (no job, no event)
POST {"topic":"fail"} → 202 pending
after 3 attempts → {"status":"failed","error":"The report oven is broken!"}
GET /alerts → alert with the report id, topic and error
```

A temporary failure (network, model timeout) deserves a retry; bad input
(missing topic) is rejected at the door with `400` before any job exists.

## Stage 4 — the clock knocks

`heartbeat` uses `inngest.TriggerCron(cron="* * * * *")` and logs one line per
run. Two real runs, one minute apart, each logged:

```text
heartbeat pending=0 done=0 failed=0
heartbeat pending=0 done=0 failed=0
```

- Every day at 08:00 UTC: `0 8 * * *`
- Every Sunday at 22:00 UTC: `0 22 * * 0`
