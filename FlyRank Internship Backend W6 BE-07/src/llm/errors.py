"""Typed failures so routes never leak raw provider exceptions."""


class LLMError(Exception):
    """Base class for every provider-side failure."""


class LLMTimeoutError(LLMError):
    """The model did not answer inside the configured timeout."""


class LLMRateLimitError(LLMError):
    """HTTP 429; may carry Retry-After."""

    def __init__(self, message: str, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class LLMBadRequestError(LLMError):
    """HTTP 400/401/403: retrying will not help."""


class LLMServerError(LLMError):
    """HTTP 5xx or a connection failure; retryable."""
