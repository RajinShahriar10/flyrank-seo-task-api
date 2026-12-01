from fastapi.testclient import TestClient

from src.main import app

client = TestClient(app)

VALID = {
    "title": "Sapiens: A Brief History of Humankind",
    "description": "A sweeping history of how Homo sapiens came to dominate the planet.",
    "price_gbp": 14.99,
    "rating_text": "Five",
}


def test_valid_stub_returns_exact_schema() -> None:
    response = client.post("/enrich", json=VALID)
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"category", "one_line_summary", "quality_flags", "confidence"}
    assert body["category"] in {
        "fiction", "non_fiction", "children", "business", "technology", "other"
    }
    assert isinstance(body["quality_flags"], list)
    assert 0.0 <= body["confidence"] <= 1.0


def test_missing_title_is_400_and_names_field() -> None:
    payload = dict(VALID)
    payload.pop("title")
    response = client.post("/enrich", json=payload)
    assert response.status_code == 400
    assert "title" in response.json()["error"]


def test_wrong_description_type_is_400_and_names_field() -> None:
    payload = dict(VALID)
    payload["description"] = 123
    response = client.post("/enrich", json=payload)
    assert response.status_code == 400
    assert "description" in response.json()["error"]


def test_nonpositive_price_is_400_and_names_field() -> None:
    payload = dict(VALID)
    payload["price_gbp"] = 0
    response = client.post("/enrich", json=payload)
    assert response.status_code == 400
    assert "price_gbp" in response.json()["error"]


def test_unknown_extra_field_is_rejected_before_model() -> None:
    payload = dict(VALID)
    payload["surprise"] = "never reach the model"
    response = client.post("/enrich", json=payload)
    assert response.status_code == 400
    assert "surprise" in response.json()["error"]
