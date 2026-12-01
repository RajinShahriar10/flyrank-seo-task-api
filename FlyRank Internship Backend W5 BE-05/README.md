# The polite scraper (BE-05 / A9)

Python scraper that turns three catalogue pages from Books to Scrape into clean, schema-checked JSON — politely, with a cache, a delay, an identifying user-agent, a timeout, and an honest run report.

## Target classification

| Item | Decision |
| --- | --- |
| Target | `https://books.toscrape.com/` |
| Why this site | The owner's sandbox page at `https://toscrape.com/` calls it “a fictional bookstore that desperately wants to be scraped” and “a safe place for beginners learning web scraping”. It exists for this exact purpose, so this is an appropriate target. |
| Scope | The **first three catalogue pages only**: `page-1.html`, `page-2.html`, `page-3.html`, reached by following the site's own `next` link. Exactly 60 book pages. |
| Data collected | `title`, `product_url`, `price_text`, `availability_text`, `rating_text`, `description`, `source_page`, `fetched_at`; then normalized to add `price_gbp`. |
| Not collected | No login, no paywall, no personal data, no other ToScrape pages, and no site outside `books.toscrape.com`. |

**Robots check:** one request to `https://books.toscrape.com/robots.txt` returned `HTTP/1.1 404 Not Found` on 2026-12-01. That is **“no robots file found”** — a missing file is not permission. Permission here comes from the sandbox's explicit self-description, and this code stays inside the three-page scope.

> I will not reuse this code on another site without checking its rules and terms first.

## Lane and setup

Python 3.10+ with `requests`, `Beautiful Soup` and `Pydantic`. No database, paid proxy, cloud account or credit card is needed.

From the repository root, one copy-pasteable line installs dependencies and runs the pipeline:

```cmd
cd "FlyRank Internship Backend W5 BE-05" && python -m pip install -r requirements.txt && python src/main.py
```

Once dependencies are installed, the **one documented pipeline command** is:

```cmd
python src/main.py
```

It processes the first three catalogue pages, visits all 60 book pages, and writes `output/books.json`, `output/errors.json` and `output/run-report.json`.

| Path | Meaning |
| --- | --- |
| `cache/` | Saved HTML. Ignored by git; development reads from here instead of the site. |
| `output/books.json` | The 60 validated records (committed sample output). |
| `output/errors.json` | Records or pages that failed, each with a reason (empty on a clean run). |
| `output/run-report.json` | Honest counts and timings for the run. |
| `docs/run-report-broken.json`, `docs/errors-broken.json` | Evidence from the deliberate broken-page drill. |

## Pipeline checkpoints

| Stage | What it proved | Observed output |
| --- | --- | --- |
| 0 · Classify | Target, scope, robots result and ethics note written down | `robots.txt` → 404; three-page scope |
| 1 · Fetch | First run fetches, second reads cache; size reported, no HTML dump | `FETCH … bytes=50469`, then `CACHE HIT … bytes=50509` |
| 2 · Discover | Follow the site's `next` link, resolve URLs, deduplicate | `catalogue_pages=3`, `discovered=60`, `unique_urls=60` |
| 3 · Extract | Eight raw fields from each product area, with provenance | `detail_pages=60`; one full raw record printed |
| 4 · Normalize & validate | Price becomes a number; schema rejects bad records; rerun is stable | `books.json=60`, `errors.json=0`, identical SHA-256 after rerun |
| 5 · Survive & report | One fake URL is skipped, 59+ good records survive, report written | broken drill: `failed_pages=1`, `books.json=60`; clean run: `failed_pages=0` |
| Fix · Encoding | The site declares UTF-8 but omits the header charset; declared it explicitly | `price_text` is `£51.77`, never `Â£51.77`; regression test added |
| 6 · Publish | Tests, README, evidence and public push | `python -m pytest -q` → **7 passed**; 7+ stage commits |

## Record schema

`src/schema.py` defines a Pydantic model with `extra="forbid"`. Every record is validated **before** it reaches `books.json`.

| Field | Type | Rule |
| --- | --- | --- |
| `title` | `str` | Non-empty |
| `product_url` | `str` | Canonical identity; `https://` on `books.toscrape.com` |
| `price_text` | `str` | Original scraped text, e.g. `£51.77` |
| `price_gbp` | `float` | Parsed from `price_text`, greater than 0 |
| `availability_text` | `str` | Non-empty |
| `rating_text` | `str` | Non-empty word such as `Three` |
| `description` | `str \| null` | `null` when the page has no description; never invented |
| `source_page` | `str` | Catalogue page the book was found on; `https://` on the sandbox |
| `fetched_at` | `str` | ISO-8601 UTC time from the cache sidecar — provenance |

A failing record goes to `errors.json` with the Pydantic reason and never enters `books.json`.

## Politeness rules

- **User-agent:** every real request sends `FlyRankInternship-A9/1.0 (+https://github.com/RajinShahriar10/flyrank-seo-task-api)` so the site owner can identify the bot.
- **Timeout:** 5 seconds; a hung request gives up instead of waiting forever.
- **Delay:** at least 600 ms between real requests (the PDF asks for at least 500 ms). Cached reads never touch the network and need no delay.
- **Cache first:** HTML is saved under `cache/` and reused during development. A clean-cache run was measured at **75.824 s** for 63 real requests; a warm rerun makes zero site requests.
- **Status check:** only HTTP 200 is parsed. 404 and 403 are logged and **not** retried; a timeout or 5xx gets exactly one retry after a 1-second pause.
- **Scope:** only the first three catalogue pages and their 60 books. No login, no paywall, no other pages.
- **Decoding:** the sandbox declares UTF-8 in its HTML but omits the charset in the HTTP header, so the fetcher sets `response.encoding = "utf-8"` explicitly. Without that, `£` becomes `Â£`.

