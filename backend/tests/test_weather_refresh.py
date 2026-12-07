"""Refresh real local storage through the real validator and mocked upstream HTTP."""

from datetime import date, timedelta
import socket
from types import SimpleNamespace

import httpx
import psycopg
import pytest
from sqlalchemy import event
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, SQLModel, create_engine, select

from app.models import City, WeatherDaily
from app.services import open_meteo, weather
from test_open_meteo import FIELDS, FixedDatetime, NOW, daily_payload


@pytest.fixture
def db(tmp_path, monkeypatch):
    def forbidden(*_args, **_kwargs):
        pytest.fail("Refresh tests must not use remote services")

    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(psycopg, "connect", forbidden)
    engine = create_engine(f"sqlite:///{(tmp_path / 'weather.db').as_posix()}")

    @event.listens_for(engine, "connect")
    def foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        city = City(
            name="Jakarta", latitude=-6.2088, longitude=106.8456, timezone="Asia/Jakarta"
        )
        session.add(city)
        session.commit()
        session.refresh(city)
        yield engine, session, city
    engine.dispose()


@pytest.fixture
def api(monkeypatch):
    payload = daily_payload()
    state = {"status": 200, "error": None}

    def handler(request):
        if state["error"]:
            raise state["error"]("Upstream failure", request=request)
        return httpx.Response(state["status"], json=payload)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        monkeypatch.setattr(open_meteo.httpx, "get", client.get)
        monkeypatch.setattr(open_meteo, "datetime", FixedDatetime)
        monkeypatch.setattr(weather, "datetime", FixedDatetime)
        yield payload, state


def stored(session):
    return session.exec(
        select(WeatherDaily).order_by(WeatherDaily.city_id, WeatherDaily.date)
    ).all()


def seed_weather(session, city_id, day):
    row = WeatherDaily(
        city_id=city_id, date=day, temperature_2m_mean=20,
        temperature_2m_max=25, temperature_2m_min=18, precipitation_sum=1,
        relative_humidity_2m_mean=70, wind_speed_10m_max=5,
        surface_pressure_mean=1000, source="previous_source",
        fetched_at=NOW - timedelta(days=1),
    )
    session.add(row)
    session.commit()
    return row


def test_refresh_inserts_complete_validated_batch_and_caller_commits(db, api):
    engine, session, city = db

    assert weather.refresh_daily_weather(session, city) == 15
    rows = stored(session)
    assert len(rows) == 15
    assert rows[0].date == date(2026, 11, 23)
    assert rows[-1].date == date(2026, 12, 7)
    assert all(row.city_id == city.id for row in rows)
    assert all(row.source == "open_meteo_forecast" for row in rows)
    # SQLite drops offsets; PostgreSQL timezone binding is checked separately.
    assert all(row.fetched_at == NOW.replace(tzinfo=None) for row in rows)
    for index, row in enumerate(rows):
        for field in FIELDS:
            assert getattr(row, field) == api[0]["daily"][field][index]
    assert session.in_transaction()
    session.commit()
    with Session(engine) as another:
        assert len(stored(another)) == 15


def test_refresh_updates_all_values_metadata_and_loaded_objects_without_duplicates(db, api):
    _, session, city = db
    previous = seed_weather(session, city.id, date(2026, 12, 7))
    identity = previous.id
    assert previous.source == "previous_source"

    weather.refresh_daily_weather(session, city)

    assert previous.id == identity
    assert previous.temperature_2m_mean == 28.4
    assert previous.source == "open_meteo_forecast"
    assert previous.fetched_at == NOW.replace(tzinfo=None)
    ids = [row.id for row in stored(session)]
    api[0]["daily"].update({
        "temperature_2m_mean": [23] * 15, "temperature_2m_max": [26] * 15,
        "temperature_2m_min": [21] * 15, "precipitation_sum": [2] * 15,
        "relative_humidity_2m_mean": [90] * 15, "wind_speed_10m_max": [12] * 15,
        "surface_pressure_mean": [999] * 15,
    })
    assert weather.refresh_daily_weather(session, city) == 15
    rows = stored(session)
    assert [row.id for row in rows] == ids
    assert previous.temperature_2m_mean == 23
    for row in rows:
        for field in FIELDS:
            assert getattr(row, field) == api[0]["daily"][field][0]


def test_refresh_preserves_other_city_and_outside_window(db, api):
    _, session, city = db
    other = City(name="Bandung", latitude=-6.9175, longitude=107.6191, timezone="Asia/Jakarta")
    session.add(other)
    session.commit()
    untouched = [
        seed_weather(session, city.id, date(2026, 11, 22)),
        seed_weather(session, city.id, date(2026, 12, 8)),
        seed_weather(session, other.id, date(2026, 12, 7)),
    ]
    for row in untouched:
        session.refresh(row)
    before = [row.model_dump() for row in untouched]

    weather.refresh_daily_weather(session, city)

    assert len(stored(session)) == 18
    for row in untouched:
        session.refresh(row)
    assert [row.model_dump() for row in untouched] == before


