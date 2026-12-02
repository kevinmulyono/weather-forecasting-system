"""Dummy ML service for Week 1 before the trained LightGBM bundle is ready."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TypedDict
from zoneinfo import ZoneInfo

from app.schemas.forecast import (
    ForecastItem,
    ForecastResponse,
    LocationInfo,
    ModelInfo,
    WeatherCondition,
)


class CityConfig(TypedDict):
    city: str
    latitude: float
    longitude: float
    timezone: str
    base_temp: float
    base_humidity: int
    base_wind: float


# Exact coordinates and timezones locked in docs/model_io.md
SUPPORTED_CITIES: dict[str, CityConfig] = {
    "jakarta": {
        "city": "Jakarta",
        "latitude": -6.2088,
        "longitude": 106.8456,
        "timezone": "Asia/Jakarta",
        "base_temp": 28.5,
        "base_humidity": 80,
        "base_wind": 11.5,
    },
    "bandung": {
        "city": "Bandung",
        "latitude": -6.9175,
        "longitude": 107.6191,
        "timezone": "Asia/Jakarta",
        "base_temp": 23.2,
        "base_humidity": 82,
        "base_wind": 9.0,
    },
    "surabaya": {
        "city": "Surabaya",
        "latitude": -7.2575,
        "longitude": 112.7521,
        "timezone": "Asia/Jakarta",
        "base_temp": 29.4,
        "base_humidity": 76,
        "base_wind": 13.0,
    },
    "medan": {
        "city": "Medan",
        "latitude": 3.5952,
        "longitude": 98.6722,
        "timezone": "Asia/Jakarta",
        "base_temp": 27.8,
        "base_humidity": 85,
        "base_wind": 10.2,
    },
    "makassar": {
        "city": "Makassar",
        "latitude": -5.1477,
        "longitude": 119.4327,
        "timezone": "Asia/Makassar",
        "base_temp": 28.0,
        "base_humidity": 79,
        "base_wind": 12.4,
    },
}

_MODEL_LOADED: bool = False


def load_model() -> None:
    """Placeholder model loader called once during FastAPI startup."""
    global _MODEL_LOADED
    _MODEL_LOADED = True


def is_model_loaded() -> bool:
    """Return whether the inference model (or dummy placeholder) is ready."""
    return _MODEL_LOADED


def resolve_city(city: str) -> CityConfig | None:
    """Case-insensitive lookup for supported cities."""
    return SUPPORTED_CITIES.get(city.strip().lower())


def classify_weather_condition(rain_probability: float, precipitation_mm: float) -> WeatherCondition:
    """Map rain probability and rainfall amount to one of 4 locked categories."""
    if rain_probability >= 0.50 and precipitation_mm >= 20.0:
        return "Heavy Rain"
    if rain_probability >= 0.50:
        return "Rainy"
    if rain_probability >= 0.25:
        return "Cloudy"
    return "Clear"


def predict_dummy(city_cfg: CityConfig, days: int = 3) -> ForecastResponse:
    """Generate deterministic dummy forecasts matching the docs/model_io.md contract."""
    if not _MODEL_LOADED:
        load_model()

    tz = ZoneInfo(city_cfg["timezone"])
    today_local = datetime.now(tz).date()

    # Deterministic offsets across t+1..t+3 so Alif can test Clear, Cloudy, Rainy states
    dummy_rain_probs = [0.65, 0.35, 0.15]
    dummy_precip_mm = [6.4, 0.0, 0.0]
    temp_offsets = [0.2, -0.3, 0.5]
    humidity_offsets = [2, -3, -5]
    wind_offsets = [0.5, -0.8, 1.1]

    forecast_items: list[ForecastItem] = []
    for idx in range(days):
        target_date = (today_local + timedelta(days=idx + 1)).isoformat()
        rain_prob = dummy_rain_probs[idx]
        precip = dummy_precip_mm[idx]
        condition = classify_weather_condition(rain_prob, precip)

        forecast_items.append(
            ForecastItem(
                date=target_date,
                temperature=round(city_cfg["base_temp"] + temp_offsets[idx], 1),
                rain_probability=rain_prob,
                precipitation_mm=precip,
                humidity=max(0, min(100, city_cfg["base_humidity"] + humidity_offsets[idx])),
                wind_speed=round(max(0.0, city_cfg["base_wind"] + wind_offsets[idx]), 1),
                weather_condition=condition,
            )
        )

    return ForecastResponse(
        location=LocationInfo(
            city=city_cfg["city"],
            latitude=city_cfg["latitude"],
            longitude=city_cfg["longitude"],
        ),
        forecast=forecast_items,
        model_info=ModelInfo(name="DummyBaseline", version="0.1"),
    )
