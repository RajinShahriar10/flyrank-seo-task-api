"""Environment-backed settings for the report worker."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    base_url: str
    api_key: str
    model: str
    timeout_seconds: float


def load_settings() -> Settings:
    return Settings(
        base_url=os.getenv("LLM_BASE_URL", "http://localhost:11434/v1/"),
        api_key=os.getenv("LLM_API_KEY", "ollama"),
        model=os.getenv("LLM_MODEL", "qwen2.5:3b"),
        timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "30")),
    )
