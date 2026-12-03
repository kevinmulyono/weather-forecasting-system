"""Complete daily Open-Meteo records used by the dashboard and inference."""

from datetime import date as Date, datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, UniqueConstraint, func
from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from app.models.city import City


class WeatherDaily(SQLModel, table=True):
    __tablename__ = "weather_daily"
    __table_args__ = (
        ForeignKeyConstraint(
            ["city_id"], ["cities.id"], name="fk_weather_daily_city_id", ondelete="RESTRICT"
        ),
        UniqueConstraint("city_id", "date", name="uq_weather_daily_city_date"),
        CheckConstraint(
            "relative_humidity_2m_mean BETWEEN 0 AND 100", name="ck_weather_daily_humidity"
        ),
        CheckConstraint("precipitation_sum >= 0", name="ck_weather_daily_precipitation"),
        CheckConstraint("wind_speed_10m_max >= 0", name="ck_weather_daily_wind"),
        CheckConstraint("surface_pressure_mean > 0", name="ck_weather_daily_pressure"),
        CheckConstraint(
            "temperature_2m_min <= temperature_2m_mean AND temperature_2m_mean <= temperature_2m_max",
            name="ck_weather_daily_temperature_range",
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    city_id: int
    date: Date
    temperature_2m_mean: float
    temperature_2m_max: float
    temperature_2m_min: float
    precipitation_sum: float = Field(ge=0)
    relative_humidity_2m_mean: float = Field(ge=0, le=100)
    wind_speed_10m_max: float = Field(ge=0)
    surface_pressure_mean: float = Field(gt=0)
    source: str = Field(min_length=1, max_length=64)
    fetched_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"server_default": func.now()},
    )

    city: "City" = Relationship(back_populates="weather_history")
