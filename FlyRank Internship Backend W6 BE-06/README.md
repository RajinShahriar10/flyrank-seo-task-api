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

`python -m pytest -q` → 1 passed.
