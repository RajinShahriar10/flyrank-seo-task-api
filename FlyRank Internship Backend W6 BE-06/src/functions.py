"""Inngest functions: a warm-up function and the real report worker."""

from __future__ import annotations

import asyncio
from datetime import timedelta

import inngest

from src.ai import generate_report
from src.alerts import send_alert
from src.inngest_client import inngest_client
from src.outbox import write_outbox
from src.store import get_report, mark_done, mark_failed, summary


@inngest_client.create_function(
    fn_id="say-hello",
    trigger=inngest.TriggerEvent(event="test/hello"),
)
async def say_hello(ctx: inngest.Context) -> str:
    await ctx.step.sleep("five-second-pause", timedelta(seconds=5))
    message = "Hello from the background!"
    ctx.logger.info(message)
    return message


async def build_report(report_id: str, topic: str) -> dict:
    """Build once, even if Inngest delivers the same event again.

    The model call is synchronous, so it runs in a worker thread and never
    blocks the FastAPI event loop that serves the status endpoint.
    """
    report = get_report(report_id)
    if report is not None and report["status"] == "done":
        return report

    if topic == "fail":
        raise RuntimeError("The report oven is broken!")

    result = await asyncio.to_thread(generate_report, topic)
    updated = mark_done(report_id, result)
    if updated is not None:
        return updated

    # The in-memory store can disappear during the restart experiment. The job
    # still finishes and can write its outbox; only the status lookup is gone.
    return {"id": report_id, "topic": topic, "status": "done", "result": result}


async def alert_on_failure(ctx: inngest.Context) -> None:
    """on_failure runs after the final retry; write one durable alert line.

    The system failure event wraps the original event, so read through
    data["event"]["data"] first and fall back to a flat event for tests.
    """
    data = dict(ctx.event.data)
    original = data.get("event")
    original_data = original.get("data", {}) if isinstance(original, dict) else {}
    if not isinstance(original_data, dict):
        original_data = {}

    report_id = str(original_data.get("id") or data.get("id") or "unknown")
    topic = str(original_data.get("topic") or data.get("topic") or "unknown")
    error = data.get("error")
    reason = error.get("message") if isinstance(error, dict) else None
    reason = reason or "report job failed after 3 attempts"

    mark_failed(report_id, reason)
    send_alert(
        report_id,
        topic,
        f"make-report failed for report {report_id} (topic={topic}): {reason}",
    )


@inngest_client.create_function(
    fn_id="make-report",
    trigger=inngest.TriggerEvent(event="report/requested"),
    retries=2,
    idempotency="event.data.id",
    concurrency=[inngest.Concurrency(limit=2)],
    on_failure=alert_on_failure,
)
async def make_report(ctx: inngest.Context) -> dict:
    data = ctx.event.data
    report_id = str(data["id"])
    topic = str(data["topic"])

    await ctx.step.sleep("do-the-slow-work", timedelta(seconds=8))
    report = await ctx.step.run("build-report", build_report, report_id, topic)
    outbox = await ctx.step.run(
        "write-outbox",
        write_outbox,
        report_id,
        topic,
        report.get("result", {}),
    )
    return {"report_id": report_id, "outbox": outbox}


@inngest_client.create_function(
    fn_id="heartbeat",
    trigger=inngest.TriggerCron(cron="* * * * *"),
)
async def heartbeat(ctx: inngest.Context) -> dict[str, int]:
    """No endpoint, no event: the clock is the only trigger."""
    counts = summary()
    ctx.logger.info(
        "heartbeat pending=%d done=%d failed=%d",
        counts["pending"],
        counts["done"],
        counts["failed"],
    )
    return counts
