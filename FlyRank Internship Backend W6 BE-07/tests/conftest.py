import pytest


@pytest.fixture(autouse=True)
def stub_by_default(monkeypatch):
    """Most tests must never spend a model call."""
    monkeypatch.setenv("LLM_STUB", "1")