def test_caller_rollback_undoes_inserts_and_updates(db, api):
    engine, session, city = db
    previous = seed_weather(session, city.id, date(2026, 12, 7))
    identity = previous.id

    weather.refresh_daily_weather(session, city)
    assert previous.temperature_2m_mean == 28.4
    session.rollback()

    with Session(engine) as another:
        rows = stored(another)
        assert len(rows) == 1
        assert rows[0].id == identity
        assert rows[0].temperature_2m_mean == 20
        assert rows[0].source == "previous_source"


@pytest.mark.parametrize("problem", ["invalid-last-row", "status", "timeout"])
def test_invalid_or_failed_upstream_does_not_write_or_rollback_caller_work(db, api, problem):
    engine, session, city = db
    previous = seed_weather(session, city.id, date(2026, 12, 7))
    session.refresh(previous)
    before = previous.model_dump()
    # A provider failure must not roll back other work owned by the caller.
    city.name = "Jakarta Updated"
    session.flush()
    writes = []

    def capture(_connection, _cursor, statement, *_args):
        if statement.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE")):
            writes.append(statement)

    event.listen(engine, "before_cursor_execute", capture)
    payload, state = api
    expected = ValueError
    if problem == "invalid-last-row":
        payload["daily"]["surface_pressure_mean"][-1] = None
    elif problem == "status":
        state["status"] = 500
        expected = httpx.HTTPStatusError
    else:
        state["error"] = httpx.ReadTimeout
        expected = httpx.ReadTimeout

    with pytest.raises(expected):
        weather.refresh_daily_weather(session, city)

    assert writes == []
    assert stored(session)[0].model_dump() == before
    assert session.in_transaction()
    session.commit()
    with Session(engine) as another:
        assert another.get(City, city.id).name == "Jakarta Updated"


def test_city_without_id_is_rejected_before_fetch_or_insert(db, monkeypatch):
    _, session, _ = db

    def forbidden(*_args, **_kwargs):
        pytest.fail("Transient city must be rejected before fetching")

    monkeypatch.setattr(open_meteo.httpx, "get", forbidden)
    city = City(name="New", latitude=0, longitude=0, timezone="UTC")
    with pytest.raises(ValueError, match="city|City"):
        weather.refresh_daily_weather(session, city)
    assert stored(session) == []
    assert city.id is None


def test_database_failure_propagates_and_caller_can_rollback(db, api):
    engine, session, city = db

    def fail_write(_connection, _cursor, statement, *_args):
        if statement.lstrip().upper().startswith("INSERT INTO WEATHER_DAILY"):
            raise SQLAlchemyError("Simulated write failure")

    event.listen(engine, "before_cursor_execute", fail_write)
    with pytest.raises(SQLAlchemyError, match="write failure"):
        weather.refresh_daily_weather(session, city)
    assert session.in_transaction()
    session.rollback()
    assert stored(session) == []


def test_postgresql_upsert_uses_named_constraint_and_updates_only_mutable_fields(api):
    statements = []

    def scalars(statement, *, execution_options):
        statements.append(statement)
        assert execution_options["populate_existing"] is True
        return SimpleNamespace(all=lambda: [])

    session = SimpleNamespace(
        get_bind=lambda: SimpleNamespace(dialect=postgresql.dialect()),
        scalars=scalars,
    )
    city = City(id=7, name="Jakarta", latitude=-6.2088, longitude=106.8456, timezone="Asia/Jakarta")
    assert weather.refresh_daily_weather(session, city) == 15
    compiled = statements[0].compile(dialect=postgresql.dialect())
    sql = str(compiled)
    assert "ON CONFLICT ON CONSTRAINT uq_weather_daily_city_date DO UPDATE SET" in sql
    updates = sql.split("DO UPDATE SET ", 1)[1].split(" RETURNING ", 1)[0]
    for field in [*FIELDS, "source", "fetched_at"]:
        assert f"{field} = excluded.{field}" in updates
    for field in ["id", "city_id", "date"]:
        assert f"{field} =" not in updates
    assert "RETURNING weather_daily.id" in sql
    stamps = [value for key, value in compiled.params.items() if key.startswith("fetched_at_")]
    assert len(stamps) == 15
    assert all(stamp == NOW and stamp.utcoffset() == timedelta(0) for stamp in stamps)
