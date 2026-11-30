"""Stretch proof: EXPLAIN ANALYZE with and without idx_tasks_done.

Run against the live compose stack (the app container already has DATABASE_URL):
    Get-Content scripts/explain_index.py | docker compose exec -T app python -

It seeds 100,000 demo rows with only 1 in 1000 marked done, so the predicate
is selective enough for the planner to prefer an index. The index is restored
at the end.
"""

import os

import psycopg

URL = os.getenv("DATABASE_URL")
if not URL:
    raise SystemExit("Set DATABASE_URL from .env before running this script.")
QUERY = "SELECT id, title, done FROM tasks WHERE done = %s"


def explain(cursor, label):
    cursor.execute("EXPLAIN ANALYZE " + QUERY, (True,))
    print(f"\n--- {label} ---")
    for (line,) in cursor.fetchall():
        print(line)


with psycopg.connect(URL) as connection, connection.cursor() as cursor:
    # Replace any previous demo rows, then seed a selective distribution:
    # only 1 in 1000 rows is done, so the planner has a reason to use an index.
    cursor.execute("DELETE FROM tasks WHERE title LIKE 'Seeded row %'")
    cursor.execute(
        """INSERT INTO tasks (title, done)
           SELECT 'Seeded row ' || n, n % 1000 = 0
           FROM generate_series(1, 100000) AS n"""
    )
    connection.commit()

    cursor.execute("DROP INDEX IF EXISTS idx_tasks_done")
    explain(cursor, "BEFORE (no index on done)")

    cursor.execute("CREATE INDEX idx_tasks_done ON tasks(done)")
    cursor.execute("ANALYZE tasks")
    cursor.execute(QUERY, (True,))  # warm the index cache before measuring
    cursor.fetchall()
    explain(cursor, "AFTER (idx_tasks_done, warm)")
