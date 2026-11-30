"""A fake Supabase client keeps the unit tests offline and deterministic."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import main

VALID_TOKEN = "valid.jwt.token"


class FakeUser:
    def __init__(self, user_id="user-1", email="test@example.com"):
        self.id = user_id
        self.email = email
        self.created_at = "2026-01-01T00:00:00Z"

    def model_dump(self, mode="json"):
        return {
            "id": self.id,
            "email": self.email,
            "created_at": self.created_at,
        }


class FakeSession:
    access_token = VALID_TOKEN
    refresh_token = "refresh.token.value"


class FakeAuthResponse:
    def __init__(self, user, session=None):
        self.user = user
        self.session = session


class FakeUserResponse:
    def __init__(self, user):
        self.user = user


class FakeAuth:
    def __init__(self):
        self.signed_out_tokens = []
        self.admin = SimpleNamespace(sign_out=self.sign_out)

    def sign_up(self, payload):
        if payload["email"].startswith("rate-limit@"):
            error = RuntimeError("email rate limit exceeded")
            error.status = 429
            raise error
        return FakeAuthResponse(FakeUser(email=payload["email"]))

    def sign_in_with_password(self, payload):
        if payload["password"] != "password123":
            raise RuntimeError("invalid credentials")
        return FakeAuthResponse(FakeUser(email=payload["email"]), FakeSession())

    def get_user(self, token):
        if token != VALID_TOKEN:
            raise RuntimeError("invalid token")
        return FakeUserResponse(FakeUser())

    def sign_out(self, token, scope="global"):
        self.signed_out_tokens.append((token, scope))


@pytest.fixture
def api(monkeypatch):
    auth = FakeAuth()
    monkeypatch.setattr(main, "supabase", SimpleNamespace(auth=auth))
    with TestClient(main.app) as test_client:
        yield test_client, auth
