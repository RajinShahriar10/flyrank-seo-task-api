"""Prompt-as-spec loading and untrusted-input packaging."""

from __future__ import annotations

import json
from pathlib import Path

from src.config import Settings
from src.llm.schema import BookInput

PROMPT_VERSION = "book-enrich-v2"
PROMPT_PATH = Path(__file__).resolve().parents[2] / "prompts" / f"{PROMPT_VERSION}.md"


def load_system_prompt() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def build_user_message(payload: BookInput) -> str:
    """JSON-encode untrusted content and keep it out of the system prompt."""
    data = {"title": payload.title, "description": payload.description}
    return json.dumps(data, ensure_ascii=False)


def make_client(settings: Settings):
    """Late import keeps Stage 1 tests offline-friendly."""
    from src.llm.client import LLMClient

    return LLMClient(settings)
