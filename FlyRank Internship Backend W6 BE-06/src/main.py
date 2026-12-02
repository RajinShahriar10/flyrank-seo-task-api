"""FastAPI app for BE-06. Stage 0: a normal request/response endpoint."""

from fastapi import FastAPI

app = FastAPI(title="BE-06 background jobs", version="1.0.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
