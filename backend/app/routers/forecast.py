"""Forecast and internal scheduler routes."""

import os

from fastapi import APIRouter, Header, HTTPException, Query, Request, status
from ml.src.inference import predict

from app.schemas.forecast import ForecastResponse, InternalUpdateResponse
from app.services.ml_service import (
    SUPPORTED_CITIES,
    predict_dummy,
    resolve_city,
)

router = APIRouter()


@router.get("/forecast", response_model=ForecastResponse, tags=["Forecast"])
def get_forecast(
    request: Request,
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

    provider = getattr(request.app.state, "get_recent_weather", None)
    if provider is None:
        raise HTTPException(503, "Recent weather provider is unavailable")
    try:
        history = provider(city_cfg["city"])
        if history is None or len(history) < 14:
            raise ValueError("Insufficient weather history")
        result = predict(history, city=city_cfg["city"], days=days)
    except (ValueError, OSError, TimeoutError) as exc:
        raise HTTPException(503, "Unable to forecast with recent weather data") from exc
    return ForecastResponse.model_validate(result)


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
