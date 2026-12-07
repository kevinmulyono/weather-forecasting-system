"""Fetch complete daily inputs without database or inference side effects."""

from datetime import date, datetime, timedelta
from math import isfinite
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

from app.models import City
from ml.src.features import RAW_WEATHER_COLS

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
DAILY_UNITS = {
    "time": "iso8601",
    "temperature_2m_mean": "°C",
    "temperature_2m_max": "°C",
    "temperature_2m_min": "°C",
    "precipitation_sum": "mm",
    "relative_humidity_2m_mean": "%",
    "wind_speed_10m_max": "km/h",
    "surface_pressure_mean": "hPa",
}


def _finite_number(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a finite number.")
    try:
        number = float(value)
    except OverflowError:
        raise ValueError(f"{field} must be a finite number.") from None
    if not isfinite(number):
        raise ValueError(f"{field} must be a finite number.")
    return number


def fetch_daily_weather(city: City) -> list[dict[str, date | float]]:
    """Return 14 past days plus local today, or reject the entire invalid batch.

    HTTPX transport/status errors propagate. Invalid metadata or payload raises
    ValueError. Current-day values are daily estimates, not final observations.
    """
    latitude = _finite_number(city.latitude, "latitude")
    longitude = _finite_number(city.longitude, "longitude")
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        raise ValueError("City coordinates are out of range.")
    try:
        zone = ZoneInfo(city.timezone)
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        raise ValueError("City timezone is invalid.") from None

    response = httpx.get(
        FORECAST_URL,
        params={
            "latitude": latitude,
            "longitude": longitude,
            "timezone": city.timezone,
            "daily": ",".join(RAW_WEATHER_COLS),
            "past_days": 14,
            "forecast_days": 1,
            "temperature_unit": "celsius",
            "wind_speed_unit": "kmh",
            "precipitation_unit": "mm",
        },
        timeout=10.0,
    )
    response.raise_for_status()
    try:
        payload = response.json()
    except ValueError:
        raise ValueError("Open-Meteo returned invalid JSON.") from None
    if not isinstance(payload, dict):
        raise ValueError("Open-Meteo response must be an object.")
    if payload.get("timezone") != city.timezone:
        raise ValueError("Open-Meteo response timezone does not match the city.")
    units = payload.get("daily_units")
    if not isinstance(units, dict) or any(
        units.get(field) != unit for field, unit in DAILY_UNITS.items()
    ):
        raise ValueError("Open-Meteo daily units do not match the weather contract.")

    today = datetime.now(zone).date()
    dates = [today - timedelta(days=14 - index) for index in range(15)]
    daily = payload.get("daily")
    if not isinstance(daily, dict) or daily.get("time") != [day.isoformat() for day in dates]:
        raise ValueError("Open-Meteo dates must cover 15 consecutive local days ending today.")
    for field in RAW_WEATHER_COLS:
        if not isinstance(daily.get(field), list) or len(daily[field]) != 15:
            raise ValueError(f"Open-Meteo daily.{field} must contain 15 aligned values.")

    rows = []
    for index, day in enumerate(dates):
        values = {
            field: _finite_number(daily[field][index], f"daily.{field} on {day.isoformat()}")
            for field in RAW_WEATHER_COLS
        }
        if not (
            values["temperature_2m_min"]
            <= values["temperature_2m_mean"]
            <= values["temperature_2m_max"]
        ):
            raise ValueError(f"Invalid daily temperature range on {day.isoformat()}.")
        if not 0 <= values["relative_humidity_2m_mean"] <= 100:
            raise ValueError(f"Invalid daily humidity on {day.isoformat()}.")
        if values["precipitation_sum"] < 0 or values["wind_speed_10m_max"] < 0:
            raise ValueError(f"Negative daily precipitation or wind on {day.isoformat()}.")
        if values["surface_pressure_mean"] <= 0:
            raise ValueError(f"Nonpositive daily surface pressure on {day.isoformat()}.")
        rows.append({"date": day, **values})
    return rows
