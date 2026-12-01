"""Entry point for the polite Books to Scrape pipeline."""

from fetcher import CATALOGUE_URL, FetchError, fetch


def main() -> None:
    """Stage 1: prove that the first catalogue page arrives and is cached."""
    try:
        fetch(CATALOGUE_URL.format(page=1))
    except FetchError as exc:
        print(f"FETCH ERROR: {exc}")
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
