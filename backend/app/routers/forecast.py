"""Forecast and internal scheduler routes."""

import os

from fastapi import APIRouter, Header, HTTPException, Query, status

from app.schemas.forecast import ForecastResponse, InternalUpdateResponse
from app.services.ml_service import (
    SUPPORTED_CITIES,
    predict_dummy,
    resolve_city,
)

router = APIRouter()


@router.get("/forecast", response_model=ForecastResponse, tags=["Forecast"])
def get_forecast(
    city: str = Query(..., min_length=1, description="City name (Jakarta, Bandung, Surabaya, Medan, Makassar)"),
    days: int = Query(3, ge=1, le=3, description="Forecast horizon in days (1 to 3)"),
) -> ForecastResponse:
    """Return 1-3 day weather forecast for a supported Indonesian city."""
    city_cfg = resolve_city(city)
    if city_cfg is None:
        supported = ", ".join(cfg["city"] for cfg in SUPPORTED_CITIES.values())
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"City '{city}' is not supported. Available cities: {supported}",
        )

    return predict_dummy(city_cfg=city_cfg, days=days)


@router.post("/internal/update", response_model=InternalUpdateResponse, tags=["Internal"])
def trigger_scheduled_update(
    x_scheduler_secret: str | None = Header(default=None, alias="X-Scheduler-Secret"),
) -> InternalUpdateResponse:
    """Protected endpoint triggered by daily cron to refresh cached predictions."""
    expected_secret = os.getenv("SCHEDULER_SECRET")
    if not x_scheduler_secret or x_scheduler_secret != expected_secret:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-Scheduler-Secret header",
        )

    updated = []
    for city_cfg in SUPPORTED_CITIES.values():
        predict_dummy(city_cfg=city_cfg, days=3)
        updated.append(city_cfg["city"])

    return InternalUpdateResponse(
        status="ok",
        updated_cities=updated,
        message="Dummy forecast refresh completed for all 5 cities.",
    )
