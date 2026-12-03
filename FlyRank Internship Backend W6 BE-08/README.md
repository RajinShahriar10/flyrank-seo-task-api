# PDF report generator (BE-08)

A small FastAPI service that turns SQLite rows into a real PDF report and hands
out the file by link:

```text
200 orders -> one SQL function -> branded HTML -> headless Chromium -> PDF on disk
                                                                        |
                                     JSON returns the link, not the bytes
```

The required pipeline runs inside a plain endpoint (as the assignment asks).
An optional A7-style stretch moves the same pipeline into durable Inngest steps
and adds a Monday 08:00 cron.

## What is here

- `report.db` holds 200 invented shop orders and the generated-report records.
- `get_report_data()` runs four aggregations: totals, top five products, orders
  per day, and the long order list.
- `render_html()` builds a branded HTML page; Playwright prints it to A4 with
  repeating table headers, page numbers and `break-inside: avoid` on rows.
- `POST /reports` generates synchronously and returns `201` + id + link.
- `GET /reports/{id}` returns the record; `GET /reports/{id}/file` streams the
  PDF from disk. Unknown ids are `404`.
- Two rapid POSTs on the same day reuse one report (`200`, same id, one file).
- `"async": true` returns `202` and uses the optional background job.
- `weekly-report` is a Monday 08:00 cron with no request at all.

## Run it

Requirements: Python 3.10+, Node.js only for the optional background stretch.

```cmd
cd "FlyRank Internship Backend W6 BE-08"
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m src.seed
python -m uvicorn src.main:app --port 8000
```

Then open <http://localhost:8000/docs>. The database and PDFs are generated at
runtime and are ignored by Git; the seed script is their recipe.

Seed twice and the row count stays at 200 because the script deletes first:

```text
> python -m src.seed
seeded 200 orders into ...\report.db
> python -m src.seed
seeded 200 orders into ...\report.db
> python -c "from src import db; print(db.order_count())"
200
```

Optional background stretch, in two terminals:

```powershell
# Terminal 1
cd "FlyRank Internship Backend W6 BE-08"
$env:INNGEST_DEV = "1"
python -m uvicorn src.main:app --port 8000
```

```cmd
:: Terminal 2
cd "FlyRank Internship Backend W6 BE-08"
npx inngest-cli@latest dev -u http://localhost:8000/api/inngest --no-discovery
```

Dashboard: <http://localhost:8288>. The core sync endpoints work without
Inngest; only `"async": true` and the cron need the dev server.

## API and functions

| Kind | Name | What it does |
| --- | --- | --- |
| Endpoint | `GET /health` | `{"status":"ok"}` |
| Endpoint | `POST /reports` | Body `{"days":7,"force":false,"async":false}`; `201` + id + file link, or `200` for the same day/window |
| Endpoint | `GET /reports` | All generated reports and links |
| Endpoint | `GET /reports/{id}` | One record, including the stored path |
| Endpoint | `GET /reports/{id}/file` | `FileResponse` PDF from disk; `409` while pending |
| Endpoint | `/api/inngest` | Inngest discovery/execution path (stretch) |
| Function | `generate-report` | Event `report/generate`; `query-report-data` → `render-report-pdf` → `save-report` |
| Function | `weekly-report` | Cron `0 8 * * 1` (Mondays 08:00 UTC) |

`days` tunes the daily-trend window (1–90, default 7). Totals and the top-five
table always cover all orders, matching the report's "total" labels. `force`
skips the once-a-day check.

## The SQL

The four aggregation queries behind the report (`src/report_data.py`):

```sql
-- 1. totals
SELECT
    COUNT(*) AS orders,
    COALESCE(SUM(amount), 0) AS revenue,
    COALESCE(AVG(amount), 0) AS average_order
FROM orders;

-- 2. top five products by revenue
SELECT
    product,
    COUNT(*) AS orders,
    SUM(amount) AS revenue
FROM orders
GROUP BY product
ORDER BY revenue DESC, product ASC
LIMIT 5;

-- 3. orders per day (the two ? are the window start and end)
SELECT
    date(created_at) AS day,
    COUNT(*) AS orders,
    SUM(amount) AS revenue
FROM orders
WHERE date(created_at) BETWEEN ? AND ?
GROUP BY day
ORDER BY day ASC;

-- 4. the long table (all orders, on purpose)
SELECT id, customer, product, amount, created_at
FROM orders
ORDER BY created_at DESC, id DESC;
```

`python -m src.report_data --days 7` prints the whole object as JSON. The
top-five sums are always less than total revenue, which is the quick sanity
check that the `GROUP BY` is not double-counting.

## The 202-free proof: POST → download

Real timings against the running API (warm client, 200 orders):

```text
POST /reports {"days":8}              -> 201 in 1041 ms
  {"id":"e724e4b3af134e429c3d9a264804645b","status":"done",
   "file":"/reports/e724e4b3af134e429c3d9a264804645b/file", ...}

POST /reports {"days":8} again        -> 200 in 2 ms, same id

GET /reports/e724e4b3af134e429c3d9a264804645b
  -> 200 {"status":"done","path":"sales-report-2026-12-03-e724e4b3.pdf", ...}

GET /reports/e724e4b3af134e429c3d9a264804645b/file
  -> 200 application/pdf, 115,989 bytes, starts with %PDF-
```

Download it:

```cmd
curl -o my-report.pdf http://localhost:8000/reports/e724e4b3af134e429c3d9a264804645b/file
```

The JSON responses stay tiny. Only the `/file` endpoint moves the PDF, and it
reads from `reports/` on disk; the bytes never travel through the database.

## The PDF: clean page breaks

