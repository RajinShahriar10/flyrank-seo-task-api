from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request, Response, Security
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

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
    description=(
        "Supabase Auth with protected FastAPI routes. "
        "Use the Authorize button in Swagger UI to paste a Bearer JWT."
    ),
    version="1.0.0",
    lifespan=lifespan,
    swagger_ui_parameters={"persistAuthorization": True},
    openapi_tags=[
        {"name": "Meta", "description": "Health and discovery endpoints."},
        {"name": "Auth", "description": "Sign up, log in and log out with Supabase."},
        {"name": "Public", "description": "Open to everyone, no token required."},
        {
            "name": "Protected",
            "description": "Require Authorization: Bearer <access_token>.",
        },
    ],
)

# Registers the bearer security scheme in OpenAPI, powering /docs Authorize.
security = HTTPBearer(auto_error=False)


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException):
    """Return the assignment's flat {"error": "..."} shape."""
    detail = exc.detail
    if isinstance(detail, dict) and "error" in detail:
        content = detail
    else:
        content = {"error": str(detail)}
    return JSONResponse(status_code=exc.status_code, content=content, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=400,
        content={"error": "email and password are required"},
    )


class Credentials(BaseModel):
    email: str | None = None
    password: str | None = None


def require_supabase():
    if supabase is None:
        raise HTTPException(
            status_code=503,
            detail={"error": "Supabase is not configured"},
        )
    return supabase


def to_dict(value):
    """Normalize Supabase's Pydantic models and plain dicts to JSON-ready data."""
    if value is None:
        return None
    if isinstance(value, dict):
        return value
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if hasattr(value, "dict"):
        return value.dict()
    return str(value)


def clean_credentials(payload: Credentials) -> tuple[str, str]:
    email = (payload.email or "").strip()
    password = payload.password or ""
    if not email or not password:
        raise HTTPException(
            status_code=400,
            detail={"error": "email and password are required"},
        )
    return email, password


def extract_bearer_token(request: Request) -> str:
    """Read Authorization: Bearer <token>, with the required 401 error shape."""
    header = request.headers.get("Authorization")
    if not header:
        raise HTTPException(status_code=401, detail={"error": "Access token required"})
    parts = header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
        raise HTTPException(status_code=401, detail={"error": "Access token required"})
    return parts[1]


def verify_token(token: str) -> dict:
    """Ask Supabase to validate the JWT, then return safe profile fields."""
    client = require_supabase()
    try:
        response = client.auth.get_user(token)
    except Exception:
        raise HTTPException(
            status_code=401, detail={"error": "Invalid or expired token"}
        )
    user = getattr(response, "user", None)
    if user is None and isinstance(response, dict):
        user = response.get("user")
    if user is None:
        raise HTTPException(
            status_code=401, detail={"error": "Invalid or expired token"}
        )
    data = to_dict(user)
    return {
        "id": data.get("id"),
        "email": data.get("email"),
        "created_at": data.get("created_at"),
    }


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Security(security),
) -> dict:
    """Reusable FastAPI dependency: every protected route depends on this."""
    token = credentials.credentials if credentials else extract_bearer_token(request)
    return verify_token(token)


@app.get("/", tags=["Meta"], summary="Describe this API")
def root():
    return {"name": "Auth API", "docs": "/docs"}


@app.get("/health", tags=["Meta"], summary="Health check")
def health():
    return {"status": "ok"}


@app.post("/auth/signup", tags=["Auth"], summary="Create a Supabase user", status_code=201)
def signup(payload: Credentials):
    email, password = clean_credentials(payload)
    client = require_supabase()
    try:
        response = client.auth.sign_up({"email": email, "password": password})
    except Exception as exc:
        # Forward Supabase's own message so test failures are actionable.
        # Typical cases: invalid email domain (400) and free-tier email rate
        # limit (429). Never echo request bodies or credentials.
        status = getattr(exc, "status", None)
        if not isinstance(status, int) or not 400 <= status < 500:
            status = 400
        message = str(exc) or "Could not create account"
        raise HTTPException(status_code=status, detail={"error": message})
    user = getattr(response, "user", None)
    if user is None and isinstance(response, dict):
        user = response.get("user")
    return {"user": to_dict(user)}


@app.post("/auth/login", tags=["Auth"], summary="Log in and receive a JWT")
def login(payload: Credentials):
    email, password = clean_credentials(payload)
    client = require_supabase()
    try:
        response = client.auth.sign_in_with_password(
            {"email": email, "password": password}
        )
    except Exception:
        raise HTTPException(
            status_code=401, detail={"error": "Invalid login credentials"}
        )
    session = getattr(response, "session", None)
    access_token = getattr(session, "access_token", None)
    refresh_token = getattr(session, "refresh_token", None)
    if not access_token:
        raise HTTPException(
            status_code=401, detail={"error": "Invalid login credentials"}
        )
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": to_dict(getattr(response, "user", None)),
    }


@app.get("/public/info", tags=["Public"], summary="Public information")
def public_info():
    return {"message": "Welcome stranger! This info is public."}


@app.get("/protected/profile", tags=["Protected"], summary="Private user profile")
def profile(current_user: dict = Depends(get_current_user)):
    return current_user


@app.get("/protected/dashboard", tags=["Protected"], summary="Second protected route")
def dashboard(current_user: dict = Depends(get_current_user)):
    return {
        "message": f"Welcome, {current_user['email']}",
        "user_id": current_user["id"],
    }


@app.post(
    "/auth/logout",
    tags=["Auth"],
    summary="Revoke the current session",
    status_code=204,
)
def logout(request: Request, current_user: dict = Depends(get_current_user)):
    token = extract_bearer_token(request)
    client = require_supabase()
    try:
        client.auth.admin.sign_out(token, "global")
    except Exception:
        raise HTTPException(
            status_code=401, detail={"error": "Invalid or expired token"}
        )
    return Response(status_code=204)
