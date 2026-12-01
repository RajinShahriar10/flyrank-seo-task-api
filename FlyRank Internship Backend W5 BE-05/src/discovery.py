"""Discover book URLs from the first three catalogue pages."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from fetcher import CATALOGUE_URL, fetch


DEMO_BROKEN_URL = "https://books.toscrape.com/catalogue/this-book-does-not-exist/index.html"


@dataclass(frozen=True)
class CataloguePage:
    url: str
    book_urls: tuple[str, ...]


def parse_catalogue_page(html: str, page_url: str) -> tuple[list[str], str | None]:
    """Return absolute book URLs and the absolute next-page URL, if any."""
    soup = BeautifulSoup(html, "html.parser")
    links = []
    for anchor in soup.select("article.product_pod h3 a[href]"):
        links.append(urljoin(page_url, anchor["href"]))

    next_anchor = soup.select_one("li.next a[href]")
    next_url = urljoin(page_url, next_anchor["href"]) if next_anchor else None
    return links, next_url


def discover(max_pages: int = 3) -> list[CataloguePage]:
    """Follow the site's own next link and collect the first `max_pages` pages."""
    pages: list[CataloguePage] = []
    page_url: str | None = CATALOGUE_URL.format(page=1)

    while page_url and len(pages) < max_pages:
        current_url = page_url
        html = fetch(current_url).html
        book_urls, next_url = parse_catalogue_page(html, current_url)
        pages.append(CataloguePage(url=current_url, book_urls=tuple(book_urls)))
        page_url = next_url
    return pages


def unique_book_urls(pages: list[CataloguePage]) -> list[str]:
    """Preserve discovery order while removing duplicate book URLs."""
    return list(dict.fromkeys(url for page in pages for url in page.book_urls))


def inject_demo_broken_url(pages: list[CataloguePage]) -> list[CataloguePage]:
    """Add one deliberately fake URL for the Stage 5 failure drill."""
    if not pages:
        return pages
    first = pages[0]
    return [
        CataloguePage(
            url=first.url,
            book_urls=(*first.book_urls, DEMO_BROKEN_URL),
        ),
        *pages[1:],
    ]
