"""Polite HTTP fetching with a local cache.

Every real request identifies the scraper, has a timeout, checks the status
code, and is spaced out from the previous real request. Cached pages never
leave the machine, so development reruns cost the site nothing.
"""

from __future__ import annotations

import re
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "cache"

BASE_URL = "https://books.toscrape.com"
CATALOGUE_URL = f"{BASE_URL}/catalogue/page-{{page}}.html"

USER_AGENT = "FlyRankInternship-A9/1.0 (+https://github.com/RajinShahriar10/flyrank-seo-task-api)"
TIMEOUT_SECONDS = 5
REQUEST_DELAY_SECONDS = 0.6

_last_request_at: float | None = None


class FetchError(RuntimeError):
    """Raised when a page cannot be fetched politely and successfully."""


def cache_name(url: str) -> str:
    """Map a URL to a deterministic cache filename."""
    path = urlparse(url).path
    match = re.search(r"/page-(\d+)\.html$", path)
    if match:
        return f"catalogue-page-{match.group(1)}.html"
    segments = [segment for segment in path.split("/") if segment]
    if len(segments) >= 2 and segments[-1] == "index.html":
        return f"book-{segments[-2]}.html"
    raise FetchError(f"Cannot derive a cache name for {url}")


def _wait_turn() -> None:
    """Keep at least REQUEST_DELAY_SECONDS between real network requests."""
    global _last_request_at
    if _last_request_at is not None:
        elapsed = time.monotonic() - _last_request_at
        if elapsed < REQUEST_DELAY_SECONDS:
            time.sleep(REQUEST_DELAY_SECONDS - elapsed)
    _last_request_at = time.monotonic()


def fetch(url: str) -> tuple[str, bool]:
    """Return (html, from_cache) for a 200 response, using the cache first."""
    CACHE_DIR.mkdir(exist_ok=True)
    target = CACHE_DIR / cache_name(url)

    if target.exists():
        html = target.read_text(encoding="utf-8")
        print(f"CACHE HIT {target.name} bytes={len(html.encode('utf-8'))}")
        return html, True

    _wait_turn()
    try:
        response = requests.get(
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        raise FetchError(f"request failed for {url}: {exc}") from exc

    if response.status_code != 200:
        raise FetchError(f"status {response.status_code} for {url}")

    html = response.text
    target.write_text(html, encoding="utf-8")
    print(f"FETCH {url} -> {target.name} bytes={len(response.content)}")
    return html, False
