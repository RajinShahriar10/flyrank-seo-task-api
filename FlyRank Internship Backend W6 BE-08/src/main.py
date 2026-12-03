"""The API: report generation, status lookup, and the file download link."""

from __future__ import annotations

import sqlite3
import uuid
from contextlib import asynccontextmanager
from typing import AsyncIterator

import inngest
import inngest.fast_api
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from src import db, paths
from src.functions import generate_report, weekly_report
from src.inngest_client import inngest_client
from src.pipeline import daily_slot, generate_sync, utc_now


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    db.init_db()
    paths.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title="BE-08 PDF report generator",
    version="1.0.0",
    lifespan=lifespan,
)


class ReportRequest(BaseModel):
    days: int = Field(default=paths.DEFAULT_DAYS, ge=1, le=90)
    force: bool = False
    async_: bool = Field(default=False, alias="async")

    model_config = ConfigDict(populate_by_name=True)


def report_payload(report: dict, *, include_path: bool = False) -> dict:
    payload = {
        "id": report["id"],
        "status": report["status"],
        "file": f"/reports/{report['id']}/file",
        "days": report["days"],
        "created_at": report["created_at"],
        "finished_at": report["finished_at"],
    }
    if include_path:
        payload["path"] = report["path"]
    return payload


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/reports", status_code=201)
async def create_report(payload: ReportRequest | None = None) -> JSONResponse:
    request = payload or ReportRequest()
    if request.async_:
        return await queue_report(request)

    report, created = await generate_sync(request.days, request.force)
    return JSONResponse(
        status_code=201 if created else 200,
        content=report_payload(report),
    )


async def queue_report(request: ReportRequest) -> JSONResponse:
    """The A7 stretch: answer 202 now, let Inngest do query -> render -> save."""
    now = utc_now()
    report_date = now.date().isoformat()
    slot = (
        f"force:{uuid.uuid4().hex}"
        if request.force
        else daily_slot(report_date, request.days)
    )

    if not request.force:
        existing = db.get_report_by_slot(slot)
        if existing is not None:
            return JSONResponse(status_code=200, content=report_payload(existing))

    report_id = uuid.uuid4().hex
    created_at = now.isoformat(timespec="seconds")
    try:
        db.insert_report(
            report_id,
            status="pending",
            days=request.days,
            report_date=report_date,
            slot=slot,
            created_at=created_at,
        )
    except sqlite3.IntegrityError:
        existing = db.get_report_by_slot(slot)
        if existing is None:
            raise HTTPException(status_code=500, detail="could not create report")
        return JSONResponse(status_code=200, content=report_payload(existing))

    try:
        await inngest_client.send(
            inngest.Event(
                name="report/generate",
                data={
                    "id": report_id,
                    "days": request.days,
                    "report_date": report_date,
                },
            )
        )
    except Exception:
        db.fail_report(report_id, utc_now().isoformat(timespec="seconds"))
        raise HTTPException(status_code=503, detail="could not enqueue report job")

    report = db.get_report(report_id) or {}
    return JSONResponse(status_code=202, content=report_payload(report))


@app.get("/reports")
def list_all_reports() -> dict[str, list[dict]]:
    return {"reports": [report_payload(row) for row in db.list_reports()]}


@app.get("/reports/{report_id}")
def get_report(report_id: str) -> dict:
    report = db.get_report(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="report not found")
    return report_payload(report, include_path=True)


@app.get("/reports/{report_id}/file")
def download_report(report_id: str) -> FileResponse:
    report = db.get_report(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="report not found")
    if report["status"] != "done" or not report["path"]:
        raise HTTPException(status_code=409, detail="report is still generating")

    file_path = paths.REPORTS_DIR / report["path"]
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="report file not found")
    return FileResponse(
        file_path,
        media_type="application/pdf",
        filename=file_path.name,
    )


# Inngest calls this path to discover and execute the optional background job.
inngest.fast_api.serve(app, inngest_client, [generate_report, weekly_report])
