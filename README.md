# FlyRank Internship Backend

W3 — **SQLite-backed Task API** (the earlier archive, including its AI rematch notes) — lives in [`FlyRank Internship Backend W3/`](<./FlyRank Internship Backend W3/>).

A3 — **Containerize your stack** (Postgres in Docker behind the unchanged task API) — lives in [`FlyRank Internship Backend W3 A3/`](<./FlyRank Internship Backend W3 A3/>).

BE-03 — **Auth: Login & Protect** (Supabase Auth + FastAPI bearer-protected routes) — lives in [`FlyRank Internship Backend W4 BE-03/`](<./FlyRank Internship Backend W4 BE-03/>).

BE-05 — **The polite scraper** (Books to Scrape → validated JSON with cache, delay and run report) — lives in [`FlyRank Internship Backend W5 BE-05/`](<./FlyRank Internship Backend W5 BE-05/>).

From the repository root:

W3 (SQLite archive):

```cmd
cd "FlyRank Internship Backend W3"
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload
```

A3:

```cmd
cd "FlyRank Internship Backend W3 A3"
copy .env.example .env
docker compose up
```

BE-03:

```cmd
cd "FlyRank Internship Backend W4 BE-03"
copy .env.example .env
python -m pip install -r requirements.txt
python run.py
```

BE-05:

```cmd
cd "FlyRank Internship Backend W5 BE-05"
python -m pip install -r requirements.txt
python src/main.py
```

Each folder has its own `README.md` with the full setup, proofs and evidence.

`FlyRank Internship Backend W2/` is an archived local snapshot and is gitignored. `FlyRank Internship Backend W3/` is now published here as a readable archive; its `tasks.db`, PDF and caches stay gitignored.
