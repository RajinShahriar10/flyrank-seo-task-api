"""Parse → validate → repair once → quarantine. The model is untrusted input."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from src.config import Settings, load_settings
from src.llm.client import Completion
from src.llm.prompt import PROMPT_VERSION, build_user_message, load_system_prompt, make_client
from src.llm.schema import BookInput, EnrichmentResult

ROOT = Path(__file__).resolve().parents[2]
QUARANTINE_PATH = ROOT / "logs" / "quarantine.jsonl"


class UntrustworthyOutputError(Exception):
    """Raised after one repair still fails; never exposed as raw model text."""


@dataclass(frozen=True)
class EnrichmentOutcome:
    result: EnrichmentResult
    repairs: int


def strip_fence(text: str) -> str:
    """Remove a markdown code fence if the model added one."""
    value = text.strip()
    value = re.sub(r"^```(?:json)?\s*", "", value, flags=re.IGNORECASE)
    value = re.sub(r"\s*```$", "", value)
    return value.strip()


def parse_and_validate(text: str) -> EnrichmentResult:
    cleaned = strip_fence(text)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object found in model output")
    return EnrichmentResult.model_validate_json(cleaned[start : end + 1])


def build_repair_message(payload: BookInput, broken: str, error: str) -> str:
    feedback = {
        "previous_invalid_output": broken,
        "validation_error": error,
        "instruction": (
            "Your previous answer was rejected for this reason. "
            "Return only corrected JSON matching the schema."
        ),
    }
    return build_user_message(payload) + "\n\n" + json.dumps(feedback, ensure_ascii=False)


def quarantine(payload: BookInput, raw_outputs: list[str], error: str, settings: Settings) -> None:
    QUARANTINE_PATH.parent.mkdir(parents=True, exist_ok=True)
    line = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "prompt_version": PROMPT_VERSION,
        "model": settings.model,
        "input": {"title": payload.title, "description": payload.description},
        "raw_outputs": raw_outputs,
        "error": error,
    }
    with QUARANTINE_PATH.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(line, ensure_ascii=False) + "\n")


def enrich(payload: BookInput, settings: Settings | None = None, client=None) -> EnrichmentOutcome:
    settings = settings or load_settings()
    client = client or make_client(settings)
    system = load_system_prompt()
    first: Completion = client.complete(
        system,
        build_user_message(payload),
        prompt_version=PROMPT_VERSION,
        repair=False,
    )

    try:
        return EnrichmentOutcome(parse_and_validate(first.text), repairs=0)
    except (ValueError, ValidationError) as exc:
        first_error = str(exc)

    second: Completion = client.complete(
        system,
        build_repair_message(payload, first.text, first_error),
        prompt_version=PROMPT_VERSION,
        repair=True,
    )
    try:
        return EnrichmentOutcome(parse_and_validate(second.text), repairs=1)
    except (ValueError, ValidationError) as exc:
        quarantine(payload, [first.text, second.text], str(exc), settings)
        raise UntrustworthyOutputError("model output failed validation after one repair") from exc
