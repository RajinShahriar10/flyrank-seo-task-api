"""The API. Stage 0: a server with a health check."""

from __future__ import annotations

from fastapi import FastAPI

app = FastAPI(title="BE-08 PDF report generator", version="1.0.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
