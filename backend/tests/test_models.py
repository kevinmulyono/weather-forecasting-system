"""ORM persistence and constraints using disposable SQLite, never Supabase."""

from datetime import date, datetime, timedelta, timezone

import pytest
from pydantic import ValidationError
from sqlalchemy import event
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateTable
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select


@pytest.fixture
def models():
    from app.models import City, Prediction, WeatherDaily

    return City, WeatherDaily, Prediction


@pytest.fixture
def session(models):
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest.fixture
def city(models, session):
    City, _, _ = models
    city = City(
        name="Jakarta", latitude=-6.2088, longitude=106.8456, timezone="Asia/Jakarta"
    )
    session.add(city)
    session.commit()
    session.refresh(city)
    return city


@pytest.fixture
def weather_values(city):
    return {
        "city_id": city.id,
        "date": date(2026, 12, 3),
        "temperature_2m_mean": 27.9,
        "temperature_2m_max": 31.4,
        "temperature_2m_min": 25.5,
        "precipitation_sum": 5.3,
        "relative_humidity_2m_mean": 84.0,
        "wind_speed_10m_max": 8.1,
        "surface_pressure_mean": 1010.6,
        "source": "open_meteo_forecast",
    }


@pytest.fixture
def prediction_values(city):
    return {
        "city_id": city.id,
        "origin_date": date(2026, 12, 3),
        "target_date": date(2026, 12, 4),
        "horizon": 1,
        "model_name": "WeatherML",
        "model_version": "1.0",
        "temperature": 28.1,
        "rain_probability": 0.65,
        "precipitation_mm": 6.4,
        "humidity": 82,
        "wind_speed": 11.2,
        "weather_condition": "Rainy",
    }


def test_orm_round_trip_and_relationships(models, session, city, weather_values, prediction_values):
    _, WeatherDaily, Prediction = models
    weather = WeatherDaily(**weather_values)
    prediction = Prediction(**prediction_values)
    session.add_all([weather, prediction])
    session.commit()
    session.expire_all()

    assert weather.city.name == "Jakarta"
    assert prediction.city.id == city.id
    assert city.weather_history[0].temperature_2m_mean == 27.9
    assert city.predictions[0].target_date == date(2026, 12, 4)
    assert prediction.model_version == "1.0"


def test_timestamp_defaults_are_utc_without_changing_local_dates(
    models, weather_values, prediction_values
):
    _, WeatherDaily, Prediction = models
    before = datetime.now(timezone.utc)
    weather = WeatherDaily(**weather_values)
    prediction = Prediction(
        **{**prediction_values, "origin_date": date(2026, 12, 31),
           "target_date": date(2027, 1, 1)}
    )
    after = datetime.now(timezone.utc)

    assert before <= weather.fetched_at <= after
    assert before <= prediction.generated_at <= after
    assert weather.fetched_at.utcoffset() == timedelta(0)
    assert prediction.generated_at.utcoffset() == timedelta(0)
    assert prediction.target_date == date(2027, 1, 1)


def test_duplicate_city_is_rejected(models, session, city):
    City, _, _ = models
    session.add(City(
        name="Jakarta", latitude=-6.2088, longitude=106.8456, timezone="Asia/Jakarta"
    ))
    with pytest.raises(IntegrityError):
        session.commit()


@pytest.mark.parametrize("kind", ["weather", "prediction"])
def test_duplicate_history_identity_is_rejected(
    models, session, weather_values, prediction_values, kind
):
    _, WeatherDaily, Prediction = models
    model, values = (
        (WeatherDaily, weather_values) if kind == "weather" else (Prediction, prediction_values)
    )
    session.add(model(**values))
    session.commit()
    session.add(model(**values))
    with pytest.raises(IntegrityError):
        session.commit()


def test_different_origins_horizons_and_versions_preserve_predictions(
    models, session, prediction_values
):
    _, _, Prediction = models
    alternatives = [
        {},
        {"horizon": 2, "target_date": date(2026, 12, 5)},
        {"origin_date": date(2026, 12, 2), "horizon": 2},
        {"model_version": "2.0"},
        {"model_name": "DifferentModel"},
    ]
    for changes in alternatives:
        session.add(Prediction(**{**prediction_values, **changes}))
    session.commit()

    assert len(session.exec(select(Prediction)).all()) == 5


