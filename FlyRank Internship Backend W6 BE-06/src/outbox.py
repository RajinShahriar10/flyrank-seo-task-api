"""The job's 'email': write the finished report to outbox/<id>.txt."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTBOX_DIR = ROOT / "outbox"


def write_outbox(report_id: str, topic: str, result: dict) -> str:
    """Idempotent: the same report overwrites the same file, never duplicates it."""
    OUTBOX_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTBOX_DIR / f"{report_id}.txt"
    lines = [
        f"report_id: {report_id}",
        f"topic: {topic}",
        f"title: {result.get('title', '')}",
        f"summary: {result.get('summary', '')}",
        "key_points:",
        *[f"- {point}" for point in result.get("key_points", [])],
        f"model: {result.get('model', '')}",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def read_outbox(report_id: str) -> str | None:
    path = OUTBOX_DIR / f"{report_id}.txt"
    return path.read_text(encoding="utf-8") if path.exists() else None
