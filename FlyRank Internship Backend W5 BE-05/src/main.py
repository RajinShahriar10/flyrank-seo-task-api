"""Entry point for the polite Books to Scrape pipeline."""

from __future__ import annotations

import json
from pathlib import Path

from discovery import discover
from extract import extract_all
from fetcher import FetchError
from normalize import NormalizationError, normalize

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT / "output"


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
    """Stage 4: normalize, validate, deduplicate and store the records."""
    try:
        pages = discover(max_pages=3)
        raw_records = extract_all(pages)
    except FetchError as exc:
        print(f"FETCH ERROR: {exc}")
        raise SystemExit(1) from exc

    valid: list[dict] = []
    errors: list[dict] = []
    seen: set[str] = set()

    for raw in raw_records:
        if raw.product_url in seen:
            continue
        seen.add(raw.product_url)
        try:
            valid.append(normalize(raw))
        except NormalizationError as exc:
            errors.append({"product_url": raw.product_url, "reason": str(exc)})

    books_path = write_json("books.json", valid)
    errors_path = write_json("errors.json", errors)

    sample = valid[0] if valid else {}
    print(f"books.json={len(valid)} records at {books_path.name}")
    print(f"errors.json={len(errors)} records at {errors_path.name}")
    print(f"sample_price_gbp={sample.get('price_gbp')!r}")
    print(f"sample_product_url={sample.get('product_url')!r}")


if __name__ == "__main__":
    main()