The generated report is **8 A4 pages** for 200 orders. Page 1 has the totals,
top products and daily trend; the long order table repeats its header on every
page and the footer prints `Page N of 8`.

The two lines that fix the classic trap:

```css
tr { break-inside: avoid; page-break-inside: avoid; }
thead { display: table-header-group; }
```

Verified on the real file: all **200 order ids appear exactly once**, every page
after page 1 starts with the five column headers, and rows are kept whole.
Screenshot of page 1 (committed as `docs/report-page-1.png`):

![Generated report, page 1](docs/report-page-1.png)

Page 2 shows the repeated header at the top of the long table:

![Generated report, page 2](docs/report-page-2.png)

## Stage 4 sentence — when to leave the request

For 200 orders the endpoint answers in about **1 second**, but at 5,000 orders
it took **2.5 seconds** and produced a **163-page, 654 KB** PDF. I would move
generation out of the request once it crosses a few seconds, when reports get
large, or when several users can click at once — a request should not hold a
worker and a headless browser hostage. The optional async mode below is exactly
that move.

## Stage 5: ask twice, get one

The check is a database slot keyed by `daily:<date>:<days>`, backed by a UNIQUE
constraint. A `force: true` request gets a unique `force:<uuid>` slot instead.

Real proof with two rapid POSTs:

```text
first POST  -> 201, id e724..., file count 3 -> 4
second POST -> 200, id e724... (same), file count 4 -> 4
force POST  -> 201, a new id, file count 4 -> 5
```

**What it protects against:** the double-clicked "Generate" button that would
otherwise create two identical PDFs, waste CPU and leave a duplicate file.
**A real-world example where it costs money:** the same missing check on an
"email my invoice" action sends a customer the same invoice twice — the
workshop's "never email a customer twice" is this same rule with higher stakes.

## Stretch: background job (202 + poll)

`POST /reports {"days":14,"async":true}` creates a `pending` row, sends
`report/generate`, and answers immediately:

```text
POST async   -> 202 in 79 ms  {"status":"pending", ...}
GET /reports/<id>  -> pending ... done after 2.0 s
GET /reports/<id>/file -> 200, 117,348-byte PDF
```

The function is three durable steps (`query-report-data` 24 ms,
`render-report-pdf` 1.117 s, `save-report` 136 ms) and is idempotent on
`event.data.id` with concurrency 1. Run
`01M8X219DSCHYSAZ66DRGAHD2K` is completed in the dashboard:

![Background report run](docs/dashboard-background-run.png)

**What got better for the user, and what got more complex for me:** the click
returns in 79 ms instead of waiting on Chromium, but I now run a second server,
split the pipeline across durable step boundaries, and the status endpoint has
to handle `pending` and `409` before the file exists.

## Stretch: Monday 08:00 cron

`weekly-report` triggers on `0 8 * * 1` and writes a report keyed by the Monday
date, so re-running the same Monday reuses the existing file. I invoked it
manually through the dev server to prove the code path:

```text
run 01M8X20MG6PGY5P6CN6P7WFTJV  weekly-report  COMPLETED
report id weekly-2026-11-30  status done  8 pages
```

**If the server was down at 08:00:** that Monday's run is skipped — Inngest does
not replay a cron window that had no listener. A production deployment would add
a startup catch-up check (or a separate scheduler with backfill) so the missing
report is generated on the next boot.

## Extras

- **Pretty report:** brand header, teal/amber accents, summary cards, revenue
  bars, repeating table header and page-number footer.
- **Parameterized window:** `{"days": 14}` changes the daily-trend section and
  the PDF subtitle; the value is validated to 1–90.
- **Control panel:** `GET /reports` lists every generated report with links.
- **Nice filenames:** `sales-report-2026-12-03-c330fee6.pdf` (date + short id).
- **Big-table experiment:** seeding 5,000 rows took the endpoint from **1041 ms
  / 8 pages / 116 KB** to **2.52 s / 163 pages / 654 KB**. That is still fine
  for one click, but it shows the request cost grows with the data — exactly the
  pressure that justifies the background-job stretch above.
- **Not attempted:** the optional AI rematch bonus stage and the Mailpit email
  stretch. The hand-built version is the submission.

## Tests

```cmd
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Current result: **13 passed**. Tests cover seeding twice, the four aggregation
sections, the `201`/`200` idempotency contract, `force`, `404`s, the async `202`
+ pending flow, the out-of-range `days` validation, the Inngest idempotency and
concurrency config, and the Monday cron expression/save step. The AI browser is
faked in API tests; one real PDF is rendered by the manual pipeline.

## Evidence files

| Path | What it proves |
| --- | --- |
| `docs/report-page-1.png` | Page 1 of a real generated PDF |
| `docs/report-page-2.png` | The long table's header repeats on page 2 |
| `docs/dashboard-background-run.png` | The async job's three completed steps |
| `docs/dashboard-runs.png` | Runs list with the background and cron runs |
| `reports/` | Generated PDFs (ignored by Git) |
| `report.db` | Orders + report records (ignored by Git) |

## Notes and limits

- The database and PDFs are local runtime state. `report.db` and `reports/` are
  gitignored; `src/seed.py` recreates the data.
- SQLite opens one connection per request; WAL mode would be the next step under
  concurrent writes.
- The once-a-day key includes `days`, so a 7-day and a 14-day report on the same
  day are different reports. `force: true` always creates a fresh one.
- Playwright's Chromium is a dev dependency download (`playwright install
  chromium`), not a system browser.
- The core pipeline needs no API key and no paid service; the background stretch
  needs Node.js only for the Inngest dev server.
