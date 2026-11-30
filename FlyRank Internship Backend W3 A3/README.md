# SEO Audit Task Queue — Postgres in Docker

**FlyRank Backend AI Engineering · A3 (BE-04)** — the A2 task API with its storage swapped once more: SQLite file → Postgres container. The routes, validation and JSON contract are the ones from A1/A2; only the repository underneath changed.

> Run every command below from this folder: `FlyRank Internship Backend W3 A3/`. The repository-root README points here.

```
A1: Client → FastAPI → Python list        (dies on restart)
A2: Client → FastAPI → SQLite tasks.db    (survives process restart)
A3: Client → FastAPI → Postgres in Docker (survives app + container restart)
```

## The architecture claim, honestly

`main.py` contains **no storage code and no SQL**. In A2 it did `import database`; now it does `from repository import database`. That is the only functional line that changed — plus the Swagger description string. Every route body is byte-for-byte the A2 version.

`repository.py` is the single wiring point:

```python
if os.getenv("STORAGE_BACKEND", "sqlite").lower() == "postgres":
    import postgres_repository as database
else:
    import database
```

`postgres_repository.py` implements the **same public functions** as the SQLite `database.py`, so the routes keep calling `database.list_tasks(...)`, `database.create_task(...)`, etc.:

| Interface | SQLite (A2) | Postgres (A3) |
| --- | --- | --- |
| `init_db()` | `CREATE TABLE IF NOT EXISTS` | executes `db/init.sql` |
| `list_tasks(done, search, limit, offset)` | `WHERE`, `LIKE`, `LIMIT/OFFSET` | `WHERE`, `ILIKE`, `LIMIT/OFFSET` |
| `get_task(id)` | `SELECT ... WHERE id = ?` | `SELECT ... WHERE id = %s` |
| `create_task(title)` | `INSERT` + `lastrowid` | `INSERT ... RETURNING` |
| `update_task(id, title, done)` | dynamic partial `UPDATE` | same, with `RETURNING` |
| `delete_task(id)` | rowcount | rowcount |
| `stats()` / `reset()` | `COUNT` / reseed | `COUNT FILTER` / reseed + `setval` |

All user-supplied values go through `?` (SQLite) or `%s` (Postgres) placeholders. Nothing is string-glued into a query.

## Files added for A3

| File | Purpose |
| --- | --- |
| `postgres_repository.py` | Postgres implementation of the A2 repository interface |
| `repository.py` | Picks SQLite or Postgres from `STORAGE_BACKEND` |
| `db/init.sql` | The one schema file: table, two indexes, first-run seeds, sequence fix |
| `.env.example` | Committed template; real `.env` is gitignored |
| `Dockerfile` | App image (`python:3.12-slim`) |
| `docker-compose.yml` | `db` (Postgres + named volume), `app`, optional `cache` (Redis) |
| `cache.py` | Optional Redis `PING` at startup; never fatal |
| `scripts/explain_index.py` | Stretch: `EXPLAIN ANALYZE` before/after an index |
| `pytest.ini` | Keeps tests scoped to the root `tests/` folder |

## Run the whole stack

