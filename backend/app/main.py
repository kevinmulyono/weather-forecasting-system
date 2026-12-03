"""FastAPI application entry point."""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers.forecast import router as forecast_router
from app.services.ml_service import is_model_loaded, load_model


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Load Kevin's trained model once per application process."""
    load_model()
    yield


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


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str | bool]:
    """Health check endpoint."""
    return {"status": "ok", "model_loaded": is_model_loaded()}
