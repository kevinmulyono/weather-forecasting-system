"""Read-only city, daily summary, and historical comparison endpoints."""

from collections.abc import Generator
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, select

from app.database import get_session
from app.models import City, Prediction, WeatherDaily
from app.schemas.weather import CitiesResponse, CityInfo, HistoryPoint, TodaySummary, WeatherResponse

router = APIRouter(tags=["Weather"])


def read_session() -> Generator[Session, None, None]:
    """Keep acquisition and query failures out of public error details."""
    try:
        yield from get_session()
    except (SQLAlchemyError, ValueError):
        raise HTTPException(503, "Database cuaca sementara tidak tersedia.") from None


def _location(city: City) -> CityInfo:
    return CityInfo(
        city=city.name,
        latitude=city.latitude,
        longitude=city.longitude,
        timezone=city.timezone,
    )


@router.get("/cities", response_model=CitiesResponse)
def get_cities(session: Session = Depends(read_session)) -> CitiesResponse:
    """List stored cities; an unseeded database returns an empty list."""
    cities = session.exec(select(City).order_by(City.id)).all()
    return CitiesResponse(cities=[_location(city) for city in cities])


@router.get("/weather/{city}", response_model=WeatherResponse)
def get_weather(city: str, session: Session = Depends(read_session)) -> WeatherResponse:
    """Read today's daily summary and the previous 14 local dates."""
    location = session.exec(
        select(City).where(func.lower(City.name) == city.strip().lower())
    ).one_or_none()
    if location is None:
        raise HTTPException(404, "Kota tidak ditemukan di database.")

    try:
        today = datetime.now(ZoneInfo(location.timezone)).date()
    except (ZoneInfoNotFoundError, ValueError):
        raise HTTPException(503, "Timezone kota tidak valid.") from None

    daily = session.exec(
        select(WeatherDaily).where(
            WeatherDaily.city_id == location.id,
            WeatherDaily.date.between(today - timedelta(days=14), today),
        ).order_by(WeatherDaily.date.desc()).limit(1)
    ).first()
    if daily is None:
        raise HTTPException(503, "Data cuaca terbaru belum tersedia.")

    start = today - timedelta(days=14)
    weather_rows = session.exec(
        select(WeatherDaily).where(
            WeatherDaily.city_id == location.id,
            WeatherDaily.date >= start,
            WeatherDaily.date < daily.date,
        )
    ).all()
    predictions = session.exec(
        select(Prediction).where(
            Prediction.city_id == location.id,
            Prediction.horizon == 1,
            Prediction.target_date >= start,
            Prediction.target_date < daily.date,
        ).order_by(Prediction.generated_at.desc(), Prediction.id.desc())
    ).all()

    actual_by_date = {row.date: row for row in weather_rows}
    predicted_by_date = {}
    for prediction in predictions:
        predicted_by_date.setdefault(prediction.target_date, prediction)

    history = []
    for day in sorted(actual_by_date.keys() | predicted_by_date.keys()):
        actual = actual_by_date.get(day)
        predicted = predicted_by_date.get(day)
        history.append(HistoryPoint(
            date=day,
            actual_temperature=actual.temperature_2m_mean if actual else None,
            predicted_temperature=predicted.temperature if predicted else None,
            actual_precipitation_mm=actual.precipitation_sum if actual else None,
            predicted_precipitation_mm=predicted.precipitation_mm if predicted else None,
            humidity=actual.relative_humidity_2m_mean if actual else None,
        ))

    return WeatherResponse(
        location=_location(location),
        today=TodaySummary(
            date=daily.date,
            temperature_mean=daily.temperature_2m_mean,
            temperature_max=daily.temperature_2m_max,
            temperature_min=daily.temperature_2m_min,
            precipitation_mm=daily.precipitation_sum,
            humidity=daily.relative_humidity_2m_mean,
            wind_speed=daily.wind_speed_10m_max,
            surface_pressure=daily.surface_pressure_mean,
        ),
        recent_history=history,
    )
