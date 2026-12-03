import asyncio
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from src import store
from src.functions import alert_on_failure, build_report, heartbeat, make_report
from src.main import app
from src.outbox import write_outbox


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


def test_missing_topic_is_400_and_sends_no_event(monkeypatch):
    sender = FakeSender()
    monkeypatch.setattr("src.main.inngest_client.send", sender)
    client = TestClient(app)

    for body in ({}, {"topic": "   "}):
        response = client.post("/reports", json=body)
        assert response.status_code == 400

    assert client.post("/reports").status_code == 400
    assert sender.events == []
    assert store.list_reports() == []


def test_fail_topic_raises_for_the_worker_to_retry(monkeypatch):
    store.create_report("report-fail", "fail")
    calls = []
    monkeypatch.setattr(
        "src.functions.generate_report",
        lambda topic: calls.append(topic) or {},
    )

    with pytest.raises(RuntimeError, match="report oven"):
        asyncio.run(build_report("report-fail", "fail"))

    assert calls == []


def test_failure_handler_marks_failed_and_writes_an_alert(monkeypatch, tmp_path):
    alert_file = tmp_path / "alerts.jsonl"
    monkeypatch.setattr("src.alerts.ALERT_PATH", alert_file)
    store.create_report("report-broken", "fail")
    failure_event = {
        "event": {"data": {"id": "report-broken", "topic": "fail"}},
        "error": {"message": "The report oven is broken!"},
    }
    ctx = SimpleNamespace(event=SimpleNamespace(data=failure_event))

    asyncio.run(alert_on_failure(ctx))

    report = store.get_report("report-broken")
    assert report["status"] == "failed"
    assert "report oven" in report["error"]
    assert '"report_id": "report-broken"' in alert_file.read_text(encoding="utf-8")


def test_heartbeat_logs_pending_done_failed_counts():
    store.create_report("pending-1", "cats")
    store.create_report("done-1", "dogs")
    store.mark_done("done-1", {"title": "Dogs"})
    lines = []
    ctx = SimpleNamespace(logger=SimpleNamespace(info=lambda *args: lines.append(args)))

    result = asyncio.run(heartbeat._handler(ctx))

    assert result == {"pending": 1, "done": 1, "failed": 0}
    assert lines == [("heartbeat pending=%d done=%d failed=%d", 1, 1, 0)]


def test_make_report_is_idempotent_and_capped_at_two():
    assert make_report._opts.retries == 2
    assert make_report._opts.idempotency == "event.data.id"
    assert make_report._opts.concurrency[0].limit == 2


def test_outbox_writes_the_same_file_for_the_same_report(monkeypatch, tmp_path):
    monkeypatch.setattr("src.outbox.OUTBOX_DIR", tmp_path)
    result = {
        "title": "Cats",
        "summary": "A report.",
        "key_points": ["one", "two"],
        "model": "qwen2.5:3b",
    }

    first = write_outbox("report-1", "cats", result)
    second = write_outbox("report-1", "cats", result)

    assert first == second
    assert (tmp_path / "report-1.txt").read_text(encoding="utf-8").startswith(
        "report_id: report-1"
    )


def test_list_reports_returns_statuses():
    store.create_report("report-1", "cats")
    store.create_report("report-2", "dogs")
    store.mark_done("report-2", {"title": "Dogs"})

    response = TestClient(app).get("/reports")

    assert response.status_code == 200
    statuses = {item["id"]: item["status"] for item in response.json()["reports"]}
    assert statuses == {"report-1": "pending", "report-2": "done"}
