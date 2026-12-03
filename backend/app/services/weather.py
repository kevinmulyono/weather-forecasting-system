"""Read daily weather, serve the trained forecast model and persist its predictions."""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from ml.src.features import RAW_WEATHER_COLS
from ml.src.inference import predict
from app.schemas.forecast import ForecastResponse
from sqlmodel import Session, select

from app.models import City, Prediction, WeatherDaily


def location(city: City):
    return dict(city=city.name, latitude=city.latitude, longitude=city.longitude,
                timezone=city.timezone)


def get_recent_weather(session: Session, city: City):
    today = datetime.now(ZoneInfo(city.timezone)).date()
    query = select(WeatherDaily).where(
        WeatherDaily.city_id == city.id,
        WeatherDaily.date.between(today - timedelta(days=14), today),
    ).order_by(WeatherDaily.date.desc()).limit(14)
    rows = session.exec(query).all()
    return [row.model_dump(include={"date", *RAW_WEATHER_COLS}) for row in reversed(rows)]


def forecast(session: Session, city: City, days: int, provider=None) -> ForecastResponse:
    history = provider(city.name) if provider is not None else get_recent_weather(session, city)
    if history is None or len(history) < 14:
        raise ValueError("Insufficient recent weather history")
    result = ForecastResponse.model_validate(predict(history, city=city.name, days=days))
    keys = ["city_id", "origin_date", "horizon", "model_name", "model_version"]
    generated = datetime.now(timezone.utc)
    rows = []
    for horizon, item in enumerate(result.forecast, 1):
        target = date.fromisoformat(item.date)
        rows.append(dict(item.model_dump(exclude={"date"}), city_id=city.id,
                         origin_date=target - timedelta(days=horizon), target_date=target,
                         horizon=horizon, generated_at=generated, model_name=result.model_info.name,
                         model_version=result.model_info.version))
    sqlite = session.get_bind().dialect.name == "sqlite"
    stmt = (sqlite_insert if sqlite else pg_insert)(Prediction).values(rows)
    conflict = {"index_elements": keys} if sqlite else {"constraint": "uq_predictions_identity"}
    updates = {key: stmt.excluded[key] for key in rows[0] if key not in keys}
    session.execute(stmt.on_conflict_do_update(**conflict, set_=updates))
    return result


def dashboard(session: Session, city: City):
    today = datetime.now(ZoneInfo(city.timezone)).date()
    history = session.exec(select(WeatherDaily).where(
        WeatherDaily.city_id == city.id,
        WeatherDaily.date.between(today - timedelta(days=14), today),
    ).order_by(WeatherDaily.date)).all()
    if not history or history[-1].date != today:
        raise HTTPException(503, "Today's daily summary is not available yet")
    current = history[-1]
    predictions = session.exec(select(Prediction).where(
        Prediction.city_id == city.id, Prediction.horizon == 1,
        Prediction.target_date.between(history[0].date, current.date),
    ).order_by(Prediction.generated_at)).all()
    by_day = {p.target_date: p for p in predictions}
    points = []
    for row in history[:-1]:
        p = by_day.get(row.date)
        points.append(dict(date=row.date, actual_temperature=row.temperature_2m_mean,
                           actual_precipitation_mm=row.precipitation_sum, humidity=row.relative_humidity_2m_mean,
                           predicted_temperature=p.temperature if p else None,
                           predicted_precipitation_mm=p.precipitation_mm if p else None))
    return dict(location=location(city), recent_history=points, today=dict(
        date=current.date, temperature_mean=current.temperature_2m_mean,
        temperature_max=current.temperature_2m_max, temperature_min=current.temperature_2m_min,
        precipitation_mm=current.precipitation_sum, humidity=current.relative_humidity_2m_mean,
        wind_speed=current.wind_speed_10m_max, surface_pressure=current.surface_pressure_mean))
