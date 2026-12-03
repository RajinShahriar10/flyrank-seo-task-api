"""The Inngest client used by the optional background job and Monday cron."""

from __future__ import annotations

import logging

import inngest
from dotenv import load_dotenv

load_dotenv()

# INNGEST_DEV=1 in the run command points this at the local Dev Server.
inngest_client = inngest.Inngest(
    app_id="pdf-report-api",
    logger=logging.getLogger("uvicorn"),
)
