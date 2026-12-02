"""The slow AI call that runs inside the background job, never in the request."""

from __future__ import annotations

import json
import re

from openai import OpenAI

from src.config import load_settings

SYSTEM_PROMPT = """You write short, useful topic reports for a web API.
Return ONLY a JSON object with exactly these keys:
- "title": a short title
- "summary": two or three sentences
- "key_points": an array of exactly 3 short strings
Do not wrap the JSON in markdown fences. Do not add commentary."""


def extract_json_object(text: str) -> dict:
    """Models sometimes add a fence or a sentence; take the JSON object."""
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("model output did not contain a JSON object")
    value = json.loads(cleaned[start : end + 1])
    if not isinstance(value, dict):
        raise ValueError("model output was not a JSON object")
    return value


def generate_report(topic: str) -> dict:
    """One model call. Inngest owns retries, so this function does not retry."""
    settings = load_settings()
    client = OpenAI(
        base_url=settings.base_url,
        api_key=settings.api_key,
        timeout=settings.timeout_seconds,
        max_retries=0,
    )
    response = client.chat.completions.create(
        model=settings.model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Topic: {topic}"},
        ],
        temperature=0,
        timeout=settings.timeout_seconds,
    )
    raw = response.choices[0].message.content or ""
    data = extract_json_object(raw)

    title = str(data.get("title") or topic.title()).strip()
    summary = str(data.get("summary") or "").strip()
    key_points = data.get("key_points")
    if not summary:
        raise ValueError("model output was missing a summary")
    if not isinstance(key_points, list) or not key_points:
        raise ValueError("model output was missing key_points")

    return {
        "title": title,
        "summary": summary,
        "key_points": [str(point).strip() for point in key_points][:5],
        "model": settings.model,
    }
