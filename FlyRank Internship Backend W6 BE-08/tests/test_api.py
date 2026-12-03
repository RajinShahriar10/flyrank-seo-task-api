from types import SimpleNamespace

from fastapi.testclient import TestClient

from src import db, paths
from src.functions import generate_report, save_weekly_step, weekly_report
from src.main import app


def test_health():
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_download_and_lookup(fake_pdf):
    with TestClient(app) as client:
        created = client.post("/reports", json={"days": 7})
        assert created.status_code == 201
        payload = created.json()
        assert payload["status"] == "done"
        assert payload["file"] == f"/reports/{payload['id']}/file"

        record = client.get(f"/reports/{payload['id']}")
        assert record.status_code == 200
        assert record.json()["path"].endswith(".pdf")

        download = client.get(payload["file"])
        assert download.status_code == 200
        assert download.headers["content-type"] == "application/pdf"
        assert download.content.startswith(b"%PDF-")


def test_two_rapid_posts_make_one_report(fake_pdf):
    with TestClient(app) as client:
        first = client.post("/reports", json={"days": 7})
        second = client.post("/reports", json={"days": 7})

    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    assert len(list(paths.REPORTS_DIR.glob("*.pdf"))) == 1


def test_force_makes_a_fresh_report(fake_pdf):
    with TestClient(app) as client:
        first = client.post("/reports", json={"days": 7})
        forced = client.post("/reports", json={"days": 7, "force": True})

    assert forced.status_code == 201
    assert forced.json()["id"] != first.json()["id"]
    assert len(list(paths.REPORTS_DIR.glob("*.pdf"))) == 2


def test_unknown_report_and_file_are_404(fake_pdf):
    with TestClient(app) as client:
        assert client.get("/reports/nope").status_code == 404
        assert client.get("/reports/nope/file").status_code == 404


def test_days_out_of_range_is_422(fake_pdf):
    with TestClient(app) as client:
        assert client.post("/reports", json={"days": 0}).status_code == 422
        assert client.post("/reports", json={"days": 91}).status_code == 422


def test_async_returns_202_and_one_pending_row(fake_pdf, monkeypatch):
    sent = []

    async def fake_send(event):
        sent.append(event)
        return ["fake-event-id"]

    monkeypatch.setattr("src.main.inngest_client", SimpleNamespace(send=fake_send))

    with TestClient(app) as client:
        first = client.post("/reports", json={"days": 14, "async": True})
        assert first.status_code == 202
        assert first.json()["status"] == "pending"
        assert sent[0].name == "report/generate"

        second = client.post("/reports", json={"days": 14, "async": True})
        assert second.status_code == 200
        assert second.json()["id"] == first.json()["id"]

        # Simulate the worker finishing, then the download becomes available.
        report_id = first.json()["id"]
        filename = "queued-report.pdf"
        (paths.REPORTS_DIR / filename).write_bytes(b"%PDF-1.4\n% queued\n")
        db.complete_report(report_id, filename, "2026-12-03T04:00:00+00:00")

        download = client.get(f"/reports/{report_id}/file")
        assert download.status_code == 200
        assert download.content.startswith(b"%PDF-")


def test_async_function_and_cron_config():
    assert generate_report._opts.idempotency == "event.data.id"
    assert generate_report._opts.concurrency[0].limit == 1
    assert weekly_report._triggers[0].cron == "0 8 * * 1"


def test_weekly_save_creates_a_report_row(fake_pdf):
    report = save_weekly_step(
        "weekly-2026-11-30",
        "weekly.pdf",
        "2026-12-03",
        "weekly:2026-11-30",
        "2026-12-03T08:00:00+00:00",
    )

    assert report["status"] == "done"
    assert report["path"] == "weekly.pdf"
    assert db.get_report_by_slot("weekly:2026-11-30")["id"] == "weekly-2026-11-30"
