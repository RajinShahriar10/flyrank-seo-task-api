"""SQLite access: the orders table now, report bookkeeping from Stage 4."""

from __future__ import annotations

import sqlite3

from src import paths

ORDERS_SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer TEXT NOT NULL,
    product TEXT NOT NULL,
    amount REAL NOT NULL,
    created_at TEXT NOT NULL
);
"""

REPORTS_SCHEMA = """
CREATE TABLE IF NOT EXISTS reports (
    id TEXT PRIMARY KEY,
    path TEXT,
    status TEXT NOT NULL DEFAULT 'done',
    days INTEGER NOT NULL DEFAULT 7,
    report_date TEXT NOT NULL,
    slot TEXT UNIQUE,
    created_at TEXT NOT NULL,
    finished_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_reports_created ON reports(created_at DESC);
"""


def connect() -> sqlite3.Connection:
    paths.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(paths.DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with connect() as connection:
        connection.executescript(ORDERS_SCHEMA)
        connection.executescript(REPORTS_SCHEMA)


def order_count() -> int:
    with connect() as connection:
        row = connection.execute("SELECT COUNT(*) AS count FROM orders").fetchone()
    return int(row["count"])


def _report_dict(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row is not None else None


def insert_report(
    report_id: str,
    *,
    status: str,
    days: int,
    report_date: str,
    slot: str | None,
    created_at: str,
    path: str | None = None,
    finished_at: str | None = None,
) -> dict:
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO reports
                (id, path, status, days, report_date, slot, created_at, finished_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                report_id,
                path,
                status,
                days,
                report_date,
                slot,
                created_at,
                finished_at,
            ),
        )
    return get_report(report_id) or {}


def get_report(report_id: str) -> dict | None:
    with connect() as connection:
        row = connection.execute(
            "SELECT * FROM reports WHERE id = ?", (report_id,)
        ).fetchone()
    return _report_dict(row)


def get_report_by_slot(slot: str) -> dict | None:
    with connect() as connection:
        row = connection.execute(
            "SELECT * FROM reports WHERE slot = ?", (slot,)
        ).fetchone()
    return _report_dict(row)


def list_reports(limit: int = 50) -> list[dict]:
    with connect() as connection:
        rows = connection.execute(
            "SELECT * FROM reports ORDER BY created_at DESC, id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def complete_report(report_id: str, path: str, finished_at: str) -> dict | None:
    with connect() as connection:
        connection.execute(
            "UPDATE reports SET status = 'done', path = ?, finished_at = ? WHERE id = ?",
            (path, finished_at, report_id),
        )
    return get_report(report_id)


def fail_report(report_id: str, finished_at: str) -> dict | None:
    with connect() as connection:
        connection.execute(
            "UPDATE reports SET status = 'failed', finished_at = ? WHERE id = ?",
            (finished_at, report_id),
        )
    return get_report(report_id)


def upsert_report(
    report_id: str,
    *,
    status: str,
    days: int,
    report_date: str,
    slot: str,
    created_at: str,
    path: str | None = None,
    finished_at: str | None = None,
) -> dict:
    """Cron reports may arrive without a pre-created pending row."""
    with connect() as connection:
        connection.execute(
            """
            INSERT INTO reports
                (id, path, status, days, report_date, slot, created_at, finished_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                path = excluded.path,
                status = excluded.status,
                finished_at = excluded.finished_at
            """,
            (
                report_id,
                path,
                status,
                days,
                report_date,
                slot,
                created_at,
                finished_at,
            ),
        )
    return get_report(report_id) or {}