## Real run report

This is the committed `output/run-report.json` from a warm-cache rerun — 60 valid records, zero failures, and 63 cache hits instead of 63 new requests:

```json
{
  "started_at": "2026-12-01T07:43:26Z",
  "finished_at": "2026-12-01T07:43:29Z",
  "duration_seconds": 2.455,
  "catalogue_pages": 3,
  "book_urls": 60,
  "pages_fetched": 0,
  "cache_hits": 63,
  "retries": 0,
  "valid_records": 60,
  "invalid_records": 0,
  "failed_pages": 0,
  "demo_broken_url_injected": false,
  "outputs": [
    "books.json",
    "errors.json",
    "run-report.json"
  ]
}
```

### Broken-page drill

Add one deliberately fake URL on our side; do not hammer the real site:

```cmd
set BE05_DEMO_BROKEN_URL=1 && python src/main.py
```

Result (`docs/run-report-broken.json`): `book_urls: 61`, `failed_pages: 1`, `valid_records: 60`, `cache_hits: 63`. `docs/errors-broken.json` records the single reason:

```json
[
  {
    "product_url": "https://books.toscrape.com/catalogue/this-book-does-not-exist/index.html",
    "source_page": "https://books.toscrape.com/catalogue/page-1.html",
    "reason": "status 404 for https://books.toscrape.com/catalogue/this-book-does-not-exist/index.html"
  }
]
```

Rerun without the variable to restore the clean `errors.json`. A 404 is never retried.

## Tests

```cmd
python -m pytest -q
```

**7 passed.** They cover the PDF's required five plus two extras:

- price normalization, including a bad price that must fail
- relative → absolute URL resolution with `urljoin`
- missing description stored as `null`
- duplicate URLs removed while preserving order
- malformed fixture raises `ExtractionError`
- schema rejects a non-HTTPS / off-sandbox URL
- fetcher sends the identifying user-agent and timeout, decodes UTF-8, and never re-requests a cached page

Fixtures live in `tests/fixtures/`; no test needs the live website.

## Why no browser was needed

Books to Scrape sends every field we need in the HTML the server returns, so a browser would add process startup, script execution and memory for zero extra data. Plain HTTP plus Beautiful Soup is cheaper and sufficient for this assignment.

## Ethics note

If a site offers an official API, use that instead of scraping. Never bypass a login, paywall, CAPTCHA or block — a refusal is final, not a puzzle. Collect only the fields the task needs, identify the bot, go slowly, and stop when the agreed scope is done. I touched only a sandbox that says it exists for scraping practice, and I would check a new site's rules and terms before pointing this code at it.

## One honest limitation

Selectors depend on the sandbox's current markup and descriptions include the site's trailing `...more` text, which I kept verbatim rather than inventing cleaned prose. The fixtures catch basic parsing regressions, but a layout redesign would still need a selector update. The retry is deliberately a single retry; exponential backoff, `Retry-After` and structured logs are next week's assignment, not claimed here.

## Requirements checklist

| PDF requirement | Evidence | Status |
| --- | --- | --- |
| One documented command processes exactly the first 3 catalogue pages and discovers 60 unique URLs | `python src/main.py`; `catalogue_pages=3`, `unique_urls=60` | ✅ |
| Every detail page produces the eight raw fields plus numeric `price_gbp` | `src/extract.py`, `src/schema.py`, `output/books.json` | ✅ |
| Records schema-validated before storage; failures in `errors.json` with a reason | Pydantic `BookRecord`; broken-drill error shown above | ✅ |
| `output/books.json` holds exactly 60 unique records after first run and rerun | 60 / 60; identical SHA-256 on rerun | ✅ |
| Identifying user-agent, timeout, ≥500 ms delay, status check, cache for development | 600 ms; 5 s; UA string above; `cache/` ignored | ✅ |
| README documents target classification and robots result | Sections above | ✅ |
| Deliberately broken URL logged and skipped; good records survive | Broken drill above | ✅ |
| `run-report.json` reports counts, failures, cache hits and duration | Pasted report above | ✅ |
| Public GitHub repo, 7+ meaningful commits, stranger-runnable README | Public repo + commit trail below; clean-cache run 75.824 s | ✅ |

## “Done means” / PDF audit

| PDF “Done means” item | Evidence | Status |
| --- | --- | --- |
| Clean run produces 60 validated unique records and a proving report | Pasted `run-report.json` | ✅ |
| Rerun produces the same 60, no duplicates, mostly cache | Identical hash; 63 cache hits, 0 fetches | ✅ |
| One broken page skipped and reported, never takes the run down | `failed_pages: 1`, `valid_records: 60` | ✅ |
| Public repo runnable in five minutes, with classification, schema and politeness rules | This README | ✅ |
| Parser tests: at least five unit tests for the named cases | 7 passed, listed above | ✅ |
| Background execution with concurrency cap (only if A7 completed) | A7 is not part of this repo's BE-05 build; not claimed | — |
| Optional: browser cost comparison, CSV export, change detection, dashboard, pro retry, local Ollama enrichment, AI rematch | Not attempted; not claimed. Selector fixtures were included with the tests | — |

## Commit trail

`BE-05 Stage 0: classify scraping target` → `BE-05 Stage 1: fetch and cache HTML` → `BE-05 Stage 2: discover three catalogue pages` → `BE-05 Stage 3: extract book details` → `BE-05 Stage 4: validate normalized records` → `BE-05 Stage 5: survive failures, report the run` → `BE-05 Fix: decode sandbox HTML as UTF-8` → `BE-05 Stage 6: publish scraper evidence`.
