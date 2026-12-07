"""Authenticated refresh integration with real storage/model and mocked HTTP."""

from datetime import date, timedelta
import socket

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.main import app
from app.models import City, Prediction, WeatherDaily
from app.routers import forecast as routes
from app.services import open_meteo, weather
from ml.src.features import CITY_META
from test_open_meteo import FixedDatetime, daily_payload

HEADERS = {"X-Scheduler-Secret": "test-only"}


@pytest.fixture
def update_env(monkeypatch):
    def forbidden(*_args, **_kwargs):
        pytest.fail("Internal update tests must not access remote services")

    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(psycopg, "connect", forbidden)
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        session.add_all([City(name=name, **meta) for name, meta in CITY_META.items()])
        session.commit()
    monkeypatch.setattr(routes, "get_engine", lambda: engine)
    monkeypatch.setattr(open_meteo, "datetime", FixedDatetime)
    monkeypatch.setattr(weather, "datetime", FixedDatetime)
    monkeypatch.setenv("SCHEDULER_SECRET", "test-only")

    state = {"failure": None, "rain": None}
    calls = []

    def handler(request):
        calls.append(request)
        zone = request.url.params["timezone"]
        payload = daily_payload(zone)
        if state["rain"] is not None:
            payload["daily"]["precipitation_sum"] = [state["rain"]] * 15
        # Makassar is last: previous cities have already written uncommitted data.
        if zone == "Asia/Makassar":
            if state["failure"] == "status":
                return httpx.Response(500, json={"reason": "private-upstream-detail"})
            if state["failure"] == "timeout":
                raise httpx.ReadTimeout("private-upstream-detail", request=request)
            if state["failure"] == "invalid":
                payload["daily"]["surface_pressure_mean"][-1] = None
        return httpx.Response(200, json=payload)

    with httpx.Client(transport=httpx.MockTransport(handler)) as upstream:
        monkeypatch.setattr(open_meteo.httpx, "get", upstream.get)
        yield engine, TestClient(app), state, calls
    engine.dispose()


def snapshot(engine):
    with Session(engine) as session:
        return (
            [row.model_dump() for row in session.exec(
                select(WeatherDaily).order_by(WeatherDaily.id)
            ).all()],
            [row.model_dump() for row in session.exec(
                select(Prediction).order_by(Prediction.id)
            ).all()],
        )


def test_internal_update_refreshes_all_cities_before_predicting(update_env, monkeypatch):
    engine, client, _, calls = update_env

    def stale_history(_name):
        pytest.fail("Internal update must predict from freshly stored weather")

    monkeypatch.setattr(app.state, "get_recent_weather", stale_history, raising=False)
    response = client.post("/internal/update", headers=HEADERS)

    assert response.status_code == 200, response.text
    assert response.json()["updated_cities"] == list(CITY_META)
    assert response.json()["status"] == "ok"
    assert len(calls) == 5
    assert [request.url.params["latitude"] for request in calls] == [
        str(meta["latitude"]) for meta in CITY_META.values()
    ]
    with Session(engine) as session:
        cities = session.exec(select(City)).all()
        assert len(session.exec(select(WeatherDaily)).all()) == 75
        assert len(session.exec(select(Prediction)).all()) == 15
        for city in cities:
            today = date(2026, 12, 8) if city.name == "Makassar" else date(2026, 12, 7)
            records = session.exec(
                select(WeatherDaily).where(WeatherDaily.city_id == city.id)
                .order_by(WeatherDaily.date)
            ).all()
            predictions = session.exec(
                select(Prediction).where(Prediction.city_id == city.id)
                .order_by(Prediction.horizon)
            ).all()
            assert [row.date for row in records] == [
                today - timedelta(days=14 - i) for i in range(15)
            ]
            assert all(row.source == "open_meteo_forecast" for row in records)
            assert all(row.origin_date == today for row in predictions)
            assert [row.target_date for row in predictions] == [
                today + timedelta(days=horizon) for horizon in (1, 2, 3)
            ]


def test_repeated_endpoint_refresh_upserts_weather_and_predictions(update_env):
    engine, client, state, _ = update_env
    assert client.post("/internal/update", headers=HEADERS).status_code == 200
    before = snapshot(engine)
    state["rain"] = 6.5

    response = client.post("/internal/update", headers=HEADERS)

    assert response.status_code == 200, response.text
    after = snapshot(engine)
    assert len(after[0]) == 75
    assert len(after[1]) == 15
    assert [row["id"] for row in after[0]] == [row["id"] for row in before[0]]
    assert [row["id"] for row in after[1]] == [row["id"] for row in before[1]]
    assert all(row["precipitation_sum"] == 6.5 for row in after[0])


@pytest.mark.parametrize("failure", ["invalid", "status", "timeout", "inference"])
def test_final_city_failure_rolls_back_weather_and_predictions(update_env, monkeypatch, failure):
    engine, client, state, calls = update_env
    assert client.post("/internal/update", headers=HEADERS).status_code == 200
    before = snapshot(engine)
    calls.clear()
    state["rain"] = 99
    state["failure"] = failure
    if failure == "inference":
        predict = weather.predict

        def failing_predict(history, *, city, days):
            if city == "Makassar":
                raise ValueError("private-inference-detail")
            return predict(history, city=city, days=days)

        monkeypatch.setattr(weather, "predict", failing_predict)

    response = client.post("/internal/update", headers=HEADERS)

    assert response.status_code == 503, response.text
    assert "private-" not in response.text
    assert len(calls) == 5
    assert snapshot(engine) == before


def test_failure_on_first_refresh_leaves_database_empty(update_env):
    engine, client, state, calls = update_env
    state["failure"] = "invalid"

    response = client.post("/internal/update", headers=HEADERS)

    assert response.status_code == 503
    assert len(calls) == 5
    assert snapshot(engine) == ([], [])


def test_unauthorized_update_never_fetches_or_writes(update_env, monkeypatch):
    engine, client, _, calls = update_env
    for headers in ({}, {"X-Scheduler-Secret": "wrong"}):
        assert client.post("/internal/update", headers=headers).status_code == 401
    monkeypatch.delenv("SCHEDULER_SECRET")
    assert client.post("/internal/update", headers=HEADERS).status_code == 401
    assert calls == []
    assert snapshot(engine) == ([], [])
