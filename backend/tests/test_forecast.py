"""Unit tests for the Week 1 dummy forecast API and JSON contract."""

from fastapi.testclient import TestClient

from app.main import app
from app.services.ml_service import classify_weather_condition

client = TestClient(app)


def test_health_check() -> None:
    with TestClient(app) as test_client:
        resp = test_client.get("/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["model_loaded"] is True


def test_forecast_default_days_and_contract() -> None:
    resp = client.get("/forecast", params={"city": "Jakarta"})
    assert resp.status_code == 200
    data = resp.json()

    assert set(data.keys()) == {"location", "forecast", "model_info"}
    assert data["location"] == {
        "city": "Jakarta",
        "latitude": -6.2088,
        "longitude": 106.8456,
    }
    assert len(data["forecast"]) == 3
    assert set(data["model_info"].keys()) == {"name", "version"}

    expected_item_keys = {
        "date",
        "temperature",
        "rain_probability",
        "precipitation_mm",
        "humidity",
        "wind_speed",
        "weather_condition",
    }
    valid_conditions = {"Heavy Rain", "Rainy", "Cloudy", "Clear"}
    for item in data["forecast"]:
        assert set(item.keys()) == expected_item_keys
        assert 0.0 <= item["rain_probability"] <= 1.0
        assert item["precipitation_mm"] >= 0.0
        assert 0 <= item["humidity"] <= 100
        assert item["wind_speed"] >= 0.0
        assert item["weather_condition"] in valid_conditions


def test_forecast_case_insensitive_cities_and_custom_days() -> None:
    for city_input, expected_name in [
        ("jakarta", "Jakarta"),
        ("BANDUNG", "Bandung"),
        ("Surabaya", "Surabaya"),
        ("mEdAn", "Medan"),
        ("makassar", "Makassar"),
    ]:
        resp = client.get("/forecast", params={"city": city_input, "days": 2})
        assert resp.status_code == 200
        body = resp.json()
        assert body["location"]["city"] == expected_name
        assert len(body["forecast"]) == 2


def test_forecast_invalid_city_returns_404() -> None:
    resp = client.get("/forecast", params={"city": "Tokyo", "days": 3})
    assert resp.status_code == 404


def test_forecast_invalid_days_returns_422() -> None:
    for bad_days in (0, 4, -1):
        resp = client.get("/forecast", params={"city": "Jakarta", "days": bad_days})
        assert resp.status_code == 422


def test_weather_condition_rules() -> None:
    assert classify_weather_condition(0.75, 25.0) == "Heavy Rain"
    assert classify_weather_condition(0.50, 20.0) == "Heavy Rain"
    assert classify_weather_condition(0.65, 6.4) == "Rainy"
    assert classify_weather_condition(0.35, 0.0) == "Cloudy"
    assert classify_weather_condition(0.24, 0.0) == "Clear"


def test_internal_update_auth(monkeypatch) -> None:
    monkeypatch.delenv("SCHEDULER_SECRET", raising=False)
    assert client.post("/internal/update", headers={"X-Scheduler-Secret": "dev-secret"}).status_code == 401
    monkeypatch.setenv("SCHEDULER_SECRET", "test-only")
    unauthorized = client.post("/internal/update")
    assert unauthorized.status_code == 401

    wrong_secret = client.post("/internal/update", headers={"X-Scheduler-Secret": "wrong"})
    assert wrong_secret.status_code == 401

    authorized = client.post("/internal/update", headers={"X-Scheduler-Secret": "test-only"})
    assert authorized.status_code == 200
    body = authorized.json()
    assert body["status"] == "ok"
    assert len(body["updated_cities"]) == 5
