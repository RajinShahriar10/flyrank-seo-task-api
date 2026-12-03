"""Optional A7 stretch: the same pipeline as durable Inngest steps.

`POST /reports` with `"async": true` returns 202 immediately; this worker
queries, renders and saves. A Monday 08:00 cron generates a weekly report with
no request at all.
"""

from __future__ import annotations

from datetime import timedelta

import inngest

from src import db, paths
from src.inngest_client import inngest_client
from src.pipeline import report_filename, utc_now
from src.render import render_pdf
from src.report_data import get_report_data
from src.template import render_html


async def query_step(days: int) -> dict:
    return get_report_data(days)


async def render_step(data: dict, report_id: str, report_date: str) -> str:
    filename = report_filename(report_date, report_id)
    await render_pdf(render_html(data), paths.REPORTS_DIR / filename)
    return filename


def save_step(
    report_id: str, filename: str, days: int, report_date: str
) -> dict:
    finished_at = utc_now().isoformat(timespec="seconds")
    report = db.complete_report(report_id, filename, finished_at)
    if report is None:
        # The pending row can disappear if the database was reset mid-run.
        report = db.upsert_report(
            report_id,
            status="done",
            days=days,
            report_date=report_date,
            slot=f"async:{report_id}",
            created_at=finished_at,
            path=filename,
            finished_at=finished_at,
        )
    return report


def save_weekly_step(
    report_id: str,
    filename: str,
    report_date: str,
    slot: str,
    created_at: str,
) -> dict:
    finished_at = utc_now().isoformat(timespec="seconds")
    return db.upsert_report(
        report_id,
        status="done",
        days=7,
        report_date=report_date,
        slot=slot,
        created_at=created_at,
        path=filename,
        finished_at=finished_at,
    )


@inngest_client.create_function(
    fn_id="generate-report",
    trigger=inngest.TriggerEvent(event="report/generate"),
    retries=1,
    idempotency="event.data.id",
    concurrency=[inngest.Concurrency(limit=1)],
)
async def generate_report(ctx: inngest.Context) -> dict:
    data = ctx.event.data
    report_id = str(data["id"])
    days = int(data["days"])
    report_date = str(data.get("report_date") or utc_now().date().isoformat())

    report_data = await ctx.step.run("query-report-data", query_step, days)
    filename = await ctx.step.run(
        "render-report-pdf", render_step, report_data, report_id, report_date
    )
    report = await ctx.step.run(
        "save-report", save_step, report_id, filename, days, report_date
    )
    return {"report_id": report_id, "path": filename, "status": report["status"]}


@inngest_client.create_function(
    fn_id="weekly-report",
    trigger=inngest.TriggerCron(cron="0 8 * * 1"),
)
async def weekly_report(ctx: inngest.Context) -> dict:
    """Every Monday at 08:00 UTC, no endpoint and no user involved."""
    today = utc_now().date()
    monday = (today - timedelta(days=today.weekday())).isoformat()
    report_id = f"weekly-{monday}"
    slot = f"weekly:{monday}"

    existing = db.get_report_by_slot(slot)
    if existing is not None and existing["status"] == "done":
        ctx.logger.info("weekly report already exists: %s", existing["id"])
        return {"report_id": existing["id"], "skipped": True}

    report_data = await ctx.step.run("weekly-query", query_step, 7)
    filename = await ctx.step.run(
        "weekly-render", render_step, report_data, report_id, today.isoformat()
    )
    created_at = utc_now().isoformat(timespec="seconds")
    report = await ctx.step.run(
        "weekly-save",
        save_weekly_step,
        report_id,
        filename,
        today.isoformat(),
        slot,
        created_at,
    )
    ctx.logger.info("weekly report generated: %s", filename)
    return {"report_id": report["id"], "path": filename, "skipped": False}