@pytest.mark.parametrize("kind", ["weather", "prediction"])
def test_history_requires_existing_city(models, session, weather_values, prediction_values, kind):
    _, WeatherDaily, Prediction = models
    model, values = (
        (WeatherDaily, weather_values) if kind == "weather" else (Prediction, prediction_values)
    )
    session.add(model(**{**values, "city_id": 9999}))
    with pytest.raises(IntegrityError):
        session.commit()


@pytest.mark.parametrize("kind", ["weather", "prediction"])
def test_deleting_city_does_not_delete_history(
    models, session, city, weather_values, prediction_values, kind
):
    City, WeatherDaily, Prediction = models
    model, values = (
        (WeatherDaily, weather_values) if kind == "weather" else (Prediction, prediction_values)
    )
    session.add(model(**values))
    session.commit()
    # Load children too: ORM must not null foreign keys or cascade-delete them.
    assert len(city.weather_history if kind == "weather" else city.predictions) == 1
    session.delete(city)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()

    assert session.get(City, city.id) is not None
    assert len(session.exec(select(model)).all()) == 1


@pytest.mark.parametrize("changes", [
    {"latitude": -91}, {"latitude": 91},
    {"longitude": -181}, {"longitude": 181},
])
def test_city_coordinates_are_bounded(models, session, changes):
    City, _, _ = models
    session.add(City(**{
        "name": "Bandung", "latitude": -6.9175, "longitude": 107.6191,
        "timezone": "Asia/Jakarta", **changes,
    }))
    with pytest.raises(IntegrityError):
        session.commit()


@pytest.mark.parametrize("changes", [
    {"relative_humidity_2m_mean": -1}, {"relative_humidity_2m_mean": 101},
    {"precipitation_sum": -0.1}, {"wind_speed_10m_max": -0.1},
    {"surface_pressure_mean": 0},
    {"temperature_2m_mean": 40}, {"temperature_2m_min": 30},
    {"temperature_2m_max": None},
])
def test_invalid_daily_weather_is_rejected(models, session, weather_values, changes):
    _, WeatherDaily, _ = models
    session.add(WeatherDaily(**{**weather_values, **changes}))
    with pytest.raises(IntegrityError):
        session.commit()


@pytest.mark.parametrize("changes", [
    {"rain_probability": -0.01}, {"rain_probability": 1.01},
    {"precipitation_mm": -0.1}, {"humidity": -1}, {"humidity": 101},
    {"wind_speed": -0.1}, {"horizon": 0}, {"horizon": 4},
    {"weather_condition": "Sunny"}, {"temperature": None},
])
def test_invalid_prediction_is_rejected(models, session, prediction_values, changes):
    _, _, Prediction = models
    session.add(Prediction(**{**prediction_values, **changes}))
    with pytest.raises(IntegrityError):
        session.commit()


@pytest.mark.parametrize("condition", ["Heavy Rain", "Rainy", "Cloudy", "Clear"])
def test_four_weather_conditions_can_be_persisted(
    models, session, prediction_values, condition
):
    _, _, Prediction = models
    prediction = Prediction(**{**prediction_values, "weather_condition": condition})
    session.add(prediction)
    session.commit()

    assert session.exec(select(Prediction)).one().weather_condition == condition


def test_prediction_validation_checks_exact_horizon(models, prediction_values):
    _, _, Prediction = models
    assert Prediction.model_validate(prediction_values).target_date == date(2026, 12, 4)
    with pytest.raises(ValidationError):
        Prediction.model_validate({**prediction_values, "target_date": date(2026, 12, 6)})


def test_postgresql_has_exact_date_horizon_constraint(models):
    _, _, Prediction = models
    pg_sql = str(CreateTable(Prediction.__table__).compile(dialect=postgresql.dialect()))
    sqlite_sql = str(CreateTable(Prediction.__table__).compile(dialect=sqlite.dialect()))

    assert "CHECK (target_date = origin_date + horizon)" in pg_sql
    assert "target_date = origin_date + horizon" not in sqlite_sql
    assert "TIMESTAMP WITH TIME ZONE" in pg_sql
