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

The full browser flow was also verified: **Authorize** → paste JWT → `GET /protected/profile` → **Try it out** → **Execute** returned `200` with the user's id, email and created date.

![Swagger UI Try it out response returning 200](docs/swagger-auth-executed.png)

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

**13 passed** locally with a fake Supabase client: signup/login validation, provider error forwarding, public access, missing/malformed tokens, valid/tampered tokens, the second protected route, logout revocation, and the OpenAPI bearer scheme. This keeps unit tests offline; the real Supabase round trip is recorded below.

## Live Supabase proof

Run with `.env` filled and `python run.py`. Supabase Email provider was enabled, **Confirm email** was off, and **Allow new users to sign up** was on. JWTs are redacted below; the full token was never written to the repository. Repeated `date`, `server` and `content-type` headers are omitted after the first call.

### Signup — `201`

```bash
curl -i -X POST http://localhost:3000/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"email":"be03.live.1796089139@gmail.com","password":"password123"}'
```

```http
HTTP/1.1 201 Created
date: Tue, 01 Dec 2026 01:38:59 GMT
server: uvicorn
content-length: 1299
content-type: application/json

{"user":{"id":"6cbd5e46-1dd5-4de9-820d-989256706bbc","email":"be03.live.1796089139@gmail.com","email_confirmed_at":"2026-12-01T01:39:00.327880Z","confirmed_at":"2026-12-01T01:39:00.327880Z","last_sign_in_at":"2026-12-01T01:39:00.336813Z","created_at":"2026-12-01T01:39:00.297736Z","role":"authenticated","app_metadata":{"provider":"email","providers":["email"]},"...":"..."}}
```

### Login — `200`

```bash
curl -i -X POST http://localhost:3000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"be03.live.1796089139@gmail.com","password":"password123"}'
```

```http
HTTP/1.1 200 OK

{"access_token":"<REDACTED_JWT>","refresh_token":"<REDACTED_REFRESH_TOKEN>","token_type":"bearer","user":{"id":"6cbd5e46-1dd5-4de9-820d-989256706bbc","email":"be03.live.1796089139@gmail.com","email_confirmed_at":"2026-12-01T01:39:00.327880Z","...":"..."}}
```

### Public route — `200`

```bash
curl -i http://localhost:3000/public/info
```

```http
HTTP/1.1 200 OK

{"message":"Welcome stranger! This info is public."}
```

### Protected profile without a token — `401`

```bash
curl -i http://localhost:3000/protected/profile
```

```http
HTTP/1.1 401 Unauthorized

{"error":"Access token required"}
```

### Protected profile with the JWT — `200`

```bash
curl -i http://localhost:3000/protected/profile \
  -H "Authorization: Bearer <REDACTED_JWT>"
```

```http
HTTP/1.1 200 OK

{"id":"6cbd5e46-1dd5-4de9-820d-989256706bbc","email":"be03.live.1796089139@gmail.com","created_at":"2026-12-01T01:39:00.297736Z"}
```

Changing one character in the JWT returned:

```http
HTTP/1.1 401 Unauthorized

{"error":"Invalid or expired token"}
```

### Second protected route — `200`

```bash
curl -i http://localhost:3000/protected/dashboard \
  -H "Authorization: Bearer <REDACTED_JWT>"
```

```http
HTTP/1.1 200 OK

{"message":"Welcome, be03.live.1796089139@gmail.com","user_id":"6cbd5e46-1dd5-4de9-820d-989256706bbc"}
```

### Logout — `204`

```bash
curl -i -X POST http://localhost:3000/auth/logout \
  -H "Authorization: Bearer <REDACTED_JWT>"
```

```http
HTTP/1.1 204 No Content
date: Tue, 01 Dec 2026 01:39:15 GMT
server: uvicorn
```

The body was empty, as required for `204`. Reusing that same token on `/protected/profile` after logout returned `401 {"error":"Invalid or expired token"}` because the global sign-out revoked the Supabase session. This is the optional "real logout test" from the PDF.

### Validation cases

```http
POST /auth/signup {"email":"..."}
HTTP/1.1 400 Bad Request
{"error":"email and password are required"}

POST /auth/login {"email":"...","password":"wrong-password"}
HTTP/1.1 401 Unauthorized
{"error":"Invalid login credentials"}
```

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
| Live Supabase `curl -i` transcript pasted above | ✅ `201/200/401/204/400` recorded on 1 Dec 2026 |
| Fresh clone starts with copied `.env.example` and no committed secrets | ✅ `/health` `200`, `/docs` `200`, `HTTPBearer` in OpenAPI, no `.env` tracked |
| Full flow works via `curl -i` **and** Swagger Authorize + Try it out | ✅ transcript above and executed Swagger response screenshot |
| Supabase URL/key never appear in git history | ✅ searched every commit with the live values; zero matches |

## PDF audit — `W4 - Auth - Login & protect.pdf`

| PDF “Done means” item | Evidence | Status |
| --- | --- | --- |
| Full flow via `curl -i`: signup → login → protected success → tampered token `401` | Live transcript above | ✅ |
| Full flow via Swagger UI Authorize + Try it out | `docs/swagger-auth-executed.png` shows `200` with user JSON | ✅ |
| Public repo, `.env` never in history, one honest commit per stage | Stage 0–6 commits plus proof/doc commits; `git log`; history secret scan | ✅ |
| Server starts locally with one documented command and connects to Supabase | `python run.py`; startup logs connection | ✅ |
| `.env` gitignored, `.env.example` committed, no keys in history | Root and folder `.gitignore`; clean-clone scan | ✅ |
| Signup/login talk to Supabase; login returns access token | `201`/`200` live calls above | ✅ |
| Profile extracts and verifies bearer token via Supabase | `get_current_user` → `verify_token` → `get_user(token)` | ✅ |
| `201/200/204/400/401` with JSON errors | Live transcript and 13 passing tests | ✅ |
| Reusable dependency applied to more than one protected route | `profile`, `dashboard`, `logout` | ✅ |
| Swagger `/docs` lock icon and end-to-end Bearer auth | OpenAPI `HTTPBearer`; both screenshots | ✅ |
| Public repo with ≥6 commits and comprehensive README | This README plus commit trail | ✅ |

Optional PDF extras: the **real logout test** is documented above (reused token → `401`). The 403 case, refresh-token endpoint, login rate-limit, and Stage 7 AI rematch were not attempted and are not claimed.

## Commit trail

`BE-03 Stage 0: setup server and supabase client` → `Stage 1: signup and login routes working` → `Stage 2: public route and unverified protected route` → `Stage 3: profile route token verification` → `Stage 4: auth middleware and logout endpoint` → `Stage 5: Swagger UI documentation with bearer auth` → `Stage 6: publish to GitHub and write README` → `BE-03 Live proof: surface Supabase auth errors` → `BE-03 Live proof: record Supabase auth round trip` → `BE-03 Docs: record clean-clone verification` → `BE-03 PDF audit: verify W4 checklist and Swagger flow`.

The optional Stage 7 AI rematch was not attempted.
