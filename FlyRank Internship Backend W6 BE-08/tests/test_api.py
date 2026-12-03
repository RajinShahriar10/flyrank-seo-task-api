from fastapi.testclient import TestClient

from src import paths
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
