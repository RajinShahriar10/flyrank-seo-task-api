"""Inngest functions: a warm-up function and the real report worker."""

from __future__ import annotations

import asyncio
from datetime import timedelta

import inngest

from src.ai import generate_report
from src.inngest_client import inngest_client
from src.store import get_report, mark_done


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

    result = await asyncio.to_thread(generate_report, topic)
    updated = mark_done(report_id, result)
    return updated or {}


@inngest_client.create_function(
    fn_id="make-report",
    trigger=inngest.TriggerEvent(event="report/requested"),
)
async def make_report(ctx: inngest.Context) -> dict:
    data = ctx.event.data
    report_id = str(data["id"])
    topic = str(data["topic"])

    await ctx.step.sleep("do-the-slow-work", timedelta(seconds=8))
    return await ctx.step.run("build-report", build_report, report_id, topic)
