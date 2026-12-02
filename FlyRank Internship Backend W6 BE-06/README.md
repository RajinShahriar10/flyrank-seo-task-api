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

`python -m pytest -q` → 5 passed.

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
