"""Public database responses matching the dashboard's locked JSON contract."""

from datetime import date as Date

from pydantic import BaseModel


class CityInfo(BaseModel):
    city: str
    latitude: float
    longitude: float
    timezone: str


class CitiesResponse(BaseModel):
    cities: list[CityInfo]


class TodaySummary(BaseModel):
    date: Date
    temperature_mean: float
    temperature_max: float
    temperature_min: float
    precipitation_mm: float
    humidity: float
    wind_speed: float
    surface_pressure: float


class HistoryPoint(BaseModel):
    date: Date
    actual_temperature: float | None = None
    predicted_temperature: float | None = None
    actual_precipitation_mm: float | None = None
    predicted_precipitation_mm: float | None = None
    humidity: float | None = None


class WeatherResponse(BaseModel):
    location: CityInfo
    today: TodaySummary
    recent_history: list[HistoryPoint]
