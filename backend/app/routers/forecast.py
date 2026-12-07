"""Dashboard, model serving and scheduled refresh endpoints."""
import logging
import os
from contextlib import contextmanager
from secrets import compare_digest

from fastapi import APIRouter, Header, HTTPException, Query, Request
from requests.exceptions import RequestException
from httpx import HTTPError
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session, select

from app.database import get_engine
from app.models import City
from app.schemas.forecast import ForecastResponse, InternalUpdateResponse
from ml.src.features import CITY_LIST
from app.services.weather import forecast, refresh_daily_weather

router = APIRouter()
logger = logging.getLogger(__name__)


@contextmanager
def transaction():
    try:
        with Session(get_engine()) as session, session.begin():
            yield session
    except (SQLAlchemyError, RequestException, HTTPError, ValueError, OSError) as exc:
        logger.exception("Weather service operation failed")
        raise HTTPException(503, "Unable to access weather data or save predictions") from exc


def canonical_name(name: str) -> str:
    normalized = name.strip().casefold()
    for city in CITY_LIST:
        if city.casefold() == normalized:
            return city
    raise HTTPException(404, "Unsupported city")


def find_city(session: Session, name: str) -> City:
    city = session.exec(select(City).where(City.name == name)).first()
    if city is None:
        raise ValueError("Supported city has not been seeded")
    return city


@router.get("/forecast", response_model=ForecastResponse)
def get_forecast(request: Request, city: str = Query(..., min_length=1), days: int = Query(3, ge=1, le=3)):
    name = canonical_name(city)
    with transaction() as session:
        provider = getattr(request.app.state, "get_recent_weather", None)
        return forecast(session, find_city(session, name), days, provider)


@router.post("/internal/update", response_model=InternalUpdateResponse)
def trigger_scheduled_update(request: Request, x_scheduler_secret: str | None = Header(default=None)):
    expected = os.getenv("SCHEDULER_SECRET")
    if not expected or not x_scheduler_secret or not compare_digest(x_scheduler_secret.encode(), expected.encode()):
        raise HTTPException(401, "Invalid or missing X-Scheduler-Secret header")
    updated = []
    with transaction() as session:
        for name in CITY_LIST:
            city = find_city(session, name)
            refresh_daily_weather(session, city)
            forecast(session, city, 3)
            updated.append(city.name)
    return InternalUpdateResponse(status="ok", updated_cities=updated, message="Daily weather and forecasts saved.")
