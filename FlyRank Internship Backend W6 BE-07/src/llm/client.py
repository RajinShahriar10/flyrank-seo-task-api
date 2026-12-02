"""Provider-agnostic LLM client with explicit timeouts, retries and cost logs."""

from __future__ import annotations

import json
import random
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI

from src.config import Settings
from src.llm.errors import (
    LLMError,
    LLMBadRequestError,
    LLMRateLimitError,
    LLMServerError,
    LLMTimeoutError,
)
from src.llm.prompt import PROMPT_VERSION


@dataclass(frozen=True)
class Completion:
    text: str
    prompt_tokens: int
    completion_tokens: int
    duration_ms: int


def retry_after_seconds(value: str | None) -> float | None:
    """Accept both numeric seconds and an HTTP-date Retry-After header."""
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        try:
            when = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())


class LLMClient:
    """Speaks the OpenAI-compatible shape used by Ollama and most providers."""

    def __init__(
        self,
        settings: Settings,
        *,
        sleep=time.sleep,
        jitter=random.uniform,
    ) -> None:
        self.settings = settings
        self._sleep = sleep
        self._jitter = jitter
        self._client = OpenAI(
            base_url=settings.base_url,
            api_key=settings.api_key,
            timeout=settings.timeout_seconds,
            max_retries=0,  # our policy below; no silent SDK retries
        )

    def _raw_complete(self, system_prompt: str, user_message: str) -> Completion:
        """Exactly one provider call, with SDK errors mapped to typed errors."""
        started = time.perf_counter()
        try:
            response = self._client.chat.completions.create(
                model=self.settings.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                temperature=0,
                timeout=self.settings.timeout_seconds,
            )
        except APITimeoutError as exc:
            raise LLMTimeoutError(
                f"model call timed out after {self.settings.timeout_seconds:g}s"
            ) from exc
        except APIStatusError as exc:
            status = exc.status_code
            headers = getattr(exc.response, "headers", {}) or {}
            if status == 429:
                raise LLMRateLimitError(
                    "provider rate limit reached",
                    retry_after_seconds(headers.get("retry-after")),
                ) from exc
            if status in {400, 401, 403}:
                raise LLMBadRequestError(
                    f"provider rejected the request with {status}"
                ) from exc
            raise LLMServerError(f"provider returned {status}") from exc
        except APIConnectionError as exc:
            raise LLMServerError("could not reach the model provider") from exc

        usage = response.usage
        return Completion(
            text=response.choices[0].message.content or "",
            prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            completion_tokens=getattr(usage, "completion_tokens", 0) or 0,
            duration_ms=round((time.perf_counter() - started) * 1000),
        )

    def _log_call(
        self,
        *,
        prompt_version: str,
        repair: bool,
        attempt: int,
        outcome: str,
        duration_ms: int,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        error: str | None = None,
    ) -> None:
        """One structured line per provider call; stdout, not a secret file."""
        record = {
            "timestamp": datetime.now(timezone.utc)
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z"),
            "prompt_version": prompt_version,
            "model": self.settings.model,
            "input_tokens": prompt_tokens,
            "output_tokens": completion_tokens,
            "duration_ms": duration_ms,
            "repair": repair,
            "repair_count": 1 if repair else 0,
            "attempt": attempt + 1,
            "outcome": outcome,
        }
        if error:
            record["error"] = error
        print("LLM_CALL " + json.dumps(record, ensure_ascii=False, separators=(",", ":")), flush=True)

    def complete(
        self,
        system_prompt: str,
        user_message: str,
        *,
        prompt_version: str = PROMPT_VERSION,
        repair: bool = False,
    ) -> Completion:
        """Retry only timeouts, 429 and 5xx; stop hard on 400/401/403."""
        for attempt in range(self.settings.max_retries + 1):
            started = time.perf_counter()
            try:
                completion = self._raw_complete(system_prompt, user_message)
            except LLMError as exc:
                duration_ms = round((time.perf_counter() - started) * 1000)
                self._log_call(
                    prompt_version=prompt_version,
                    repair=repair,
                    attempt=attempt,
                    outcome="error",
                    duration_ms=duration_ms,
                    error=type(exc).__name__,
                )
                retryable = isinstance(
                    exc, (LLMTimeoutError, LLMRateLimitError, LLMServerError)
                )
                if not retryable or attempt >= self.settings.max_retries:
                    raise

                if isinstance(exc, LLMRateLimitError) and exc.retry_after is not None:
                    delay = exc.retry_after
                else:
                    delay = min(4.0, 2**attempt) + self._jitter(0.0, 0.25)
                self._sleep(delay)
                continue

            self._log_call(
                prompt_version=prompt_version,
                repair=repair,
                attempt=attempt,
                outcome="ok",
                duration_ms=completion.duration_ms,
                prompt_tokens=completion.prompt_tokens,
                completion_tokens=completion.completion_tokens,
            )
            return completion

        raise RuntimeError("retry loop exhausted without a result")