Docker Desktop is required (see [install steps](#install-docker-if-not-present)). Then, from this folder:

```cmd
copy .env.example .env
docker compose up
```

`docker compose up --build -d` is the same stack with a forced rebuild in the background. Open http://localhost:8000/docs. The Postgres service is healthy-checked with `pg_isready`, and the app waits for it before starting. `STORAGE_BACKEND=postgres` and `DATABASE_URL` come from `.env`; the hostname `db` is the compose service name. No credential has a code fallback: Compose requires the `.env` variables, and `postgres_repository.py` refuses to start without `DATABASE_URL`.

### Environment

`.env` is **gitignored**; `.env.example` is committed. Values:

| Key | Example | Used by |
| --- | --- | --- |
| `STORAGE_BACKEND` | `postgres` | `repository.py` swap |
| `DATABASE_URL` | `postgresql://tasks:tasks@db:5432/tasks` | app → Postgres |
| `POSTGRES_USER/PASSWORD/DB` | `tasks` / `tasks` / `tasks` | compose substitutes into the db container |
| `REDIS_URL` | `redis://cache:6379/0` | optional stretch ping |

Postgres is published on `localhost:5432`. For a non-Docker local run override in the shell: `set DATABASE_URL=postgresql://tasks:tasks@localhost:5432/tasks`. For host-side `psql`, set `PGPASSWORD=tasks`; using `docker compose exec db psql ...` avoids that entirely. The values shown are the placeholders from `.env.example`, not secrets in code.

## Endpoints (unchanged from A1/A2)

| Method | Path | What it does | Success | Error |
| --- | --- | --- | --- | --- |
| `GET` | `/tasks` | List, filter and paginate | `200` | `400` for bad `limit`/`offset` |
| `GET` | `/tasks/{id}` | Return one task | `200` | `404` `{"error":"Task 99 not found"}` |
| `POST` | `/tasks` | Create from `{"title":"..."}` | `201` | `400` `{"error":"Title must not be empty"}` |
| `PUT` | `/tasks/{id}` | Update `title` and/or `done` | `200` | `400` invalid body, `404` unknown id |
| `DELETE` | `/tasks/{id}` | Remove a task | `204` empty body | `404` unknown id |

Extras kept from earlier stages: `GET /`, `GET /health`, `GET /stats`, `POST /reset`. Interactive docs: `/docs`.

## Full CRUD cycle against Postgres

Real `curl -i` output from the live stack (status lines and bodies abridged, order preserved):

```console
$ curl -i -X POST ... -d '{"title":"CRUD proof"}'
HTTP/1.1 201 Created
{"id":4,"title":"CRUD proof","done":false}

$ curl -i http://localhost:8000/tasks/4
HTTP/1.1 200 OK
{"id":4,"title":"CRUD proof","done":false}

$ curl -i -X PUT ... -d '{"done":true}' http://localhost:8000/tasks/4
HTTP/1.1 200 OK
{"id":4,"title":"CRUD proof","done":true}

$ curl -i -X DELETE http://localhost:8000/tasks/4
HTTP/1.1 204 No Content

$ curl -i http://localhost:8000/tasks/4
HTTP/1.1 404 Not Found
{"error":"Task 4 not found"}

$ curl -i -X POST ... -d '{"title":""}'
HTTP/1.1 400 Bad Request
{"error":"Title must not be empty"}
```

The probe row was deleted; the database is back to the three seeded jobs.

## Clean-clone round trip

From a fresh clone of published commit `a637159` (the original stack was stopped so the ports were free):

```cmd
git clone . %TEMP%\flyrank-clean-clone-reorg
cd "%TEMP%\flyrank-clean-clone-reorg\FlyRank Internship Backend W3 A3"
copy .env.example .env
docker compose up -d --build
```

`GET /tasks` returned `200` with the three seeded rows; `SELECT COUNT(*) FROM tasks` returned `3`. `git ls-files` in the clone showed no `.env`. The clone's volume was removed with `docker compose down -v`, then the original stack was restored with `docker compose up -d`. `-d` only backgrounds the same command; plain `docker compose up` works identically in a foreground terminal.

## Persistence proof (app restart **and** container restart)

Run these from this folder after `docker compose up -d`:

```cmd
curl -i -X POST http://localhost:8000/tasks -H "Content-Type: application/json" -d "{\"title\":\"Survives both restarts\"}"
docker compose restart app
curl -i http://localhost:8000/tasks
docker compose down
docker compose up -d
curl -i http://localhost:8000/tasks
docker compose exec db psql -U tasks -d tasks -c "SELECT id, title, done FROM tasks ORDER BY id;"
```

The row appeared in all three `GET /tasks` calls and in `psql` after both restarts. Real output (abridged):

```console
$ curl -i -X POST ... -d "{\"title\":\"Persists across restarts\"}"
HTTP/1.1 201 Created
{"id":4,"title":"Persists across restarts","done":false}

$ docker compose restart app
$ curl -s http://localhost:8000/tasks
[ ... {"id":4,"title":"Persists across restarts","done":false} ]

$ docker compose down && docker compose up -d
$ curl -s http://localhost:8000/tasks
[ ... {"id":4,"title":"Persists across restarts","done":false} ]

$ docker compose exec db psql -U tasks -d tasks -c "SELECT id, title, done FROM tasks ORDER BY id;"
 id |              title              | done
----+---------------------------------+------
  1 | Audit /pricing for broken links | f
  2 | Generate sitemap for /blog      | t
  3 | Check meta titles on /docs      | f
  4 | Persists across restarts        | f
(4 rows)
```

Recreating the `db` container after editing `docker-compose.yml` also kept the same rows — a fourth persistence check. `docker compose down` **keeps** the named volume `pgdata`; `docker compose down -v` deliberately deletes it and the next `up` re-seeds the three example jobs. Redis ping was captured in the app logs: `[cache] Redis ping: pong`.

Unit tests: `python -m pytest -q` → **9 passed** with the SQLite repository.

## Database viewer / SQL

```cmd
docker compose exec db psql -U tasks -d tasks -c "SELECT * FROM tasks;"
docker compose exec db psql -U tasks -d tasks -c "SELECT COUNT(*) FROM tasks;"
```

![psql showing the tasks table and its three seeded rows](docs/postgres-data-text.png)

The image above is rendered from the live `psql` session in the `db` container (`\dt` plus `SELECT`); a raw full-desktop capture is also committed as [`docs/postgres-data.png`](docs/postgres-data.png).

`db/init.sql` is mounted at `/docker-entrypoint-initdb.d/init.sql`, so a fresh volume creates the table, indexes and three seeds automatically. The app also executes the same file at startup, which makes a partially initialized volume self-heal. Seeds are guarded by `WHERE NOT EXISTS (SELECT 1 FROM tasks)` and the identity sequence is set to `MAX(id)`, so example tasks never multiply and new ids never collide.

## Stretch goals

- **Redis:** compose starts `cache` (`redis:7-alpine`) with a healthcheck. When `REDIS_URL` is set, `cache.py` sends `PING` once at startup and logs `pong`. A missing Redis logs a warning but never blocks the API, so it stays optional.
- **Database health check:** Compose's `pg_isready` healthcheck gates `depends_on`; a load balancer would use the same signal to stop sending traffic to an instance whose database is unhealthy.
- **Index proof:** `scripts/explain_index.py` seeds 100,000 rows with only 1 in 1000 `done`, drops `idx_tasks_done`, runs `EXPLAIN ANALYZE`, recreates the index, warms it, and runs it again. Run it through the app container, which already has the `db` URL:
  `Get-Content scripts/explain_index.py | docker compose exec -T app python -`
  Real output:

```console
--- BEFORE (no index on done) ---
Seq Scan on tasks  ... (actual time=0.006..10.666 rows=101 loops=1)
  Filter: done
  Rows Removed by Filter: 99903
Execution Time: 10.686 ms

--- AFTER (idx_tasks_done, warm) ---
Index Scan using idx_tasks_done on tasks  ... (actual time=0.010..0.065 rows=101 loops=1)
  Index Cond: (done = true)
Execution Time: 0.082 ms
```

~130× faster for the same 101 rows. The demo rows were then removed with `POST /reset`.

## Tests

```cmd
python -m pytest -q
```

9 tests cover the unchanged A1/A2 contract plus persistence and seeding, using an isolated SQLite file. `tests/conftest.py` forces `STORAGE_BACKEND=sqlite` so a developer's `.env` cannot make unit tests need a running Postgres.

## PDF requirement audit (W3 / A3)

| # | Requirement from the brief | Evidence in this repo |
| --- | --- | --- |
| 1 | Postgres container; whole stack starts with one command | `docker-compose.yml` `db` service; `copy .env.example .env` then `docker compose up` |
| 2 | Connection string from gitignored `.env`, `.env.example` committed, no hardcoded credentials | `.gitignore`, `.env.example`, `repository.py`, `postgres_repository.py` (fails without `DATABASE_URL`), no credential fallbacks in Compose |
| 3 | Table auto-created; three seeds only on first run | `db/init.sql`, mounted and also applied by `init_db()`; `WHERE NOT EXISTS` guard |
| 4 | Five CRUD endpoints on Postgres, same shapes, parameterized queries | `main.py` route table above; `%s` placeholders in `postgres_repository.py` |
| 5 | `200`/`201`/`204`, `400`/`404` with JSON `error` | Full `curl -i` cycle above |
| 6 | Persistence across `docker compose down` → `up` | Named `pgdata` volume; real before/after `psql` output above |
| 7 | Public repo, README, one-command run, `.env.example`, endpoint table, `curl -i`, DB screenshot | This README, [endpoint table](#endpoints-unchanged-from-a1a2), [screenshot](docs/postgres-data-text.png), public GitHub history |

Optional work completed: Redis `PING`, `EXPLAIN ANALYZE` index proof, a database healthcheck with a load-balancer note. Not attempted: multi-stage Dockerfile and the optional Stage 6 AI rematch. Neither is required by the seven boxes.

## Install Docker (if not present)

1. Install WSL2 in an **elevated** PowerShell: `wsl --install`
2. Reboot when prompted.
3. Install Docker Desktop: `winget install --id Docker.DockerDesktop --accept-source-agreements --accept-package-agreements`
4. Start Docker Desktop, accept the license, and confirm `docker --version` and `docker compose version` work.

## Commit trail

Previous history: A1 `hello server` → `Stage 7: AI vs me`, then A2 `Stage 0: create SQLite database` → `Extras: SQL indexes and migration notes`. A3: `BE-04 Stage 0: Postgres repository and init SQL` → `BE-04 Stage 1: swap storage via env and Docker compose` → `BE-04 Stage 2: docs, persistence proof, EXPLAIN script` → `BE-04 Stage 3: verify live stack and record results` → `BE-04 Stage 4: tighten secrets and document CRUD contract` → `BE-04 Stage 5: clean-clone verification and PDF audit` → `BE-04 Reorg: move A3 into W3 A3 folder`. The old in-memory and SQLite snapshots are kept in archived sibling folders locally and are gitignored.
