"""Entry point for the polite Books to Scrape pipeline."""

from discovery import discover
from extract import extract_all, show_one
from fetcher import FetchError


def main() -> None:
    """Stage 3: extract the eight raw fields from all 60 detail pages."""
    try:
        pages = discover(max_pages=3)
        records = extract_all(pages)
    except FetchError as exc:
        print(f"FETCH ERROR: {exc}")
        raise SystemExit(1) from exc

    print(show_one(records[0]))
    print(f"detail_pages={len(records)}")


if __name__ == "__main__":
    main()
