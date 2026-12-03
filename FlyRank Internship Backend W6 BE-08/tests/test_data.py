from src import db, seed
from src.report_data import get_report_data


def test_seed_is_safe_to_run_twice():
    assert seed.seed(200) == 200
    assert seed.seed(200) == 200
    assert db.order_count() == 200


def test_report_data_has_four_sections():
    data = get_report_data(days=7)

    assert set(data) == {
        "generated_at",
        "days",
        "range",
        "totals",
        "top_products",
        "per_day",
        "orders",
    }
    assert data["totals"]["orders"] == 200
    assert data["totals"]["revenue"] > 0
    assert len(data["top_products"]) == 5
    assert len(data["per_day"]) == 7
    assert len(data["orders"]) == 200


def test_top_products_are_ranked_and_never_exceed_total():
    data = get_report_data(days=7)
    revenues = [row["revenue"] for row in data["top_products"]]

    assert revenues == sorted(revenues, reverse=True)
    assert sum(revenues) <= data["totals"]["revenue"]


def test_daily_trend_fills_missing_days():
    data = get_report_data(days=30)

    assert len(data["per_day"]) == 30
    assert data["per_day"][0]["day"] < data["per_day"][-1]["day"]
    assert all(row["orders"] >= 0 for row in data["per_day"])
