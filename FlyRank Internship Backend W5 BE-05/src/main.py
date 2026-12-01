"""Entry point for the polite Books to Scrape pipeline."""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from discovery import discover, inject_demo_broken_url, unique_book_urls
from extract import extract_all
from fetcher import FetchError, reset_stats, stats_snapshot
from normalize import NormalizationError, normalize

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT / "output"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def write_json(name: str, value: object) -> Path:
    """Write deterministic UTF-8 JSON so reruns are byte-for-byte stable."""
    OUTPUT_DIR.mkdir(exist_ok=True)
    target = OUTPUT_DIR / name
    target.write_text(
        json.dumps(value, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return target


def main() -> None:
    """Stage 5: survive a broken page and report what actually happened."""
    started_at = utc_now()
    started_clock = time.perf_counter()
    reset_stats()
    demo_broken = os.getenv("BE05_DEMO_BROKEN_URL") == "1"

    try:
        pages = discover(max_pages=3)
    except FetchError as exc:
        print(f"CATALOGUE FETCH ERROR: {exc}")
        raise SystemExit(1) from exc

    if demo_broken:
        pages = inject_demo_broken_url(pages)

    outcome = extract_all(pages)

    valid: list[dict] = []
    errors: list[dict] = list(outcome.failures)
    seen: set[str] = set()
    for raw in outcome.records:
        if raw.product_url in seen:
            continue
        seen.add(raw.product_url)
        try:
            valid.append(normalize(raw))
        except NormalizationError as exc:
            errors.append({"product_url": raw.product_url, "reason": str(exc)})

    books_path = write_json("books.json", valid)
    errors_path = write_json("errors.json", errors)
    duration = round(time.perf_counter() - started_clock, 3)
    network = stats_snapshot()
    report = {
        "started_at": started_at,
        "finished_at": utc_now(),
        "duration_seconds": duration,
        "catalogue_pages": len(pages),
        "book_urls": len(unique_book_urls(pages)),
        "pages_fetched": network["fetches"],
        "cache_hits": network["cache_hits"],
        "retries": network["retries"],
        "valid_records": len(valid),
        "invalid_records": len(errors) - len(outcome.failures),
        "failed_pages": len(outcome.failures),
        "demo_broken_url_injected": demo_broken,
        "outputs": [books_path.name, errors_path.name, "run-report.json"],
    }
    report_path = write_json("run-report.json", report)

    print(f"books.json={len(valid)} records")
    print(f"errors.json={len(errors)} records")
    print(f"run-report.json={report_path.name} failed_pages={report['failed_pages']}")


if __name__ == "__main__":
    main()
