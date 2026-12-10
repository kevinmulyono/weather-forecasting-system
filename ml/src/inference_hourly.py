"""Production 3-hourly inference module for Weather Forecasting System v2.0.

Consumed by Backend API (GET /forecast/hourly & POST /internal/update-hourly).
Strictly follows PRD v2.0 §3.4, §3.5, and §3.7.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from ml.src.features_hourly import (
    CITY_METADATA,
    FEATURE_COLS,
    RAW_HOURLY_COLS,
    build_inference_features,
    normalize_city_name,
)

logger = logging.getLogger(__name__)

DEFAULT_MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "weather_model_hourly.joblib"
_BUNDLE: dict[str, Any] | None = None


def load_hourly_model(model_path: str | Path | None = None) -> dict[str, Any]:
    """Load and cache the 3-hourly model bundle.

    If a custom model_path is passed, loads locally without overwriting the
    global _BUNDLE cache.
    """
    global _BUNDLE
    if model_path is not None:
        return joblib.load(Path(model_path))

    if _BUNDLE is None:
        if not DEFAULT_MODEL_PATH.exists():
            raise FileNotFoundError(f"Hourly model artifact not found: {DEFAULT_MODEL_PATH}")
        _BUNDLE = joblib.load(DEFAULT_MODEL_PATH)
        logger.info("Loaded 3-hourly ML bundle from %s (%s)", DEFAULT_MODEL_PATH, _BUNDLE.get("model_info"))
    return _BUNDLE


def classify_hourly_condition(
    rain_probability: float,
    precipitation_mm: float,
    cloud_cover: float,
) -> str:
    """Deterministic 4-class weather condition (PRD v2.0 §3.4)."""
    if rain_probability >= 0.50:
        return "Rainy" if precipitation_mm >= 2.5 else "Drizzle"
    return "Cloudy" if cloud_cover >= 50.0 else "Clear"


def _format_iso_local(ts: pd.Timestamp) -> str:
    """Format tz-aware Timestamp to ISO-8601 with colon offset (+07:00 / +08:00)."""
    return ts.isoformat(timespec="seconds")


def _generate_day_summary(slots: list[dict[str, Any]], tz_label: str) -> str:
    """Buat 1 kalimat ringkasan otomatis fokus pada jam rawan hujan lokal."""
    rainy_slots = [s for s in slots if s["rain_probability"] >= 0.50]
    if not rainy_slots:
        avg_cloud = sum(s["cloud_cover"] for s in slots) / max(len(slots), 1)
        if avg_cloud < 45:
            return "Sepanjang hari cenderung cerah dengan peluang hujan rendah."
        return "Sepanjang hari cenderung cerah hingga berawan dengan peluang hujan rendah."

    # Cari slot dengan peluang hujan tertinggi
    peak = max(rainy_slots, key=lambda s: (s["rain_probability"], s["precipitation_mm"]))
    rain_hours = [int(s["time"].split(":")[0]) for s in rainy_slots]
    start_h = min(rain_hours)
    end_h = min(max(rain_hours) + 3, 24)
    end_str = "24:00" if end_h == 24 else f"{end_h:02d}:00"

    # Cek kondisi pagi (06:00 & 09:00)
    morning_rain = any(s["rain_probability"] >= 0.50 for s in slots if s["time"] in ("06:00", "09:00"))
    prefix = "Peluang hujan sudah muncul sejak pagi. " if morning_rain else "Pagi cenderung cerah–berawan. "

    if len(rainy_slots) == 1:
        return f"{prefix}Potensi hujan lokal tertinggi sekitar pukul {peak['time']} {tz_label}."
    return f"{prefix}Potensi hujan lokal tertinggi pukul {start_h:02d}:00–{end_str} {tz_label}."


def _prepare_hourly_df(recent_hourly_df: pd.DataFrame | list[dict[str, Any]]) -> pd.DataFrame:
    """Validasi & hardening input produksi (list[dict], Decimal/str, null/gap warning)."""
    if isinstance(recent_hourly_df, list):
        if not recent_hourly_df:
            raise ValueError("recent_hourly_df cannot be empty")
        df = pd.DataFrame(recent_hourly_df)
    elif isinstance(recent_hourly_df, pd.DataFrame):
        if recent_hourly_df.empty:
            raise ValueError("recent_hourly_df cannot be empty")
        df = recent_hourly_df.copy()
    else:
        raise TypeError("recent_hourly_df must be a pandas DataFrame or list of dicts")

    required = {"timestamp", *RAW_HOURLY_COLS}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing required hourly columns: {sorted(missing)}")

    # Coerce Decimal / str dari driver PostgreSQL -> float
    for col in RAW_HOURLY_COLS:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    null_count = int(df[list(RAW_HOURLY_COLS)].isna().sum().sum())
    if null_count > 0:
        logger.warning("Detected %d null numeric values in recent_hourly_df; will forward/backfill safely.", null_count)

    # Deteksi gap jam sebelum agregasi
    ts_utc = pd.to_datetime(df["timestamp"], utc=True, errors="coerce").dropna().sort_values()
    if len(ts_utc) >= 2:
        gaps = (ts_utc.diff().dropna() > pd.Timedelta(hours=1)).sum()
        if gaps > 0:
            logger.warning("Detected %d hourly timestamp gap(s) in recent_hourly_df; reindexing 3h grid safely.", int(gaps))

    return df


def predict_hourly(
    recent_hourly_df: pd.DataFrame | list[dict[str, Any]],
    city: str,
    days: int = 3,
    model_path: str | Path | None = None,
) -> dict[str, Any]:
    """Generate 3-hourly ML weather forecast (8 slots/day) for H+1..H+days."""
    if isinstance(days, bool) or not isinstance(days, int) or days < 1 or days > 3:
        raise ValueError("days must be an integer between 1 and 3")

    city_name = normalize_city_name(city)
    meta = CITY_METADATA[city_name]
    tz_label = str(meta["tz_label"])

    clean_df = _prepare_hourly_df(recent_hourly_df)
    inf_df, cutoff_ts = build_inference_features(clean_df, city_name, days=days)
    inf_df = inf_df.sort_values("horizon_hours").reset_index(drop=True)

    bundle = load_hourly_model(model_path)
    models = bundle["models"]
    feat_cols = bundle.get("feature_cols", FEATURE_COLS)

    X = inf_df[feat_cols].to_numpy(dtype=np.float32)

    pred_temp = models["temperature"].predict(X)
    pred_cloud = np.clip(models["cloud_cover"].predict(X), 0.0, 100.0)
    pred_rain_prob = np.clip(models["rain_probability"].predict_proba(X)[:, 1], 0.0, 1.0)
    raw_precip = np.expm1(np.clip(models["precipitation_mm"].predict(X), 0.0, 6.0))
    pred_precip = np.where(pred_rain_prob >= 0.50, np.clip(raw_precip, 0.0, None), 0.0)

    # Susun slot per tanggal target
    days_map: dict[str, list[dict[str, Any]]] = {}
    for idx in range(len(inf_df)):
        target_ts: pd.Timestamp = inf_df["target_ts"].iloc[idx]
        date_str = target_ts.strftime("%Y-%m-%d")
        time_str = target_ts.strftime("%H:%M")

        temp_val = round(float(pred_temp[idx]), 1)
        prob_val = round(float(pred_rain_prob[idx]), 2)
        precip_val = round(float(pred_precip[idx]), 1) if prob_val >= 0.50 else 0.0
        cloud_val = int(round(float(pred_cloud[idx])))
        condition = classify_hourly_condition(prob_val, precip_val, float(cloud_val))

        slot = {
            "time": time_str,
            "timestamp": _format_iso_local(target_ts),
            "horizon_hours": int(inf_df["horizon_hours"].iloc[idx]),
            "temperature": temp_val,
            "rain_probability": prob_val,
            "precipitation_mm": precip_val,
            "cloud_cover": cloud_val,
            "weather_condition": condition,
        }
        days_map.setdefault(date_str, []).append(slot)

    days_output = [
        {
            "date": date_str,
            "summary": _generate_day_summary(slots, tz_label),
            "slots": slots,
        }
        for date_str, slots in days_map.items()
    ]

    return {
        "location": {
            "city": city_name,
            "latitude": float(meta["latitude"]),
            "longitude": float(meta["longitude"]),
            "timezone": str(meta["timezone"]),
            "tz_label": tz_label,
        },
        "cutoff_timestamp": _format_iso_local(cutoff_ts),
        "days": days_output,
        "model_info": {
            "name": str(bundle["model_info"]["name"]),
            "version": str(bundle["model_info"]["version"]),
        },
    }


if __name__ == "__main__":
    import json
    from decimal import Decimal

    logging.basicConfig(level=logging.INFO)
    raw_path = Path("ml/data/raw/hourly/weather_hourly_5cities_3y.csv")
    df_all = pd.read_csv(raw_path)

    valid_conditions = {"Clear", "Cloudy", "Drizzle", "Rainy"}

    # 1. Uji semua 5 kota x 3 hari x 8 slot
    sample_bandung = None
    for city_name in CITY_METADATA:
        city_df = df_all[df_all["city"] == city_name].tail(120).copy()
        out = predict_hourly(city_df, city=city_name, days=3)

        assert len(out["days"]) == 3, f"{city_name}: expected 3 days"
        all_slots = [s for d in out["days"] for s in d["slots"]]
        assert len(all_slots) == 24, f"{city_name}: expected 24 slots"
        assert [s["horizon_hours"] for s in all_slots] == list(range(27, 97, 3))
        assert all(s["weather_condition"] in valid_conditions for s in all_slots)

        expected_offset = "+08:00" if city_name == "Makassar" else "+07:00"
        assert out["cutoff_timestamp"].endswith(expected_offset), f"{city_name}: wrong tz offset"
        assert all(s["timestamp"].endswith(expected_offset) for s in all_slots)

        if city_name == "Bandung":
            sample_bandung = out
        print(f"  [OK] {city_name:9s} | cutoff={out['cutoff_timestamp']} | slots=24 | tz={out['location']['tz_label']}")

    # 2. Stress-test produksi: list[dict] + Decimal/str + gap jam + null + days=True ditolak
    bdg_records = df_all[df_all["city"] == "Bandung"].tail(120).to_dict(orient="records")
    bdg_records[10]["temperature_2m"] = Decimal("24.5")
    bdg_records[11]["precipitation"] = "1.2"
    bdg_records[12]["cloud_cover"] = None
    del bdg_records[25:27]  # Simulasi 2 jam bolong

    out_hardened = predict_hourly(bdg_records, city="bandung", days=2)
    assert len(out_hardened["days"]) == 2
    assert sum(len(d["slots"]) for d in out_hardened["days"]) == 16

    try:
        predict_hourly(bdg_records, city="Bandung", days=True)
        raise AssertionError("days=True seharusnya ditolak!")
    except ValueError:
        pass

    print("\n=== Sample Output JSON (Bandung — Hari 1) ===")
    preview = {**sample_bandung, "days": [sample_bandung["days"][0]]}
    print(json.dumps(preview, indent=2, ensure_ascii=False))
    print("\nSEMUA SELF-TEST INFERENCE 3-JAM LULUS 100% (5 kota + WIB/WITA + Decimal/gap/null + days=bool)!")