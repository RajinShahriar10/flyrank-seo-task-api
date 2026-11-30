from conftest import VALID_TOKEN


def auth_header(token=VALID_TOKEN):
    return {"Authorization": f"Bearer {token}"}


def test_public_info_needs_no_auth(api):
    client, _ = api
    response = client.get("/public/info")
    assert response.status_code == 200
    assert response.json() == {"message": "Welcome stranger! This info is public."}


def test_protected_profile_without_header(api):
    client, _ = api
    response = client.get("/protected/profile")
    assert response.status_code == 401
    assert response.json() == {"error": "Access token required"}


def test_protected_profile_with_malformed_header(api):
    client, _ = api
    response = client.get("/protected/profile", headers={"Authorization": VALID_TOKEN})
    assert response.status_code == 401
    assert response.json() == {"error": "Access token required"}


def test_signup_missing_fields(api):
    client, _ = api
    response = client.post("/auth/signup", json={"email": "a@example.com"})
    assert response.status_code == 400
    assert response.json() == {"error": "email and password are required"}


def test_signup_success(api):
    client, _ = api
    response = client.post(
        "/auth/signup", json={"email": "new@example.com", "password": "password123"}
    )
    assert response.status_code == 201
    assert response.json()["user"]["email"] == "new@example.com"


def test_signup_forwards_supabase_error(api):
    client, _ = api
    response = client.post(
        "/auth/signup",
        json={"email": "rate-limit@example.com", "password": "password123"},
    )
    assert response.status_code == 429
    assert response.json() == {"error": "email rate limit exceeded"}


def test_login_wrong_password(api):
    client, _ = api
    response = client.post(
        "/auth/login", json={"email": "test@example.com", "password": "wrong"}
    )
    assert response.status_code == 401
    assert response.json() == {"error": "Invalid login credentials"}


def test_login_success_returns_jwt(api):
    client, _ = api
    response = client.post(
        "/auth/login", json={"email": "test@example.com", "password": "password123"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["access_token"] == VALID_TOKEN
    assert body["refresh_token"] == "refresh.token.value"


def test_profile_with_valid_token(api):
    client, _ = api
    response = client.get("/protected/profile", headers=auth_header())
    assert response.status_code == 200
    assert response.json() == {
        "id": "user-1",
        "email": "test@example.com",
        "created_at": "2026-01-01T00:00:00Z",
    }


def test_profile_with_tampered_token(api):
    client, _ = api
    response = client.get("/protected/profile", headers=auth_header(VALID_TOKEN + "x"))
    assert response.status_code == 401
    assert response.json() == {"error": "Invalid or expired token"}


def test_dashboard_uses_same_dependency(api):
    client, _ = api
    denied = client.get("/protected/dashboard")
    assert denied.status_code == 401
    allowed = client.get("/protected/dashboard", headers=auth_header())
    assert allowed.status_code == 200
    assert allowed.json()["user_id"] == "user-1"


def test_logout_revokes_token_and_returns_204(api):
    client, auth = api
    response = client.post("/auth/logout", headers=auth_header())
    assert response.status_code == 204
    assert response.content == b""
    assert auth.signed_out_tokens == [(VALID_TOKEN, "global")]


def test_openapi_registers_bearer_scheme(api):
    client, _ = api
    schema = client.get("/openapi.json").json()
    assert "HTTPBearer" in schema["components"]["securitySchemes"]
