"""Read-only database endpoint tests, isolated from Supabase and Open-Meteo."""

from datetime import date, datetime, timedelta, timezone
import socket

import psycopg
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app import database, main
from app.models import City, Prediction, WeatherDaily

NOW = datetime(2026, 12, 4, 16, 30, tzinfo=timezone.utc)


class FixedDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW.astimezone(tz) if tz else NOW.replace(tzinfo=None)


@pytest.fixture
def db(monkeypatch):
    def forbidden(*_args, **_kwargs):
        pytest.fail("Database endpoints must not make remote requests")

    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(psycopg, "connect", forbidden)
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    SQLModel.metadata.create_all(engine)
    monkeypatch.setattr(database, "get_engine", lambda: engine)
    monkeypatch.setattr(main, "get_engine", lambda: engine)
    monkeypatch.setattr(main, "load_model", lambda: None)
    with Session(engine) as session:
        yield engine, session
    engine.dispose()


@pytest.fixture
def client(db):
    with TestClient(main.app) as client:
        try:
            yield client
        finally:
            db[1].close()


@pytest.fixture
def fixed_time(monkeypatch):
    from app.routers import weather

    monkeypatch.setattr(weather, "datetime", FixedDatetime)


@pytest.fixture
def cities(db):
    _, session = db
    rows = [
        City(name="Jakarta", latitude=-6.2088, longitude=106.8456, timezone="Asia/Jakarta"),
        City(name="Makassar", latitude=-5.1477, longitude=119.4327, timezone="Asia/Makassar"),
    ]
    session.add_all(rows)
    session.commit()
    for row in rows:
        session.refresh(row)
    return rows


def add_weather(session, city, day, temperature=27.9):
    row = WeatherDaily(
        city_id=city.id, date=day,
        temperature_2m_mean=temperature, temperature_2m_max=temperature + 3.5,
        temperature_2m_min=temperature - 2.4, precipitation_sum=5.3,
        relative_humidity_2m_mean=84, wind_speed_10m_max=8.1,
        surface_pressure_mean=1010.6, source="open_meteo_forecast",
    )
    session.add(row)
    session.commit()
    return row


def add_prediction(session, city, target, horizon=1, version="1.0",
                   temperature=28.0, generated_at=NOW, model_name="WeatherML"):
    row = Prediction(
        city_id=city.id, origin_date=target - timedelta(days=horizon),
        target_date=target, horizon=horizon, generated_at=generated_at,
        model_name=model_name, model_version=version, temperature=temperature,
        rain_probability=0.65, precipitation_mm=9.4, humidity=82,
        wind_speed=11.2, weather_condition="Rainy",
    )
    session.add(row)
    session.commit()
    return row


def test_cities_empty_returns_empty_list(client):
    response = client.get("/cities")

    assert response.status_code == 200
    assert response.json() == {"cities": []}


def test_cities_reads_database_and_hides_internal_fields(client, cities):
    response = client.get("/cities")

    assert response.status_code == 200
    assert response.json() == {"cities": [
        {"city": "Jakarta", "latitude": -6.2088, "longitude": 106.8456, "timezone": "Asia/Jakarta"},
        {"city": "Makassar", "latitude": -5.1477, "longitude": 119.4327, "timezone": "Asia/Makassar"},
    ]}


@pytest.mark.parametrize("name", ["Jakarta", "Tokyo", "%20%20"])
def test_unseeded_city_is_404(client, name):
    response = client.get(f"/weather/{name}")

    assert response.status_code == 404
    assert isinstance(response.json()["detail"], str)


def test_known_city_without_recent_data_is_503(client, cities, fixed_time, db):
    _, session = db
    add_weather(session, cities[0], date(2026, 11, 1))

    response = client.get("/weather/Jakarta")

    assert response.status_code == 503
    assert "detail" in response.json()


@pytest.mark.parametrize("name", ["Jakarta", "jakarta", "JAKARTA", "%20JaKaRtA%20"])
def test_today_exact_contract_and_case_insensitive_lookup(
    client, cities, fixed_time, db, name
):
    _, session = db
    add_weather(session, cities[0], date(2026, 12, 4))

    response = client.get(f"/weather/{name}")

    assert response.status_code == 200
    assert response.json() == {
        "location": {
            "city": "Jakarta", "latitude": -6.2088,
            "longitude": 106.8456, "timezone": "Asia/Jakarta",
        },
        "today": {
            "date": "2026-12-04", "temperature_mean": 27.9,
            "temperature_max": 31.4, "temperature_min": 25.5,
            "precipitation_mm": 5.3, "humidity": 84,
            "wind_speed": 8.1, "surface_pressure": 1010.6,
        },
        "recent_history": [],
    }


def test_makassar_uses_wita_date_not_wib(client, cities, fixed_time, db):
    _, session = db
    add_weather(session, cities[1], date(2026, 12, 4), temperature=26)
    add_weather(session, cities[1], date(2026, 12, 5), temperature=29)

    response = client.get("/weather/Makassar")

    assert response.status_code == 200
    assert response.json()["today"]["date"] == "2026-12-05"
    assert response.json()["today"]["temperature_mean"] == 29
    assert response.json()["location"]["timezone"] == "Asia/Makassar"


