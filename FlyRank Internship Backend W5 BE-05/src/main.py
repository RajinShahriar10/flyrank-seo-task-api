"""Entry point for the polite Books to Scrape pipeline."""

from discovery import discover, unique_book_urls
from fetcher import FetchError


def main() -> None:
    """Stage 2: discover 60 unique book URLs from three catalogue pages."""
    try:
        pages = discover(max_pages=3)
    except FetchError as exc:
        print(f"FETCH ERROR: {exc}")
        raise SystemExit(1) from exc

    discovered = sum(len(page.book_urls) for page in pages)
    unique_urls = unique_book_urls(pages)
    print(f"catalogue_pages={len(pages)}")
    print(f"discovered={discovered}")
    print(f"unique_urls={len(unique_urls)}")


if __name__ == "__main__":
    main()
