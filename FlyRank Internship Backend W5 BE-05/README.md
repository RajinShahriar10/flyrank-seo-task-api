# The polite scraper (BE-05)

Python scraper that turns three catalogue pages from Books to Scrape into clean, schema-checked JSON — politely, with a cache, a delay, an honest user-agent, and a run report.

## Target classification

| Item | Decision |
| --- | --- |
| Target | `https://books.toscrape.com/` |
| Why this site | The owner's sandbox page at `https://toscrape.com/` calls it “a fictional bookstore that desperately wants to be scraped” and “a safe place for beginners learning web scraping”. It exists for this exact purpose. |
| Scope | The **first three catalogue pages only**: `page-1.html`, `page-2.html`, `page-3.html`, reached by following the site's own `next` link. Exactly 60 book pages. |
| Data collected | `title`, `product_url`, `price_text`, `availability_text`, `rating_text`, `description`, `source_page`, `fetched_at`; then normalized to add `price_gbp`. |
| Not collected | No login, no paywall, no personal data, no other ToScrape pages, and no site outside `books.toscrape.com`. |

**Robots check:** one request to `https://books.toscrape.com/robots.txt` returned `HTTP/1.1 404 Not Found` on 2026-12-01. That is **“no robots file found”** — a missing file is not permission. Permission here comes from the sandbox's explicit self-description, and this code stays inside the three-page scope.

> I will not reuse this code on another site without checking its rules and terms first.

## Lane and setup

Python 3.10+ with `requests`, `Beautiful Soup`, and `Pydantic`.

```cmd
cd "FlyRank Internship Backend W5 BE-05"
python -m pip install -r requirements.txt
python src/main.py
```

The one documented command is `python src/main.py`, run from this folder. It processes the first three catalogue pages, visits all 60 book pages, and writes `output/books.json`, `output/errors.json` and `output/run-report.json`.