def test_history_window_order_nulls_and_city_isolation(client, cities, fixed_time, db):
    _, session = db
    jakarta, makassar = cities
    add_weather(session, jakarta, date(2026, 12, 4))
    for day in [date(2026, 12, 3), date(2026, 11, 19), date(2026, 11, 20), date(2026, 12, 5)]:
        add_weather(session, jakarta, day)
    add_weather(session, makassar, date(2026, 12, 2), temperature=40)
    add_prediction(session, jakarta, date(2026, 12, 1))
    add_prediction(session, jakarta, date(2026, 12, 3))
    add_prediction(session, jakarta, date(2026, 11, 19))
    add_prediction(session, jakarta, date(2026, 12, 4))
    add_prediction(session, jakarta, date(2026, 12, 5))
    add_prediction(session, makassar, date(2026, 12, 2), temperature=40)

    response = client.get("/weather/Jakarta")

    assert response.status_code == 200
    assert response.json()["recent_history"] == [
        {
            "date": "2026-11-20", "actual_temperature": 27.9,
            "predicted_temperature": None, "actual_precipitation_mm": 5.3,
            "predicted_precipitation_mm": None, "humidity": 84,
        },
        {
            "date": "2026-12-01", "actual_temperature": None,
            "predicted_temperature": 28.0, "actual_precipitation_mm": None,
            "predicted_precipitation_mm": 9.4, "humidity": None,
        },
        {
            "date": "2026-12-03", "actual_temperature": 27.9,
            "predicted_temperature": 28.0, "actual_precipitation_mm": 5.3,
            "predicted_precipitation_mm": 9.4, "humidity": 84,
        },
    ]


def test_history_chooses_latest_t1_prediction_with_stable_tie_break(
    client, cities, fixed_time, db
):
    _, session = db
    city = cities[0]
    target = date(2026, 12, 3)
    add_weather(session, city, date(2026, 12, 4))
    add_weather(session, city, target)
    add_prediction(session, city, target, version="1.0", temperature=25,
                   generated_at=NOW - timedelta(hours=1))
    add_prediction(session, city, target, version="2.0", temperature=28)
    add_prediction(session, city, target, model_name="OtherModel", temperature=29)
    add_prediction(session, city, target, horizon=2, temperature=35,
                   generated_at=NOW + timedelta(hours=1))

    response = client.get("/weather/Jakarta")

    assert response.status_code == 200
    assert response.json()["recent_history"][0]["predicted_temperature"] == 29


def test_invalid_stored_timezone_returns_503(client, cities, db):
    _, session = db
    cities[0].timezone = "Not/A_Timezone"
    session.add(cities[0])
    session.commit()

    assert client.get("/weather/Jakarta").status_code == 503


@pytest.mark.parametrize("path", ["/cities", "/weather/Jakarta"])
def test_database_query_failure_is_sanitized_503(client, cities, db, path):
    engine, _ = db
    SQLModel.metadata.drop_all(engine)

    response = client.get(path)

    assert response.status_code == 503
    detail = response.json()["detail"]
    assert "SELECT" not in detail
    assert "sqlite" not in detail.lower()


@pytest.mark.parametrize("path", ["/cities", "/weather/Jakarta"])
def test_database_configuration_failure_is_sanitized_503(client, monkeypatch, path):
    def invalid_engine():
        raise ValueError("private-password")

    monkeypatch.setattr(database, "get_engine", invalid_engine)
    response = client.get(path)

    assert response.status_code == 503
    assert "private-password" not in response.text


def test_get_endpoints_do_not_write_database(client, cities, fixed_time, db):
    engine, session = db
    add_weather(session, cities[0], date(2026, 12, 4))
    statements = []

    def record_statement(_connection, _cursor, statement, _parameters, _context, _many):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", record_statement)
    try:
        assert client.get("/cities").status_code == 200
        assert client.get("/weather/Jakarta").status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", record_statement)

    assert statements and all(sql.lstrip().upper().startswith("SELECT") for sql in statements)
    assert len(session.exec(select(City)).all()) == 2
    assert len(session.exec(select(WeatherDaily)).all()) == 1
    assert session.exec(select(Prediction)).all() == []


def test_city_input_is_not_executed_as_sql(client, cities):
    response = client.get("/weather/Jakarta'%20OR%201=1--")

    assert response.status_code == 404
    assert client.get("/cities").json()["cities"][0]["city"] == "Jakarta"


def test_new_routes_are_documented_in_openapi(client):
    paths = client.get("/openapi.json").json()["paths"]

    assert "/cities" in paths
    assert "/weather/{city}" in paths
    assert paths["/cities"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]


def test_missing_today_returns_yesterdays_summary_with_observation_date(client, cities, fixed_time, db):
    _, session = db
    add_weather(session, cities[1], date(2026, 12, 4))
    response = client.get("/weather/Makassar")
    assert response.status_code == 200
    assert response.json()["today"]["date"] == "2026-12-04"
