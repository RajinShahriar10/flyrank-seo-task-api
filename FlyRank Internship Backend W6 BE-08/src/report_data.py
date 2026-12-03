"""Boring SQL: turn 200 rows into the five numbers a human will read."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone

from src import db, paths

TOTALS_SQL = """
SELECT
    COUNT(*) AS orders,
    COALESCE(SUM(amount), 0) AS revenue,
    COALESCE(AVG(amount), 0) AS average_order
FROM orders
"""

TOP_PRODUCTS_SQL = """
SELECT
    product,
    COUNT(*) AS orders,
    SUM(amount) AS revenue
FROM orders
GROUP BY product
ORDER BY revenue DESC, product ASC
LIMIT 5
"""

PER_DAY_SQL = """
SELECT
    date(created_at) AS day,
    COUNT(*) AS orders,
    SUM(amount) AS revenue
FROM orders
WHERE date(created_at) BETWEEN ? AND ?
GROUP BY day
ORDER BY day ASC
"""

ALL_ORDERS_SQL = """
SELECT id, customer, product, amount, created_at
FROM orders
ORDER BY created_at DESC, id DESC
"""


def get_report_data(days: int = paths.DEFAULT_DAYS) -> dict:
    """One function, four report sections, all from SQL aggregation.

    Totals and the top-five list cover every row; `days` tunes the daily trend
    window (and the report is labelled with it). Missing days are filled with
    zeroes so the trend table never skips a date.
    """
    if not 1 <= days <= 90:
        raise ValueError("days must be between 1 and 90")

    today = datetime.now(timezone.utc).date()
    start = today - timedelta(days=days - 1)
    with db.connect() as connection:
        totals = connection.execute(TOTALS_SQL).fetchone()
        top_products = connection.execute(TOP_PRODUCTS_SQL).fetchall()
        per_day_rows = connection.execute(
            PER_DAY_SQL, (start.isoformat(), today.isoformat())
        ).fetchall()
        orders = connection.execute(ALL_ORDERS_SQL).fetchall()

    by_day = {row["day"]: row for row in per_day_rows}
    per_day = []
    for offset in range(days):
        day = (start + timedelta(days=offset)).isoformat()
        row = by_day.get(day)
        per_day.append(
            {
                "day": day,
                "orders": int(row["orders"]) if row else 0,
                "revenue": round(float(row["revenue"]), 2) if row else 0.0,
            }
        )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "days": days,
        "range": {"start": start.isoformat(), "end": today.isoformat()},
        "totals": {
            "orders": int(totals["orders"]),
            "revenue": round(float(totals["revenue"]), 2),
            "average_order": round(float(totals["average_order"]), 2),
        },
        "top_products": [
            {
                "product": row["product"],
                "orders": int(row["orders"]),
                "revenue": round(float(row["revenue"]), 2),
            }
            for row in top_products
        ],
        "per_day": per_day,
        "orders": [
            {
                "id": int(row["id"]),
                "customer": row["customer"],
                "product": row["product"],
                "amount": round(float(row["amount"]), 2),
                "created_at": row["created_at"],
            }
            for row in orders
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Print the report data as JSON.")
    parser.add_argument("--days", type=int, default=paths.DEFAULT_DAYS)
    args = parser.parse_args()
    print(json.dumps(get_report_data(args.days), indent=2))


if __name__ == "__main__":
    main()
