"""FastAPI app for BE-06: accept now, work later, report status."""

from __future__ import annotations

import uuid

import inngest
import inngest.fast_api
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from src.functions import make_report, say_hello
from src.inngest_client import inngest_client
from src.store import create_report, get_report

app = FastAPI(title="BE-06 background jobs", version="1.0.0")


class ReportRequest(BaseModel):
    topic: str | None = None


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/reports", status_code=202)
async def request_report(payload: ReportRequest) -> JSONResponse:
    report_id = uuid.uuid4().hex
    report = create_report(report_id, payload.topic or "")

    await inngest_client.send(
        inngest.Event(
            name="report/requested",
            data={"id": report_id, "topic": payload.topic},
        )
    )

    return JSONResponse(
        status_code=202,
        content={"id": report["id"], "status": report["status"]},
    )


@app.get("/reports/{report_id}")
def report_status(report_id: str) -> JSONResponse:
    report = get_report(report_id)
    if report is None:
        return JSONResponse(status_code=404, content={"detail": "report not found"})
    return JSONResponse(status_code=200, content=report)


# Inngest calls this path to discover and execute functions.
inngest.fast_api.serve(app, inngest_client, [say_hello, make_report])
