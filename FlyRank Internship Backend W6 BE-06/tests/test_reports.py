import asyncio

import pytest
from fastapi.testclient import TestClient

from src import store
from src.functions import build_report
from src.main import app


@pytest.fixture(autouse=True)
def clean_store():
    store.reset()
    yield
    store.reset()


class FakeSender:
    def __init__(self) -> None:
        self.events = []

    async def __call__(self, event):
        self.events.append(event)
        return ["evt_test"]


def test_post_returns_202_with_pending_report(monkeypatch):
    sender = FakeSender()
    monkeypatch.setattr("src.main.inngest_client.send", sender)

    response = TestClient(app).post("/reports", json={"topic": "cats"})

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "pending"
    assert body["id"]
    assert sender.events[0].name == "report/requested"
    assert sender.events[0].data == {"id": body["id"], "topic": "cats"}


def test_status_flips_from_pending_to_done(monkeypatch):
    sender = FakeSender()
    monkeypatch.setattr("src.main.inngest_client.send", sender)
    client = TestClient(app)

    report_id = client.post("/reports", json={"topic": "cats"}).json()["id"]

    pending = client.get(f"/reports/{report_id}")
    assert pending.status_code == 200
    assert pending.json()["status"] == "pending"

    store.mark_done(report_id, {"title": "Cats", "summary": "A report."})

    done = client.get(f"/reports/{report_id}")
    assert done.status_code == 200
    assert done.json()["status"] == "done"
    assert done.json()["result"]["title"] == "Cats"


def test_unknown_report_is_404():
    response = TestClient(app).get("/reports/does-not-exist")
    assert response.status_code == 404


def test_build_report_uses_ai_once_even_if_run_twice(monkeypatch):
    store.create_report("report-1", "cats")
    calls = []

    def fake_generate(topic):
        calls.append(topic)
        return {"title": "Cats", "summary": "A report.", "key_points": ["one"]}

    monkeypatch.setattr("src.functions.generate_report", fake_generate)

    first = asyncio.run(build_report("report-1", "cats"))
    second = asyncio.run(build_report("report-1", "cats"))

    assert first["status"] == "done"
    assert second["result"]["title"] == "Cats"
    assert calls == ["cats"]
