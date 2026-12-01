from pathlib import Path

import pytest

from discovery import CataloguePage, parse_catalogue_page, unique_book_urls
from extract import ExtractionError, extract_raw_record
from normalize import NormalizationError, normalize, price_to_gbp

FIXTURES = Path(__file__).parent / "fixtures"
PAGE_URL = "https://books.toscrape.com/catalogue/page-1.html"
BOOK_URL = "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_price_normalization() -> None:
    assert price_to_gbp("£51.77") == 51.77
    assert price_to_gbp(" £ 12.34 ") == 12.34
    with pytest.raises(NormalizationError):
        price_to_gbp("not a price")


def test_relative_to_absolute_urls() -> None:
    links, next_url = parse_catalogue_page(fixture("catalogue.html"), PAGE_URL)
    assert links[0] == BOOK_URL
    assert next_url == "https://books.toscrape.com/catalogue/page-2.html"


def test_missing_description_is_null() -> None:
    record = extract_raw_record(
        fixture("book_no_description.html"),
        BOOK_URL,
        PAGE_URL,
        "2026-12-01T02:00:00Z",
    )
    assert record.description is None
    assert record.price_text.strip() == "£ 12.34"


def test_duplicate_urls_are_removed() -> None:
    page = CataloguePage(url=PAGE_URL, book_urls=(BOOK_URL, BOOK_URL))
    assert unique_book_urls([page]) == [BOOK_URL]


def test_malformed_fixture_raises_extraction_error() -> None:
    with pytest.raises(ExtractionError, match="product_main"):
        extract_raw_record(
            fixture("book_malformed.html"),
            BOOK_URL,
            PAGE_URL,
            "2026-12-01T02:00:00Z",
        )


def test_schema_requires_https_sandbox_url() -> None:
    record = extract_raw_record(
        fixture("book_no_description.html"),
        "http://example.com/book/index.html",
        PAGE_URL,
        "2026-12-01T02:00:00Z",
    )
    with pytest.raises(NormalizationError, match="https"):
        normalize(record)
