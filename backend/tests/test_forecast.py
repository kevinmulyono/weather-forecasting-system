"""Forecast API contract, model parity and scheduler persistence tests."""

from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from ml.src.inference import classify_weather_condition, predict
from sqlmodel import SQLModel, Session, create_engine, select
from app.models import City, Prediction, WeatherDaily
from app.routers import forecast as routes
from ml.src.features import CITY_META
from sqlalchemy.pool import StaticPool

from app import main
from app.main import app

client = TestClient(app)

@pytest.fixture(autouse=True)
def database(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        session.add_all([City(name=name, **meta) for name, meta in CITY_META.items()])
        session.commit()
    monkeypatch.setattr(routes, "get_engine", lambda: engine)
    yield engine
    engine.dispose()


@pytest.fixture
def history_provider(monkeypatch):
    path = Path(__file__).resolve().parents[2] / "ml/data/processed/weather_clean_5cities.csv"
    data = pd.read_csv(path)
    def recent(city):
        return data.loc[data["city"] == city].sort_values("date").tail(14)
    monkeypatch.setattr(app.state, "get_recent_weather", recent, raising=False)
    return recent


@pytest.mark.parametrize("city", ["Jakarta", "Bandung", "Surabaya", "Medan", "Makassar"])
@pytest.mark.parametrize("days", [1, 2, 3])
def test_forecast_matches_model(history_provider, city, days):
    response = client.get("/forecast", params={"city": city, "days": days})
    assert response.status_code == 200
    assert response.json() == predict(history_provider(city), city=city, days=days)


def test_missing_weather_provider():
    assert client.get("/forecast", params={"city": "Jakarta"}).status_code == 503


def test_cities_returns_supported_locations():
    response = client.get("/cities")
    assert response.status_code == 200
    assert response.json()["cities"] == [
        {"city": name, **CITY_META[name]} for name in sorted(CITY_META)
    ]


def test_weather_returns_503_without_history():
    assert client.get("/weather/Makassar").status_code == 503


@pytest.mark.parametrize("days_ago", [0, 1])
def test_weather_returns_latest_summary_with_its_observation_date(database, days_ago):
    day = datetime.now(ZoneInfo("Asia/Makassar")).date() - timedelta(days=days_ago)
    with Session(database) as session:
        city = session.exec(select(City).where(City.name == "Makassar")).one()
        session.add(WeatherDaily(city_id=city.id, date=day, temperature_2m_mean=28,
                                 temperature_2m_min=24, temperature_2m_max=31,
                                 precipitation_sum=2, relative_humidity_2m_mean=80,
                                 wind_speed_10m_max=10, surface_pressure_mean=1008,
                                 source="Open-Meteo"))
        session.commit()
    response = client.get("/weather/Makassar")
    assert response.status_code == 200
    assert response.json()["today"]["date"] == day.isoformat()
    assert response.json()["today"]["temperature_mean"] == 28


def test_health_check(monkeypatch) -> None:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    monkeypatch.setattr(main, "get_engine", lambda: engine)
    with TestClient(app) as test_client:
        resp = test_client.get("/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["database"] == "connected"
        assert body["model_loaded"] is True


def test_forecast_default_days_and_contract(history_provider) -> None:
    resp = client.get("/forecast", params={"city": "Jakarta"})
    assert resp.status_code == 200
    data = resp.json()
    assert data == predict(history_provider("Jakarta"), city="Jakarta", days=3)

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


def test_forecast_case_insensitive_cities_and_custom_days(history_provider) -> None:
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


def test_internal_update_auth(monkeypatch, history_provider, database) -> None:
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

    assert client.post("/internal/update", headers={"X-Scheduler-Secret": "test-only"}).status_code == 200
    with Session(database) as session:
        assert len(session.exec(select(Prediction)).all()) == 15
