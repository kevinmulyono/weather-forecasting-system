"""Production inference module for the Weather Forecasting System.

Shared directly by backend (Arkan) via monorepo import:
    from ml.src.inference import load_model, is_model_loaded, predict
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from ml.src.features import (
    CITY_META,
    FEATURE_COLS,
    RAW_WEATHER_COLS,
    build_features,
    resolve_city_name,
)

logger = logging.getLogger(__name__)

DEFAULT_MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "weather_model.joblib"
MIN_HISTORY_DAYS = 8  # lag_7 membutuhkan minimal 8 hari data lengkap

_BUNDLE: dict[str, Any] | None = None


def load_model(model_path: str | Path | None = None) -> dict[str, Any]:
    """Load the serialized joblib model bundle once and cache it in memory."""
    global _BUNDLE
    path = Path(model_path) if model_path is not None else DEFAULT_MODEL_PATH
    if not path.exists():
        raise FileNotFoundError(f"Model bundle not found at: {path}")
    _BUNDLE = joblib.load(path)
    logger.info("Loaded weather ML bundle from %s (%s)", path, _BUNDLE.get("model_info"))
    return _BUNDLE


def is_model_loaded() -> bool:
    """Return True if the ML bundle is currently loaded in memory."""
    return _BUNDLE is not None


def classify_weather_condition(rain_probability: float, precipitation_mm: float) -> str:
    """Map rain probability and precipitation (mm) to one of 4 locked categories."""
    if rain_probability >= 0.50 and precipitation_mm >= 20.0:
        return "Heavy Rain"
    if rain_probability >= 0.50:
        return "Rainy"
    if rain_probability >= 0.25:
        return "Cloudy"
    return "Clear"


def _prepare_recent_df(recent_df: pd.DataFrame | list[dict[str, Any]]) -> pd.DataFrame:
    """Normalize input and apply PRD v0.2 safe fallback if the latest row contains nulls."""
    df = pd.DataFrame(recent_df) if not isinstance(recent_df, pd.DataFrame) else recent_df.copy()

    required = ["date", *RAW_WEATHER_COLS]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"recent_df missing required columns: {missing}")

    df["date"] = pd.to_datetime(df["date"])
    for col in RAW_WEATHER_COLS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.sort_values("date").drop_duplicates(subset=["date"], keep="last").reset_index(drop=True)

    # Fallback aman PRD v0.2: jika baris terakhir (forecast_days=1) mengandung null,
    # mundur ke baris lengkap sebelumnya dan catat warning.
    while len(df) > 0 and df.iloc[-1][RAW_WEATHER_COLS].isna().any():
        dropped_date = df.iloc[-1]["date"].strftime("%Y-%m-%d")
        logger.warning(
            "Latest row (%s) contains null values; falling back to previous complete day.",
            dropped_date,
        )
        df = df.iloc[:-1].copy()

    # Pastikan tidak ada null tersisa di 8 baris terakhir yang dipakai untuk lag/rolling
    if len(df) < MIN_HISTORY_DAYS:
        raise ValueError(
            f"Need at least {MIN_HISTORY_DAYS} complete days of weather history, got {len(df)}."
        )

    # Reindex ke kalender harian lengkap agar shift(lag) selalu berarti hari kalender
    full_dates = pd.date_range(df["date"].min(), df["date"].max(), freq="D")
    if len(full_dates) != len(df):
        missing_count = len(full_dates) - len(df)
        logger.warning(
            "Detected %d missing calendar day(s) in recent_df; reindexing and filling gaps.",
            missing_count,
        )
        df = df.set_index("date").reindex(full_dates).rename_axis("date").reset_index()

    if df.tail(MIN_HISTORY_DAYS)[RAW_WEATHER_COLS].isna().any().any():
        logger.warning("Null values detected inside recent history window; applying forward/back fill.")
        df[RAW_WEATHER_COLS] = df[RAW_WEATHER_COLS].ffill().bfill()

    return df


def predict(
    recent_df: pd.DataFrame | list[dict[str, Any]],
    city: str,
    days: int = 3,
    model_path: str | Path | None = None,
) -> dict[str, Any]:
    """Generate 1-3 day weather forecasts strictly matching the locked JSON contract.

    Args:
        recent_df: Recent daily weather history (recommended >= 14 days) from get_recent_weather(city).
        city: City name (case-insensitive; must be one of the 5 locked Indonesian cities).
        days: Forecast horizon (integer 1 to 3).
        model_path: Optional override path to the .joblib bundle.

    Returns:
        Dictionary matching docs/model_io.md and backend ForecastResponse schema.
    """
    if isinstance(days, bool) or not isinstance(days, int) or days < 1 or days > 3:
        raise ValueError("`days` must be an integer between 1 and 3.")

    canonical_city = resolve_city_name(city)
    if model_path is not None:
        path = Path(model_path)
        if not path.exists():
            raise FileNotFoundError(f"Model bundle not found at: {path}")
        bundle = joblib.load(path)
    else:
        bundle = _BUNDLE if _BUNDLE is not None else load_model()

    clean_recent = _prepare_recent_df(recent_df)
    feat_df = build_features(clean_recent, city=canonical_city)

    feature_cols: list[str] = bundle.get("feature_cols", FEATURE_COLS)
    latest_row = feat_df.iloc[[-1]]
    X_latest = latest_row[feature_cols]

    if X_latest.isna().any().any():
        bad_cols = X_latest.columns[X_latest.isna().iloc[0]].tolist()
        raise ValueError(f"Feature vector contains NaN values in columns: {bad_cols}")

    base_date: pd.Timestamp = latest_row["date"].iloc[0]
    models = bundle["models"]
    rain_prob_threshold: float = float(bundle.get("rain_prob_threshold", 0.50))
    rain_threshold_mm: float = float(bundle.get("rain_threshold_mm", 1.0))

    forecast_items: list[dict[str, Any]] = []
    for h in range(1, days + 1):
        target_date = (base_date + pd.Timedelta(days=h)).strftime("%Y-%m-%d")

        temp_pred = round(float(models["temperature"][h].predict(X_latest)[0]), 1)
        hum_pred = int(round(float(np.clip(models["humidity"][h].predict(X_latest)[0], 0.0, 100.0))))
        wind_pred = round(max(0.0, float(models["wind_speed"][h].predict(X_latest)[0])), 1)

        # Two-Stage Rain Prediction
        rain_prob = round(float(np.clip(models["rain_cls"][h].predict_proba(X_latest)[0, 1], 0.0, 1.0)), 2)
        if rain_prob < rain_prob_threshold:
            precip_mm = 0.0
        else:
            raw_mm = float(models["rain_reg"][h].predict(X_latest)[0])
            precip_mm = round(max(rain_threshold_mm, raw_mm), 1)

        condition = classify_weather_condition(rain_prob, precip_mm)

        forecast_items.append(
            {
                "date": target_date,
                "temperature": temp_pred,
                "rain_probability": rain_prob,
                "precipitation_mm": precip_mm,
                "humidity": hum_pred,
                "wind_speed": wind_pred,
                "weather_condition": condition,
            }
        )

    meta = CITY_META[canonical_city]
    return {
        "location": {
            "city": canonical_city,
            "latitude": meta["latitude"],
            "longitude": meta["longitude"],
        },
        "forecast": forecast_items,
        "model_info": dict(bundle["model_info"]),
    }


if __name__ == "__main__":
    import json

    logging.basicConfig(level=logging.INFO)
    df_all = pd.read_csv("ml/data/processed/weather_clean_5cities.csv")

    # 1. Tes prediksi normal 14 hari terakhir Jakarta (pakai list[dict], simulasi output Izzan)
    jkt_recent = (
        df_all[df_all["city"] == "Jakarta"]
        .sort_values("date")
        .tail(14)[["date", *RAW_WEATHER_COLS]]
        .to_dict(orient="records")
    )
    out_jkt = predict(jkt_recent, city="jakarta", days=3)
    print("=== Sample Output JSON (Jakarta) ===")
    print(json.dumps(out_jkt, indent=2))

    # 2. Tes fallback PRD v0.2: tambahkan baris hari berjalan dengan nilai None
    jkt_with_null = list(jkt_recent) + [{
        "date": "2026-11-26",
        "temperature_2m_mean": None,
        "temperature_2m_max": None,
        "temperature_2m_min": None,
        "precipitation_sum": None,
        "relative_humidity_2m_mean": None,
        "wind_speed_10m_max": None,
        "surface_pressure_mean": None,
    }]
    out_fallback = predict(jkt_with_null, city="Jakarta", days=3)
    assert out_fallback == out_jkt, "Fallback output harus identik dengan hari lengkap terakhir!"

    # 3. Validasi kontrak semua 5 kota
    for city_name in CITY_META:
        rec = (
            df_all[df_all["city"] == city_name]
            .sort_values("date")
            .tail(14)[["date", *RAW_WEATHER_COLS]]
        )
        res = predict(rec, city=city_name, days=3)
        assert len(res["forecast"]) == 3
        for item in res["forecast"]:
            assert isinstance(item["humidity"], int)
            assert 0 <= item["humidity"] <= 100
            assert 0.0 <= item["rain_probability"] <= 1.0
            assert item["precipitation_mm"] >= 0.0
            assert item["weather_condition"] in {"Heavy Rain", "Rainy", "Cloudy", "Clear"}

    print("\nSEMUA SELF-TEST INFERENCE LULUS 100% (5 kota + fallback null + kontrak JSON)!")