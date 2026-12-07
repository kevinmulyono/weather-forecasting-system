"""Read daily weather, serve the trained forecast model and persist its predictions."""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from ml.src.features import RAW_WEATHER_COLS
from ml.src.inference import predict
from app.schemas.forecast import ForecastResponse
from sqlmodel import Session, select

from app.models import City, Prediction, WeatherDaily
from app.services.open_meteo import fetch_daily_weather


def refresh_daily_weather(session: Session, city: City) -> int:
    """Validate and upsert daily weather; the caller owns commit and rollback."""
    if city.id is None:
        raise ValueError("City must have a stored ID before refreshing weather.")
    history = fetch_daily_weather(city)
    fetched_at = datetime.now(timezone.utc)
    rows = [
        dict(row, city_id=city.id, source="open_meteo_forecast", fetched_at=fetched_at)
        for row in history
    ]
    sqlite = session.get_bind().dialect.name == "sqlite"
    stmt = (sqlite_insert if sqlite else pg_insert)(WeatherDaily).values(rows)
    conflict = (
        {"index_elements": ["city_id", "date"]}
        if sqlite else {"constraint": "uq_weather_daily_city_date"}
    )
    updates = {
        key: stmt.excluded[key]
        for key in [*RAW_WEATHER_COLS, "source", "fetched_at"]
    }
    session.scalars(
        stmt.on_conflict_do_update(**conflict, set_=updates).returning(WeatherDaily),
        execution_options={"populate_existing": True},
    ).all()
    return len(rows)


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
