"""Versioned, direct multi-horizon ML predictions."""

from datetime import date, datetime, timedelta, timezone
from typing import TYPE_CHECKING, Self

from pydantic import model_validator
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    func,
)
from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from app.models.city import City


class Prediction(SQLModel, table=True):
    __tablename__ = "predictions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["city_id"], ["cities.id"], name="fk_predictions_city_id", ondelete="RESTRICT"
        ),
        UniqueConstraint(
            "city_id", "origin_date", "horizon", "model_name", "model_version",
            name="uq_predictions_identity",
        ),
        Index("ix_predictions_city_target_horizon", "city_id", "target_date", "horizon"),
        CheckConstraint("horizon BETWEEN 1 AND 3", name="ck_predictions_horizon"),
        CheckConstraint(
            "target_date = origin_date + horizon", name="ck_predictions_target_date"
        ).ddl_if(dialect="postgresql"),
        CheckConstraint("rain_probability BETWEEN 0 AND 1", name="ck_predictions_rain_probability"),
        CheckConstraint("precipitation_mm >= 0", name="ck_predictions_precipitation"),
        CheckConstraint("humidity BETWEEN 0 AND 100", name="ck_predictions_humidity"),
        CheckConstraint("wind_speed >= 0", name="ck_predictions_wind"),
        CheckConstraint(
            "weather_condition IN ('Heavy Rain', 'Rainy', 'Cloudy', 'Clear')",
            name="ck_predictions_weather_condition",
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    city_id: int
    origin_date: date
    target_date: date
    horizon: int = Field(ge=1, le=3)
    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"server_default": func.now()},
    )
    model_name: str = Field(min_length=1, max_length=128)
    model_version: str = Field(min_length=1, max_length=64)
    temperature: float
    rain_probability: float = Field(ge=0, le=1)
    precipitation_mm: float = Field(ge=0)
    humidity: int = Field(ge=0, le=100)
    wind_speed: float = Field(ge=0)
    weather_condition: str = Field(max_length=20)

    city: "City" = Relationship(back_populates="predictions")

    @model_validator(mode="after")
    def validate_target_date(self) -> Self:
        if self.target_date != self.origin_date + timedelta(days=self.horizon):
            raise ValueError("target_date must equal origin_date plus horizon.")
        return self
