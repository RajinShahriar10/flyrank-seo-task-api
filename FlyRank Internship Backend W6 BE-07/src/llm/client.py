"""Provider-agnostic LLM client. Stage 4 adds retries and cost logging here."""

from __future__ import annotations

import time
from dataclasses import dataclass

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI

from src.config import Settings
from src.llm.errors import (
    LLMBadRequestError,
    LLMRateLimitError,
    LLMServerError,
    LLMTimeoutError,
)


@dataclass(frozen=True)
class Completion:
    text: str
    prompt_tokens: int
    completion_tokens: int
    duration_ms: int


class LLMClient:
    """Speaks the OpenAI-compatible shape used by Ollama and most providers."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = OpenAI(
            base_url=settings.base_url,
            api_key=settings.api_key,
            timeout=settings.timeout_seconds,
            max_retries=0,  # own retry policy in Stage 4; no silent SDK retries
        )

    def complete(self, system_prompt: str, user_message: str) -> Completion:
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
            raise LLMTimeoutError("model call timed out") from exc
        except APIStatusError as exc:
            status = exc.status_code
            if status == 429:
                raise LLMRateLimitError("provider rate limit reached") from exc
            if status in {400, 401, 403}:
                raise LLMBadRequestError(f"provider rejected the request with {status}") from exc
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
