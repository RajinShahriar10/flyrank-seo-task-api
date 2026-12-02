"""In-memory report store. It forgets on restart, and that is not a bug here."""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any

_lock = threading.RLock()
_reports: dict[str, dict[str, Any]] = {}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def create_report(report_id: str, topic: str) -> dict[str, Any]:
    with _lock:
        report = {
            "id": report_id,
            "topic": topic,
            "status": "pending",
            "created_at": utc_now(),
            "updated_at": utc_now(),
        }
        _reports[report_id] = report
        return dict(report)


def get_report(report_id: str) -> dict[str, Any] | None:
    with _lock:
        report = _reports.get(report_id)
        return dict(report) if report else None


def mark_done(report_id: str, result: dict[str, Any]) -> dict[str, Any] | None:
    with _lock:
        report = _reports.get(report_id)
        if report is None:
            return None
        report["status"] = "done"
        report["result"] = result
        report.pop("error", None)
        report["updated_at"] = utc_now()
        return dict(report)


def mark_failed(report_id: str, error: str) -> dict[str, Any] | None:
    with _lock:
        report = _reports.get(report_id)
        if report is None:
            return None
        report["status"] = "failed"
        report["error"] = error
        report["updated_at"] = utc_now()
        return dict(report)


def list_reports() -> list[dict[str, Any]]:
    with _lock:
        return [dict(report) for report in _reports.values()]


def summary() -> dict[str, int]:
    with _lock:
        counts = {"pending": 0, "done": 0, "failed": 0}
        for report in _reports.values():
            status = str(report.get("status", "pending"))
            if status in counts:
                counts[status] += 1
        return counts


def reset() -> None:
    """Test helper: clear the in-memory map between cases."""
    with _lock:
        _reports.clear()
