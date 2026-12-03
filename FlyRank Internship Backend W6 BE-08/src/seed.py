"""Seed `report.db` with invented shop orders.

Run it twice: the first statement deletes the old rows, so the second run
leaves exactly one clean copy. The script is the recipe; the data is disposable.
"""

from __future__ import annotations

import argparse
import random
from datetime import datetime, timedelta, timezone

from src import db

PRODUCTS = [
    "Notebook",
    "Desk lamp",
    "Mechanical keyboard",
    "Coffee mug",
    "Backpack",
    "Wireless mouse",
]

CUSTOMERS = [
    "Ada Lovelace",
    "Grace Hopper",
    "Alan Turing",
    "Katherine Johnson",
    "Linus Torvalds",
    "Margaret Hamilton",
    "Dennis Ritchie",
    "Barbara Liskov",
    "Guido van Rossum",
    "Radia Perlman",
    "Tim Berners-Lee",
    "Anita Borg",
]


def make_orders(count: int, seed: int = 42) -> list[tuple[str, str, float, str]]:
    """Return deterministic invented rows from the last 30 days."""
    rng = random.Random(seed)
    now = datetime.now(timezone.utc)
    rows: list[tuple[str, str, float, str]] = []
    for _ in range(count):
        created = now - timedelta(
            days=rng.randint(0, 29),
            hours=rng.randint(0, 23),
            minutes=rng.randint(0, 59),
        )
        rows.append(
            (
                rng.choice(CUSTOMERS),
                rng.choice(PRODUCTS),
                round(rng.uniform(5, 200), 2),
                created.strftime("%Y-%m-%d %H:%M:%S"),
            )
        )
    return rows


def seed(count: int = 200, seed_value: int = 42) -> int:
    """Delete every order, insert `count` fresh ones, return the final count."""
    db.init_db()
    rows = make_orders(count, seed_value)
    with db.connect() as connection:
        connection.execute("DELETE FROM orders")
        connection.execute("DELETE FROM sqlite_sequence WHERE name = 'orders'")
        connection.executemany(
            "INSERT INTO orders (customer, product, amount, created_at) "
            "VALUES (?, ?, ?, ?)",
            rows,
        )
    return db.order_count()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the shop orders table.")
    parser.add_argument("--count", type=int, default=200)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    count = seed(args.count, args.seed)
    print(f"seeded {count} orders into {db.paths.DB_PATH}")


if __name__ == "__main__":
    main()
