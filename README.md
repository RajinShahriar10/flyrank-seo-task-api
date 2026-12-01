# FlyRank Internship Backend

A3 — **Containerize your stack** (Postgres in Docker behind the unchanged task API) — lives in [`FlyRank Internship Backend W3 A3/`](<./FlyRank Internship Backend W3 A3/>).

BE-03 — **Auth: Login & Protect** (Supabase Auth + FastAPI bearer-protected routes) — lives in [`FlyRank Internship Backend W4 BE-03/`](<./FlyRank Internship Backend W4 BE-03/>).

BE-05 — **The polite scraper** (Books to Scrape → validated JSON with cache, delay and run report) — lives in [`FlyRank Internship Backend W5 BE-05/`](<./FlyRank Internship Backend W5 BE-05/>).

From the repository root:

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

`FlyRank Internship Backend W2/` and `FlyRank Internship Backend W3/` are archived local snapshots of the earlier assignments and are gitignored.
