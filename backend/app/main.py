"""FastAPI application entry point."""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import get_engine
from app.routers.forecast import router as forecast_router
from app.routers.weather import router as weather_router
from app.services.ml_service import is_model_loaded, load_model


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize shared resources and release the connection pool on shutdown."""
    engine = get_engine()
    try:
        load_model()
        yield
    finally:
        engine.dispose()


app = FastAPI(
    title="Weather Forecasting System API",
    version="0.1.0",
    description="ML-powered 1-3 day weather forecasting API for 5 Indonesian cities.",
    lifespan=lifespan,
)

allowed_origins = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:5173").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(forecast_router)
app.include_router(weather_router)


@app.get("/health", tags=["Health"], response_model=None)
def health_check() -> dict[str, str | bool] | JSONResponse:
    """Check database connectivity without exposing connection details."""
    model_loaded = is_model_loaded()
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except (SQLAlchemyError, ValueError):
        return JSONResponse(
            status_code=503,
            content={"status": "error", "database": "disconnected", "model_loaded": model_loaded},
        )

    body = {
        "status": "ok" if model_loaded else "error",
        "database": "connected",
        "model_loaded": model_loaded,
    }
    return body if model_loaded else JSONResponse(status_code=503, content=body)
