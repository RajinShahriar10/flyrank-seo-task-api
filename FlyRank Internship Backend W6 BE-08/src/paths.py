"""Filesystem locations, overridable so tests never touch the real database."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DB_PATH = Path(os.getenv("REPORT_DB", str(ROOT / "report.db")))
REPORTS_DIR = Path(os.getenv("REPORTS_DIR", str(ROOT / "reports")))

DEFAULT_DAYS = 7
