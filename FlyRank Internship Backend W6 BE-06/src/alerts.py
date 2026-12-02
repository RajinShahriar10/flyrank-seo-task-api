"""Failure alerts: a failed job must leave a trail someone can find."""

from __future__ import annotations

import json
import logging
import threading
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALERT_PATH = ROOT / "logs" / "alerts.jsonl"
logger = logging.getLogger("be06.alerts")
_lock = threading.Lock()


def send_alert(report_id: str, topic: str, message: str) -> dict:
    alert = {
        "timestamp": datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z"),
        "report_id": report_id,
        "topic": topic,
        "message": message,
    }
    ALERT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _lock, ALERT_PATH.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(alert, ensure_ascii=False) + "\n")
    logger.error("ALERT %s", message)
    return alert


def read_alerts(limit: int = 20) -> list[dict]:
    if not ALERT_PATH.exists():
        return []
    lines = ALERT_PATH.read_text(encoding="utf-8").splitlines()
    alerts = []
    for line in lines[-limit:]:
        try:
            alerts.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return alerts
