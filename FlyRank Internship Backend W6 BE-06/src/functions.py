"""Inngest functions. Stage 1: the first background worker."""

from __future__ import annotations

from datetime import timedelta

import inngest

from src.inngest_client import inngest_client


@inngest_client.create_function(
    fn_id="say-hello",
    trigger=inngest.TriggerEvent(event="test/hello"),
)
async def say_hello(ctx: inngest.Context) -> str:
    await ctx.step.sleep("five-second-pause", timedelta(seconds=5))
    ctx.logger.info("Hello from the background!")
    return "Hello from the background!"
