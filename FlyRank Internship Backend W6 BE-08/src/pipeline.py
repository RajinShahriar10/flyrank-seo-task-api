"""The pipeline: query -> render -> store the file -> record its address."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone

from src import db, paths
from src.render import render_pdf
from src.report_data import get_report_data
from src.template import render_html


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def daily_slot(report_date: str, days: int) -> str:
    """The business idempotency key: one report per day per trend window."""
    return f"daily:{report_date}:{days}"


def report_filename(report_date: str, report_id: str) -> str:
    """A nice, collision-free filename; the database stores this address."""
    return f"sales-report-{report_date}-{report_id[:8]}.pdf"


async def generate_sync(days: int, force: bool = False) -> tuple[dict, bool]:
    """Run the whole pipeline inside the request; return (report, created).

    `force` deliberately gets a unique slot, so it bypasses the once-a-day
    check. Two normal requests share a slot and the database's UNIQUE
    constraint makes the second one reuse the first report.
    """
    now = utc_now()
    report_date = now.date().isoformat()
    slot = daily_slot(report_date, days)

    if not force:
        existing = db.get_report_by_slot(slot)
        if existing is not None:
            return existing, False

    data = get_report_data(days)
    report_id = uuid.uuid4().hex
    filename = report_filename(report_date, report_id)
    output = paths.REPORTS_DIR / filename
    await render_pdf(render_html(data), output)

    insert_slot = f"force:{uuid.uuid4().hex}" if force else slot
    created_at = now.isoformat(timespec="seconds")
    try:
        report = db.insert_report(
            report_id,
            status="done",
            days=days,
            report_date=report_date,
            slot=insert_slot,
            created_at=created_at,
            path=filename,
            finished_at=created_at,
        )
        return report, True
    except sqlite3.IntegrityError:
        # Another request won the same slot while we were rendering. Remove
        # our extra file; the caller gets the winner's link and id.
        output.unlink(missing_ok=True)
        existing = db.get_report_by_slot(insert_slot)
        if existing is None:
            raise
        return existing, False
