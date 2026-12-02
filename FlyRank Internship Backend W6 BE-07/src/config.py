"""Environment configuration. Nothing about a provider is hard-coded in a route."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


def _flag(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    base_url: str
    api_key: str
    model: str
    stub: bool
    enabled: bool
    timeout_seconds: float
    max_retries: int


def load_settings() -> Settings:
    """Read settings fresh so tests and kill-switch changes take effect immediately."""
    load_dotenv()
    return Settings(
        base_url=os.getenv("LLM_BASE_URL", "http://localhost:11434/v1/"),
        api_key=os.getenv("LLM_API_KEY", "ollama"),
        model=os.getenv("LLM_MODEL", "qwen2.5:3b"),
        stub=_flag("LLM_STUB", False),
        enabled=_flag("LLM_ENABLED", True),
        timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "30")),
        max_retries=int(os.getenv("LLM_MAX_RETRIES", "2")),
    )
