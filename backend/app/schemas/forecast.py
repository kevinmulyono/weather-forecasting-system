"""Pydantic schemas for the weather forecast API contract."""

from typing import Literal

from pydantic import BaseModel, Field

WeatherCondition = Literal["Heavy Rain", "Rainy", "Cloudy", "Clear"]


class LocationInfo(BaseModel):
    """Geographic coordinates for a supported city."""

    city: str
    latitude: float
    longitude: float


class ForecastItem(BaseModel):
    """Single-day weather forecast entry."""

    date: str = Field(..., description="Local date in YYYY-MM-DD format")
    temperature: float = Field(..., description="Mean daily temperature in Celsius")
    rain_probability: float = Field(..., ge=0.0, le=1.0, description="Probability of rain (>= 1.0 mm)")
    precipitation_mm: float = Field(..., ge=0.0, description="Predicted rainfall amount in mm")
    humidity: int = Field(..., ge=0, le=100, description="Mean relative humidity in %")
    wind_speed: float = Field(..., ge=0.0, description="Max daily wind speed in km/h")
    weather_condition: WeatherCondition


class ModelInfo(BaseModel):
    """Metadata describing the model that produced the forecast."""

    name: str
    version: str


class ForecastResponse(BaseModel):
    """Top-level response matching docs/model_io.md contract."""

    location: LocationInfo
    forecast: list[ForecastItem]
    model_info: ModelInfo


class InternalUpdateResponse(BaseModel):
    """Response returned by the scheduled update trigger endpoint."""

    status: str
    updated_cities: list[str]
    message: str
