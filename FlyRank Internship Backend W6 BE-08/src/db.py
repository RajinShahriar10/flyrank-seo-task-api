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


def connect() -> sqlite3.Connection:
    paths.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(paths.DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with connect() as connection:
        connection.executescript(ORDERS_SCHEMA)


def order_count() -> int:
    with connect() as connection:
        row = connection.execute("SELECT COUNT(*) AS count FROM orders").fetchone()
    return int(row["count"])
