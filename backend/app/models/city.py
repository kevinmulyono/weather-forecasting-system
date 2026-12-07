"""Supported weather locations."""

from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from app.models.prediction import Prediction
    from app.models.weather import WeatherDaily


class City(SQLModel, table=True):
    __tablename__ = "cities"
    __table_args__ = (
        UniqueConstraint("name", name="uq_cities_name"),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_cities_latitude"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_cities_longitude"),
    )

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(min_length=1, max_length=64)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    timezone: str = Field(min_length=1, max_length=64)

    weather_history: list["WeatherDaily"] = Relationship(
        back_populates="city", passive_deletes="all"
    )
    predictions: list["Prediction"] = Relationship(
        back_populates="city", passive_deletes="all"
    )
