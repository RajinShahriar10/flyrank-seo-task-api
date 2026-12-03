"""FastAPI app for BE-06: accept now, work later, report status."""

from __future__ import annotations

import uuid

import inngest
import inngest.fast_api
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from src.alerts import read_alerts, send_alert
from src.functions import heartbeat, make_report, say_hello
from src.inngest_client import inngest_client
from src.store import create_report, get_report, list_reports, mark_failed

app = FastAPI(title="BE-06 background jobs", version="1.0.0")


class ReportRequest(BaseModel):
    topic: str | None = None


@app.exception_handler(RequestValidationError)
async def bad_request(_request: Request, _exc: RequestValidationError) -> JSONResponse:
    """A malformed body is a 400 at the door, not a retryable job."""
    return JSONResponse(status_code=400, content={"detail": "topic is required"})


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/reports", status_code=202)
async def request_report(payload: ReportRequest) -> JSONResponse:
    topic = (payload.topic or "").strip()
    if not topic:
        return JSONResponse(status_code=400, content={"detail": "topic is required"})

    report_id = uuid.uuid4().hex
    report = create_report(report_id, topic)

    try:
        await inngest_client.send(
            inngest.Event(
                name="report/requested",
                data={"id": report_id, "topic": topic},
            )
        )
    except Exception:
        mark_failed(report_id, "could not enqueue report job")
        send_alert(report_id, topic, f"could not enqueue report {report_id}")
        return JSONResponse(
            status_code=503,
            content={"detail": "could not enqueue report job"},
        )

    return JSONResponse(
        status_code=202,
        content={"id": report["id"], "status": report["status"]},
    )


@app.get("/reports")
def reports() -> dict[str, list[dict]]:
    return {"reports": list_reports()}


@app.get("/reports/{report_id}")
def report_status(report_id: str) -> JSONResponse:
    report = get_report(report_id)
    if report is None:
        return JSONResponse(status_code=404, content={"detail": "report not found"})
    return JSONResponse(status_code=200, content=report)


@app.get("/alerts")
def alerts() -> dict[str, list[dict]]:
    return {"alerts": read_alerts()}


# Inngest calls this path to discover and execute functions.
inngest.fast_api.serve(app, inngest_client, [say_hello, make_report, heartbeat])
