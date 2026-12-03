"""Shared feature engineering for both training and inference.

Guarantees identical preprocessing (zero training-serving skew) and
strictly causal features (zero data leakage from future days).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

RAIN_THRESHOLD_MM: float = 1.0

# Koordinat & timezone terkunci sesuai docs/model_io.md
CITY_META: dict[str, dict[str, str | float]] = {
    "Jakarta":  {"latitude": -6.2088, "longitude": 106.8456, "timezone": "Asia/Jakarta"},
    "Bandung":  {"latitude": -6.9175, "longitude": 107.6191, "timezone": "Asia/Jakarta"},
    "Surabaya": {"latitude": -7.2575, "longitude": 112.7521, "timezone": "Asia/Jakarta"},
    "Medan":    {"latitude":  3.5952, "longitude":  98.6722, "timezone": "Asia/Jakarta"},
    "Makassar": {"latitude": -5.1477, "longitude": 119.4327, "timezone": "Asia/Makassar"},
}

CITY_LIST: list[str] = list(CITY_META.keys())

RAW_WEATHER_COLS: list[str] = [
    "temperature_2m_mean",
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "relative_humidity_2m_mean",
    "wind_speed_10m_max",
    "surface_pressure_mean",
]

LAG_COLS: list[str] = [
    "temperature_2m_mean",
    "precipitation_sum",
    "relative_humidity_2m_mean",
    "wind_speed_10m_max",
    "surface_pressure_mean",
]

LAGS: tuple[int, ...] = (1, 2, 3, 7)


def get_feature_columns() -> list[str]:
    """Return the exact ordered list of feature columns expected by all models."""
    cols: list[str] = []

    # 1. Variabel cuaca hari ini (t) + turunan fisika hari ini
    cols.extend(RAW_WEATHER_COLS)
    cols.extend(["temp_range", "is_rain_today", "pressure_diff_1d"])

    # 2. Fitur lag (1, 2, 3, 7 hari ke belakang)
    for col in LAG_COLS:
        for lag in LAGS:
            cols.append(f"{col}_lag{lag}")

    # 3. Rolling window (3 & 7 hari hingga hari ini — tanpa masa depan!)
    cols.extend([
        "temp_ma3", "temp_ma7", "temp_std7",
        "humidity_ma3", "humidity_ma7",
        "wind_ma3", "wind_ma7",
        "pressure_ma3", "pressure_ma7",
        "precip_sum3", "precip_sum7",
        "rain_days_7d",
    ])

    # 4. Fitur kalender / musiman
    cols.extend(["month", "dayofyear_sin", "dayofyear_cos"])

    # 5. Fitur lokasi (model global lintas 5 kota)
    cols.extend(["latitude", "longitude"])
    cols.extend([f"city_{c}" for c in CITY_LIST])

    return cols


FEATURE_COLS: list[str] = get_feature_columns()


def resolve_city_name(city: str) -> str:
    """Resolve case-insensitive city name to canonical name in CITY_META."""
    cleaned = city.strip().lower()
    for name in CITY_LIST:
        if name.lower() == cleaned:
            return name
    raise ValueError(f"Unsupported city '{city}'. Supported: {', '.join(CITY_LIST)}")


def build_features(df: pd.DataFrame, city: str | None = None) -> pd.DataFrame:
    """Build strictly causal weather features for training (multi-city) or inference (single-city).

    Args:
        df: DataFrame containing 'date' and the 7 RAW_WEATHER_COLS.
            For multi-city training, must also include 'city'.
            For single-city inference, pass `city` parameter if 'city' column is absent.
        city: Optional city name (used during single-city inference).

    Returns:
        DataFrame with all FEATURE_COLS added, sorted by (city, date).
    """
    out = df.copy()

    # Validasi kolom wajib
    required = ["date", *RAW_WEATHER_COLS]
    missing = [c for c in required if c not in out.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    if city is not None:
        canonical = resolve_city_name(city)
        out["city"] = canonical
    elif "city" not in out.columns:
        raise ValueError("DataFrame must include a 'city' column or pass `city=...`.")
    else:
        out["city"] = out["city"].map(resolve_city_name)

    # Isi latitude & longitude dari CITY_META agar selalu konsisten
    out["latitude"] = out["city"].map(lambda c: CITY_META[c]["latitude"])
    out["longitude"] = out["city"].map(lambda c: CITY_META[c]["longitude"])

    # Pastikan format tanggal dan urutan kronologis per kota
    out["date"] = pd.to_datetime(out["date"])
    out = out.sort_values(["city", "date"]).reset_index(drop=True)

    # Fitur turunan hari ini (t)
    out["temp_range"] = out["temperature_2m_max"] - out["temperature_2m_min"]
    out["is_rain_today"] = (out["precipitation_sum"] >= RAIN_THRESHOLD_MM).astype(int)

    # Hitung fitur time-series per kota (ANTI-LEAKAGE: hanya data <= t)
    grp = out.groupby("city", sort=False)

    out["pressure_diff_1d"] = grp["surface_pressure_mean"].diff(1)

    for col in LAG_COLS:
        for lag in LAGS:
            out[f"{col}_lag{lag}"] = grp[col].shift(lag)

    out["temp_ma3"] = grp["temperature_2m_mean"].transform(lambda s: s.rolling(3).mean())
    out["temp_ma7"] = grp["temperature_2m_mean"].transform(lambda s: s.rolling(7).mean())
    out["temp_std7"] = grp["temperature_2m_mean"].transform(lambda s: s.rolling(7).std())

    out["humidity_ma3"] = grp["relative_humidity_2m_mean"].transform(lambda s: s.rolling(3).mean())
    out["humidity_ma7"] = grp["relative_humidity_2m_mean"].transform(lambda s: s.rolling(7).mean())

    out["wind_ma3"] = grp["wind_speed_10m_max"].transform(lambda s: s.rolling(3).mean())
    out["wind_ma7"] = grp["wind_speed_10m_max"].transform(lambda s: s.rolling(7).mean())

    out["pressure_ma3"] = grp["surface_pressure_mean"].transform(lambda s: s.rolling(3).mean())
    out["pressure_ma7"] = grp["surface_pressure_mean"].transform(lambda s: s.rolling(7).mean())

    out["precip_sum3"] = grp["precipitation_sum"].transform(lambda s: s.rolling(3).sum())
    out["precip_sum7"] = grp["precipitation_sum"].transform(lambda s: s.rolling(7).sum())
    out["rain_days_7d"] = grp["is_rain_today"].transform(lambda s: s.rolling(7).sum())

    # Fitur kalender siklis (31 Des berdekatan dengan 1 Jan)
    out["month"] = out["date"].dt.month
    dayofyear = out["date"].dt.day_of_year
    out["dayofyear_sin"] = np.sin(2 * np.pi * dayofyear / 365.25)
    out["dayofyear_cos"] = np.cos(2 * np.pi * dayofyear / 365.25)

    # One-hot encoding kota secara eksplisit & deterministik
    for c in CITY_LIST:
        out[f"city_{c}"] = (out["city"] == c).astype(int)

    return out


def add_targets(df: pd.DataFrame, horizons: tuple[int, ...] = (1, 2, 3)) -> pd.DataFrame:
    """Add future target columns (ONLY for training/evaluation, NEVER for inference)."""
    out = df.copy()
    out = out.sort_values(["city", "date"]).reset_index(drop=True)
    grp = out.groupby("city", sort=False)

    for h in horizons:
        out[f"target_temp_h{h}"] = grp["temperature_2m_mean"].shift(-h)
        out[f"target_humidity_h{h}"] = grp["relative_humidity_2m_mean"].shift(-h)
        out[f"target_wind_h{h}"] = grp["wind_speed_10m_max"].shift(-h)
        out[f"target_precip_h{h}"] = grp["precipitation_sum"].shift(-h)
        out[f"target_is_rain_h{h}"] = (out[f"target_precip_h{h}"] >= RAIN_THRESHOLD_MM).astype(float)
        # Jaga agar baris yang target_precip_h nya NaN tetap NaN di target_is_rain_h
        out.loc[out[f"target_precip_h{h}"].isna(), f"target_is_rain_h{h}"] = np.nan

    return out


if __name__ == "__main__":
    # Self-test: pastikan Mode Training (5 kota) vs Mode Inference (14 hari, 1 kota) 100% IDENTIK!
    raw = pd.read_csv("ml/data/processed/weather_clean_5cities.csv")

    # 1. Mode Training (semua kota, 5 tahun)
    feat_train = build_features(raw)
    print(f"Total fitur (FEATURE_COLS): {len(FEATURE_COLS)}")
    print(f"Baris setelah drop NaN lag/rolling: {len(feat_train.dropna(subset=FEATURE_COLS))} / {len(feat_train)}")

    # 2. Mode Inference (ambil 14 hari terakhir Jakarta saja, tanpa kolom city/lat/lon)
    jkt_14d = (
        raw[raw["city"] == "Jakarta"]
        .sort_values("date")
        .tail(14)[["date", *RAW_WEATHER_COLS]]
        .copy()
    )
    feat_infer = build_features(jkt_14d, city="jakarta")  # sengaja lowercase untuk tes case-insensitive

    row_train = feat_train[feat_train["city"] == "Jakarta"].iloc[-1][FEATURE_COLS].astype(float)
    row_infer = feat_infer.iloc[-1][FEATURE_COLS].astype(float)

    assert row_infer.isna().sum() == 0, "Masih ada NaN pada baris terakhir inference!"
    assert np.allclose(row_train.values, row_infer.values, equal_nan=False), "MISMATCH antara training & inference!"
    print("SELF-TEST LULUS 100%! Fitur Training vs Inference identik tanpa NaN dan tanpa leakage.")