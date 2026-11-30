# Auth — Login & Protect (BE-03)

**FlyRank Backend AI Engineering · Week 4** — a FastAPI service that delegates identity to Supabase Auth. It signs users up, logs them in, verifies their JWT on protected routes, logs them out, and documents the locked doors in Swagger UI.

## The trust triangle

```text
Client ──(email/password)──> Supabase Auth ──(JWT)──> Client
Client ──(Authorization: Bearer <JWT>)──> FastAPI ──(get_user(token))──> Supabase Auth
```

The API never stores passwords and never signs its own tokens. Supabase is the Identity Provider; this server only verifies the JWT it receives.

## Run locally

```cmd
cd "FlyRank Internship Backend W4 BE-03"
copy .env.example .env
python -m pip install -r requirements.txt
python run.py
```

Fill `.env` with values from your Supabase dashboard (**Project Settings → API**):

| Key | Example | Purpose |
| --- | --- | --- |
| `SUPABASE_URL` | `https://abcdefgh.supabase.co` | Project URL |
| `SUPABASE_KEY` | `eyJ...` | Anon/public key |
| `PORT` | `3000` | Local port used by `run.py` |

`.env` is gitignored at both the repository root and inside this folder; `.env.example` is committed. No key is hardcoded in Python.

Open http://localhost:3000/docs. The **Authorize** padlock accepts the access token from `POST /auth/login`.

![Swagger UI showing the auth routes and bearer authorization](docs/swagger-auth.png)

## API reference

| Method | Path | Auth | Success | Errors |
| --- | --- | --- | --- | --- |
| `GET` | `/` | none | `200` discovery JSON | — |
| `GET` | `/health` | none | `200 {"status":"ok"}` | — |
| `GET` | `/public/info` | none | `200 {"message":"Welcome stranger! This info is public."}` | — |
| `POST` | `/auth/signup` | none | `201 {"user":{...}}` | `400` missing fields / invalid account, `429` provider rate limit |
| `POST` | `/auth/login` | none | `200 {"access_token":...,"refresh_token":...}` | `400` missing fields, `401` bad credentials |
| `POST` | `/auth/logout` | Bearer JWT | `204` empty body | `401` missing/invalid token |
| `GET` | `/protected/profile` | Bearer JWT | `200 {id,email,created_at}` | `401` missing/invalid token |
| `GET` | `/protected/dashboard` | Bearer JWT | `200` welcome JSON | `401` missing/invalid token |

All errors use the flat shape `{"error": "..."}`.

## curl examples

```bash
# 1. Sign up
curl -i -X POST http://localhost:3000/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"password123"}'

# 2. Log in — copy access_token from the response
curl -i -X POST http://localhost:3000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"password123"}'

# 3. Public route (no header)
curl -i http://localhost:3000/public/info

# 4. Protected route without a token -> 401
curl -i http://localhost:3000/protected/profile

# 5. Protected route with a token -> 200
curl -i http://localhost:3000/protected/profile \
  -H "Authorization: Bearer PASTE_ACCESS_TOKEN_HERE"

# 6. Logout -> 204
curl -i -X POST http://localhost:3000/auth/logout \
  -H "Authorization: Bearer PASTE_ACCESS_TOKEN_HERE"
```

## How the guard works

`main.py` defines one reusable dependency:

```python
def get_current_user(request, credentials=Security(HTTPBearer(auto_error=False))):
    token = credentials.credentials if credentials else extract_bearer_token(request)
    return verify_token(token)
```

- `extract_bearer_token` rejects a missing or malformed header with `401 {"error":"Access token required"}`.
- `verify_token` calls `supabase.auth.get_user(token)`; any exception or missing user becomes `401 {"error":"Invalid or expired token"}`.
- `profile`, `dashboard` and `logout` all depend on `get_current_user`, so route bodies only run after verification.
- `logout` calls `supabase.auth.admin.sign_out(token, "global")` — the SDK's token-aware sign-out path — and returns an empty `204`.

Using `Security(HTTPBearer(...))` registers the `HTTPBearer` scheme in OpenAPI, which is why Swagger shows the padlock and lets you authorize once for every protected route.

## Tests

```cmd
python -m pytest -q
```

**13 passed** locally with a fake Supabase client: signup/login validation, provider error forwarding, public access, missing/malformed tokens, valid/tampered tokens, the second protected route, logout revocation, and the OpenAPI bearer scheme. This keeps unit tests offline; the live Supabase round trip is done with the curl commands below after `.env` is filled.

## Requirements checklist

| Requirement | Status |
| --- | --- |
| Server starts on localhost with one documented command (`python run.py`) | ✅ |
| `.env` used and gitignored; `.env.example` committed | ✅ |
| `POST /auth/signup` and `POST /auth/login` call Supabase Auth | ✅ |
| `GET /protected/profile` extracts and verifies the bearer token | ✅ |
| `201` signup, `200` login/read, `204` logout, `400` missing input, `401` bad/missing/expired token | ✅ |
| Auth check extracted into a reusable dependency | ✅ |
| Swagger UI at `/docs` with working Bearer Authorization | ✅ |
| Public GitHub repo, ≥6 clean commits, comprehensive README | ✅ |
| Live Supabase `curl -i` transcript pasted below | Pending `.env` values |

## Commit trail

`BE-03 Stage 0: setup server and supabase client` → `Stage 1: signup and login routes working` → `Stage 2: public route and unverified protected route` → `Stage 3: profile route token verification` → `Stage 4: auth middleware and logout endpoint` → `Stage 5: Swagger UI documentation with bearer auth` → `Stage 6: publish to GitHub and write README`.

The optional Stage 7 AI rematch was not attempted.
