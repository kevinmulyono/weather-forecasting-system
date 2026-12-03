"""Persistent ORM models, separate from API response schemas."""

from app.models.city import City
from app.models.prediction import Prediction
from app.models.weather import WeatherDaily

__all__ = ["City", "WeatherDaily", "Prediction"]
