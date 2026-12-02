"""FastAPI application for BE-07."""

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from src.api.routes import router
from src.llm.errors import (
    LLMBadRequestError,
    LLMRateLimitError,
    LLMServerError,
    LLMTimeoutError,
)
from src.llm.service import UntrustworthyOutputError

app = FastAPI(title="BE-07 LLM enrichment", version="1.0.0")
app.include_router(router)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request, exc: RequestValidationError) -> JSONResponse:
    """Turn FastAPI's default 422 into the promised 400 naming the field."""
    errors = exc.errors()
    if not errors:
        return JSONResponse(status_code=400, content={"error": "invalid request"})
    first = errors[0]
    parts = [str(part) for part in first["loc"] if part not in {"body", "query", "path"}]
    field = parts[-1] if parts else "request"
    return JSONResponse(
        status_code=400,
        content={"error": f"invalid {field}: {first['msg']}"},
    )


@app.exception_handler(UntrustworthyOutputError)
async def untrustworthy_output_handler(request, exc: UntrustworthyOutputError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"error": "model output failed validation after one repair"},
    )


@app.exception_handler(LLMTimeoutError)
async def timeout_handler(request, exc: LLMTimeoutError) -> JSONResponse:
    return JSONResponse(status_code=504, content={"error": str(exc)})


@app.exception_handler(LLMRateLimitError)
async def rate_limit_handler(request, exc: LLMRateLimitError) -> JSONResponse:
    return JSONResponse(status_code=429, content={"error": str(exc)})


@app.exception_handler(LLMServerError)
async def server_error_handler(request, exc: LLMServerError) -> JSONResponse:
    return JSONResponse(status_code=502, content={"error": str(exc)})


@app.exception_handler(LLMBadRequestError)
async def bad_request_handler(request, exc: LLMBadRequestError) -> JSONResponse:
    # Provider configuration is our bug, not the caller's; never retried by the client.
    return JSONResponse(status_code=502, content={"error": str(exc)})


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
