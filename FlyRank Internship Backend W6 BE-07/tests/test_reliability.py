import json

import pytest
from fastapi.testclient import TestClient

import src.llm.service as service
from src.config import Settings
from src.llm.client import Completion, LLMClient, retry_after_seconds
from src.llm.errors import LLMBadRequestError, LLMRateLimitError, LLMServerError, LLMTimeoutError
from src.llm.prompt import PROMPT_VERSION
from src.main import app

PAYLOAD = {
    "title": "Sapiens: A Brief History of Humankind",
    "description": "A sweeping history of how Homo sapiens came to dominate the planet.",
    "price_gbp": 14.99,
    "rating_text": "Five",
}


def make_settings(**overrides) -> Settings:
    values = dict(
        base_url="http://localhost:11434/v1/",
        api_key="ollama",
        model="gemma3:1b",
        stub=False,
        enabled=True,
        timeout_seconds=30.0,
        max_retries=2,
    )
    values.update(overrides)
    return Settings(**values)


def fake_completion() -> Completion:
    return Completion(text="ok", prompt_tokens=12, completion_tokens=5, duration_ms=7)


def test_timeout_returns_504_not_a_crash(monkeypatch) -> None:
    monkeypatch.setenv("LLM_STUB", "0")
    monkeypatch.setenv("LLM_ENABLED", "true")

    class TimingOutClient:
        def complete(self, *args, **kwargs):
            raise LLMTimeoutError("model call timed out after 30s")

    monkeypatch.setattr(service, "make_client", lambda settings: TimingOutClient())
    response = TestClient(app).post("/enrich", json=PAYLOAD)
    assert response.status_code == 504
    assert "timed out" in response.json()["error"]


def test_kill_switch_skips_model_and_returns_deterministic_fallback(monkeypatch) -> None:
    monkeypatch.setenv("LLM_STUB", "0")
    monkeypatch.setenv("LLM_ENABLED", "false")

    def forbidden_client(settings):
        raise AssertionError("the kill switch must prevent client creation")

    monkeypatch.setattr(service, "make_client", forbidden_client)
    response = TestClient(app).post("/enrich", json=PAYLOAD)
    assert response.status_code == 200
    assert response.json()["one_line_summary"] == (
        "AI classification is disabled; nothing was sent to the model."
    )
    assert response.json()["confidence"] == 0.0


@pytest.mark.parametrize(
    "error",
    [
        LLMTimeoutError("timeout"),
        LLMRateLimitError("429"),
        LLMServerError("500"),
    ],
)
def test_retryable_failures_retry_then_succeed(monkeypatch, error) -> None:
    calls: list[int] = []
    sleeps: list[float] = []

    def raw(system: str, user: str) -> Completion:
        calls.append(1)
        if len(calls) == 1:
            raise error
        return fake_completion()

    client = LLMClient(
        make_settings(), sleep=sleeps.append, jitter=lambda low, high: 0.0
    )
    monkeypatch.setattr(client, "_raw_complete", raw)
    assert client.complete("system", "user").text == "ok"
    assert len(calls) == 2
    assert sleeps == [1.0]


def test_retry_after_header_is_obeyed(monkeypatch) -> None:
    calls: list[int] = []
    sleeps: list[float] = []

    def raw(system: str, user: str) -> Completion:
        calls.append(1)
        if len(calls) == 1:
            raise LLMRateLimitError("429", retry_after=0.01)
        return fake_completion()

    client = LLMClient(
        make_settings(), sleep=sleeps.append, jitter=lambda low, high: 0.0
    )
    monkeypatch.setattr(client, "_raw_complete", raw)
    client.complete("system", "user")
    assert sleeps == [0.01]


@pytest.mark.parametrize("status", [400, 401, 403])
def test_bad_request_errors_are_never_retried(monkeypatch, status) -> None:
    calls: list[int] = []
    sleeps: list[float] = []

    def raw(system: str, user: str) -> Completion:
        calls.append(1)
        raise LLMBadRequestError(f"provider rejected the request with {status}")

    client = LLMClient(
        make_settings(), sleep=sleeps.append, jitter=lambda low, high: 0.0
    )
    monkeypatch.setattr(client, "_raw_complete", raw)
    with pytest.raises(LLMBadRequestError):
        client.complete("system", "user")
    assert len(calls) == 1
    assert sleeps == []


def test_retries_stop_at_max(monkeypatch) -> None:
    calls: list[int] = []
    sleeps: list[float] = []

    def raw(system: str, user: str) -> Completion:
        calls.append(1)
        raise LLMServerError("provider returned 500")

    client = LLMClient(
        make_settings(max_retries=2), sleep=sleeps.append, jitter=lambda low, high: 0.0
    )
    monkeypatch.setattr(client, "_raw_complete", raw)
    with pytest.raises(LLMServerError):
        client.complete("system", "user")
    assert len(calls) == 3
    assert sleeps == [1.0, 2.0]


def test_cost_log_has_prompt_model_tokens_duration_and_repair_flag(monkeypatch, capsys) -> None:
    client = LLMClient(make_settings(), sleep=lambda seconds: None)
    monkeypatch.setattr(client, "_raw_complete", lambda system, user: fake_completion())
    client.complete("system", "user", prompt_version=PROMPT_VERSION, repair=True)
    line = capsys.readouterr().out.strip().splitlines()[-1]
    assert line.startswith("LLM_CALL ")
    record = json.loads(line.split(" ", 1)[1])
    assert record["prompt_version"] == PROMPT_VERSION
    assert record["model"] == "gemma3:1b"
    assert record["input_tokens"] == 12
    assert record["output_tokens"] == 5
    assert record["duration_ms"] == 7
    assert record["repair"] is True
    assert record["repair_count"] == 1
    assert record["outcome"] == "ok"


def test_sdk_401_is_mapped_to_no_retry_error(monkeypatch) -> None:
    from httpx import Request, Response
    from openai import APIStatusError

    calls: list[int] = []
    sleeps: list[float] = []
    request = Request("POST", "http://localhost:11434/v1/chat/completions")
    response = Response(401, request=request, json={"error": "bad key"})
    sdk_error = APIStatusError("bad key", response=response, body=None)

    def create(**kwargs):
        calls.append(1)
        raise sdk_error

    client = LLMClient(
        make_settings(), sleep=sleeps.append, jitter=lambda low, high: 0.0
    )
    monkeypatch.setattr(client._client.chat.completions, "create", create)
    with pytest.raises(LLMBadRequestError):
        client.complete("system", "user")
    assert len(calls) == 1
    assert sleeps == []


def test_retry_after_accepts_http_date() -> None:
    from datetime import datetime, timedelta, timezone

    future = (datetime.now(timezone.utc) + timedelta(seconds=3)).strftime(
        "%a, %d %b %Y %H:%M:%S GMT"
    )
    delay = retry_after_seconds(future)
    assert delay is not None
    assert 2.0 <= delay <= 3.5
