# Auth — Login & Protect (BE-03)

Python/FastAPI API using Supabase Auth for sign up, log in, log out and bearer-token-protected routes.

## Run locally

```cmd
copy .env.example .env
python -m pip install -r requirements.txt
python run.py
```

Fill `SUPABASE_URL` and `SUPABASE_KEY` in `.env` from your Supabase project's **Project Settings → API**. `PORT` defaults to `3000`.

Open http://localhost:3000/docs for Swagger UI. The **Authorize** padlock accepts a Bearer JWT; protected routes carry the lock icon.

![Swagger UI showing the auth routes and bearer authorization](docs/swagger-auth.png)
