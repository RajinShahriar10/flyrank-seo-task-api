"""FastAPI app for BE-06."""

from fastapi import FastAPI
import inngest.fast_api

from src.functions import say_hello
from src.inngest_client import inngest_client

app = FastAPI(title="BE-06 background jobs", version="1.0.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# Inngest calls this path to discover and execute functions.
inngest.fast_api.serve(app, inngest_client, [say_hello])
