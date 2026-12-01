"""Extract raw book fields from cached detail-page HTML."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from bs4 import BeautifulSoup

from discovery import CataloguePage, unique_book_urls
from fetcher import FetchError, fetch


class ExtractionError(ValueError):
    """Raised when a detail page cannot supply a required field."""


@dataclass(frozen=True)
class ExtractionOutcome:
    records: list[RawBook]
    failures: list[dict[str, str]]


@dataclass(frozen=True)
class RawBook:
    title: str
    product_url: str
    price_text: str
    availability_text: str
    rating_text: str | None
    description: str | None
    source_page: str
    fetched_at: str

    def as_dict(self) -> dict:
        return asdict(self)


def _text(soup: BeautifulSoup, selector: str, label: str) -> str:
    node = soup.select_one(selector)
    if node is None:
        raise ExtractionError(f"missing {label} ({selector})")
    value = node.get_text(" ", strip=True)
    if not value:
        raise ExtractionError(f"empty {label} ({selector})")
    return value


def extract_raw_record(
    html: str, product_url: str, source_page: str, fetched_at: str
) -> RawBook:
    """Return the eight raw fields for one book detail page."""
    soup = BeautifulSoup(html, "html.parser")
    product = soup.select_one("div.product_main")
    if product is None:
        raise ExtractionError("missing div.product_main")

    rating_node = product.select_one("p.star-rating")
    rating_text = None
    if rating_node is not None:
        classes = [name for name in rating_node.get("class", []) if name != "star-rating"]
        rating_text = classes[0] if classes else None

    description_node = soup.select_one("#product_description + p")
    description = description_node.get_text(" ", strip=True) if description_node else None
    description = description or None

    return RawBook(
        title=_text(product, "h1", "title"),
        product_url=product_url,
        price_text=_text(product, "p.price_color", "price_text"),
        availability_text=_text(product, "p.availability", "availability_text"),
        rating_text=rating_text,
        description=description,
        source_page=source_page,
        fetched_at=fetched_at,
    )


def extract_all(pages: list[CataloguePage]) -> ExtractionOutcome:
    """Fetch and extract each book separately; one bad page cannot kill the run."""
    source_by_url = {
        url: page.url for page in pages for url in page.book_urls
    }
    records: list[RawBook] = []
    failures: list[dict[str, str]] = []
    for url in unique_book_urls(pages):
        try:
            result = fetch(url)
            records.append(
                extract_raw_record(
                    result.html, result.url, source_by_url[url], result.fetched_at
                )
            )
        except (FetchError, ExtractionError) as exc:
            failures.append(
                {
                    "product_url": url,
                    "source_page": source_by_url.get(url, ""),
                    "reason": str(exc),
                }
            )
    return ExtractionOutcome(records, failures)


def show_one(record: RawBook) -> str:
    """Pretty-print one raw record without dumping any HTML."""
    return json.dumps(record.as_dict(), indent=2, ensure_ascii=False)
