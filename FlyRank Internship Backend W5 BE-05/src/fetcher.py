"""Polite HTTP fetching with a local cache.

Every real request identifies the scraper, has a timeout, checks the status
code, and is spaced out from the previous real request. Cached pages never
leave the machine, so development reruns cost the site nothing.
"""

from __future__ import annotations

import hashlib
import re
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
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
RETRYABLE_STATUSES = {500, 502, 503, 504}
RETRY_WAIT_SECONDS = 1.0

_last_request_at: float | None = None


@dataclass
class FetchStats:
    fetches: int = 0
    cache_hits: int = 0
    retries: int = 0


_stats = FetchStats()


def reset_stats() -> None:
    """Start a new run with zeroed network counters."""
    global _stats
    _stats = FetchStats()


def stats_snapshot() -> dict[str, int]:
    return asdict(_stats)


class FetchError(RuntimeError):
    """Raised when a page cannot be fetched politely and successfully."""


@dataclass(frozen=True)
class FetchResult:
    """HTML plus the provenance needed for a trustworthy raw record."""

    html: str
    from_cache: bool
    fetched_at: str
    url: str
    byte_count: int


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def cache_name(url: str) -> str:
    """Map a URL to a deterministic cache filename."""
    path = urlparse(url).path
    match = re.search(r"/page-(\d+)\.html$", path)
    if match:
        return f"catalogue-page-{match.group(1)}.html"
    segments = [segment for segment in path.split("/") if segment]
    if len(segments) >= 2 and segments[-1] == "index.html":
        slug = segments[-2]
        if len(slug) > 80:
            digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:10]
            slug = f"{slug[:69]}-{digest}"
        return f"book-{slug}.html"
    raise FetchError(f"Cannot derive a cache name for {url}")


def _wait_turn() -> None:
    """Keep at least REQUEST_DELAY_SECONDS between real network requests."""
    global _last_request_at
    if _last_request_at is not None:
        elapsed = time.monotonic() - _last_request_at
        if elapsed < REQUEST_DELAY_SECONDS:
            time.sleep(REQUEST_DELAY_SECONDS - elapsed)
    _last_request_at = time.monotonic()


def fetch(url: str) -> FetchResult:
    """Return HTML plus provenance for a 200 response, using the cache first."""
    CACHE_DIR.mkdir(exist_ok=True)
    target = CACHE_DIR / cache_name(url)
    stamp = target.with_suffix(target.suffix + ".fetched_at")

    if target.exists():
        html = target.read_text(encoding="utf-8")
        if stamp.exists():
            fetched_at = stamp.read_text(encoding="utf-8").strip()
        else:
            # Pages cached in Stage 1 predate the sidecar; file mtime is honest.
            mtime = datetime.fromtimestamp(target.stat().st_mtime, timezone.utc)
            fetched_at = mtime.isoformat(timespec="seconds").replace("+00:00", "Z")
        byte_count = len(html.encode("utf-8"))
        _stats.cache_hits += 1
        print(f"CACHE HIT {target.name} bytes={byte_count}")
        return FetchResult(html, True, fetched_at, url, byte_count)

    attempt = 0
    while True:
        _wait_turn()
        try:
            response = requests.get(
                url,
                headers={"User-Agent": USER_AGENT},
                timeout=TIMEOUT_SECONDS,
            )
        except requests.Timeout as exc:
            if attempt == 0:
                attempt += 1
                _stats.retries += 1
                time.sleep(RETRY_WAIT_SECONDS)
                continue
            raise FetchError(f"timeout after retry for {url}: {exc}") from exc
        except requests.RequestException as exc:
            # Connection/DNS errors are not the timeout-or-5xx retry case.
            raise FetchError(f"request failed for {url}: {exc}") from exc

        if response.status_code in RETRYABLE_STATUSES and attempt == 0:
            attempt += 1
            _stats.retries += 1
            time.sleep(RETRY_WAIT_SECONDS)
            continue

        if response.status_code != 200:
            # Never retry 404/403: asking again will not create the page and
            # repeated denials make a polite robot a pest.
            raise FetchError(f"status {response.status_code} for {url}")

        # The sandbox declares UTF-8 in its HTML, but its HTTP header omits a
        # charset. Requests would otherwise guess ISO-8859-1 and turn "£"
        # into "Â£", so set the declared encoding explicitly.
        response.encoding = "utf-8"
        html = response.text
        fetched_at = _utc_now()
        target.write_text(html, encoding="utf-8")
        stamp.write_text(fetched_at, encoding="utf-8")
        _stats.fetches += 1
        print(f"FETCH {url} -> {target.name} bytes={len(response.content)}")
        return FetchResult(html, False, fetched_at, url, len(response.content))
