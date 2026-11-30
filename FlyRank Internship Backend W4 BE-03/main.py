from contextlib import asynccontextmanager

from fastapi import FastAPI

from auth_client import supabase


@asynccontextmanager
async def lifespan(app: FastAPI):
    if supabase is not None:
        print("Server running and connected to Supabase")
    else:
        print(
            "Server started without Supabase credentials "
            "- set SUPABASE_URL and SUPABASE_KEY in .env"
        )
    yield


app = FastAPI(
    title="Auth API",
    description="Supabase Auth with protected FastAPI routes.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/", tags=["Meta"], summary="Describe this API")
def root():
    return {"name": "Auth API", "docs": "/docs"}


@app.get("/health", tags=["Meta"], summary="Health check")
def health():
    return {"status": "ok"}
