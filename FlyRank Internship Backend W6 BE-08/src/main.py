"""The API: report generation, status lookup, and the file download link."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from src import db, paths
from src.pipeline import generate_sync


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
    report, created = await generate_sync(request.days, request.force)
    return JSONResponse(
        status_code=201 if created else 200,
        content=report_payload(report),
    )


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
