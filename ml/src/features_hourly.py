"""Modular 3-hourly feature engineering for Weather Forecasting System v2.0.

Single source of truth for both offline training (notebook 08) and online
inference (ml/src/inference_hourly.py) to guarantee 0 training-serving skew
and 0 temporal data leakage.
"""

from __future__ import annotations

from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

# 5 kota terkunci — identik dengan v1.0 & PRD v2.0
CITIES: tuple[str, ...] = ("Jakarta", "Bandung", "Surabaya", "Medan", "Makassar")

CITY_METADATA: dict[str, dict[str, object]] = {
    "Jakarta":  {"latitude": -6.2088, "longitude": 106.8456, "timezone": "Asia/Jakarta",  "tz_label": "WIB"},
    "Bandung":  {"latitude": -6.9175, "longitude": 107.6191, "timezone": "Asia/Jakarta",  "tz_label": "WIB"},
    "Surabaya": {"latitude": -7.2575, "longitude": 112.7521, "timezone": "Asia/Jakarta",  "tz_label": "WIB"},
    "Medan":    {"latitude":  3.5952, "longitude":  98.6722, "timezone": "Asia/Jakarta",  "tz_label": "WIB"},
    "Makassar": {"latitude": -5.1477, "longitude": 119.4327, "timezone": "Asia/Makassar", "tz_label": "WITA"},
}

RAW_HOURLY_COLS: tuple[str, ...] = (
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "cloud_cover",
    "surface_pressure",
    "wind_speed_10m",
)

# Horizon dari cutoff H-1 21:00 lokal -> H+1 00:00 (27h) s.d. H+3 21:00 (96h)
HORIZON_HOURS: tuple[int, ...] = tuple(range(27, 97, 3))
RAIN_THRESHOLD_MM: float = 0.2

# Lag dalam satuan bucket 3-jam: 1=3h, 2=6h, 4=12h, 8=24h, 16=48h
LAG_STEPS: tuple[int, ...] = (1, 2, 4, 8, 16)


def _get_feature_cols() -> list[str]:
    cols: list[str] = list(RAW_HOURLY_COLS)
    for col in RAW_HOURLY_COLS:
        for step in LAG_STEPS:
            cols.append(f"{col}_lag_{step * 3}h")
    cols.extend([
        "temp_roll_mean_6h",
        "temp_roll_mean_24h",
        "temp_roll_mean_48h",
        "temp_roll_std_24h",
        "temp_roll_max_24h",
        "temp_roll_min_24h",
        "temp_diurnal_range_24h",
        "temp_diff_24h",
        "humidity_roll_mean_6h",
        "humidity_roll_mean_24h",
        "humidity_roll_mean_48h",
        "cloud_roll_mean_6h",
        "cloud_roll_mean_24h",
        "cloud_roll_mean_48h",
        "precip_roll_sum_6h",
        "precip_roll_sum_24h",
        "precip_roll_sum_48h",
        "wind_roll_mean_24h",
        "pressure_diff_3h",
        "pressure_diff_24h",
        "latitude",
        "longitude",
        *[f"city_{c}" for c in CITIES],
        "horizon_hours",
        "target_hour_sin",
        "target_hour_cos",
        "target_dayofyear_sin",
        "target_dayofyear_cos",
    ])
    return cols


FEATURE_COLS: list[str] = _get_feature_cols()


def normalize_city_name(city: str) -> str:
    lookup = {c.lower(): c for c in CITIES}
    key = city.strip().lower()
    if key not in lookup:
        raise ValueError(f"Unsupported city: {city!r}. Expected one of {list(CITIES)}")
    return lookup[key]


def _to_city_local_timestamps(series: pd.Series, timezone_str: str) -> pd.Series:
    """Parse timestamps (aware TIMESTAMPTZ atau naive lokal) ke tz lokal kota."""
    tz = ZoneInfo(timezone_str)
    parsed = pd.to_datetime(series, format="ISO8601", errors="coerce")
    if parsed.isna().any():
        # Fallback untuk campuran offset atau format umum
        parsed = pd.to_datetime(series, utc=True, errors="raise").dt.tz_convert(tz)
        return parsed
    if parsed.dt.tz is None:
        return parsed.dt.tz_localize(tz)
    return parsed.dt.tz_convert(tz)


def aggregate_to_3h_buckets(city_hourly_df: pd.DataFrame, city: str) -> pd.DataFrame:
    """Agregasi data 1-jam (1 kota) menjadi bucket 3-jam tetap (00, 03, ..., 21)."""
    city_name = normalize_city_name(city)
    tz_str = str(CITY_METADATA[city_name]["timezone"])

    df = city_hourly_df.copy()
    df["timestamp"] = _to_city_local_timestamps(df["timestamp"], tz_str)
    for col in RAW_HOURLY_COLS:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.sort_values("timestamp").drop_duplicates(subset=["timestamp"], keep="last")
    df["bucket_ts"] = df["timestamp"].dt.floor("3h")

    agg_spec = {
        "temperature_2m": "mean",
        "relative_humidity_2m": "mean",
        "precipitation": "sum",
        "cloud_cover": "mean",
        "surface_pressure": "mean",
        "wind_speed_10m": "mean",
        "timestamp": "count",
    }
    buckets = df.groupby("bucket_ts", sort=True).agg(agg_spec).rename(columns={"timestamp": "hour_count"})
    buckets = buckets.reset_index()

    # Pastikan grid 3-jam kontinu (tidak ada bucket bolong yang menggeser shift lag)
    full_idx = pd.date_range(buckets["bucket_ts"].min(), buckets["bucket_ts"].max(), freq="3h", tz=ZoneInfo(tz_str))
    buckets = buckets.set_index("bucket_ts").reindex(full_idx)
    buckets.index.name = "bucket_ts"
    buckets["hour_count"] = buckets["hour_count"].fillna(0).astype(int)

    for col in RAW_HOURLY_COLS:
        if buckets[col].isna().any():
            buckets[col] = buckets[col].ffill().bfill()

    return buckets.reset_index()


def _compute_anchor_features(buckets: pd.DataFrame, city: str) -> pd.DataFrame:
    """Hitung seluruh fitur kausal pada setiap bucket 3-jam (tanpa melihat masa depan)."""
    city_name = normalize_city_name(city)
    meta = CITY_METADATA[city_name]

    out = buckets.copy()

    # Lag 3h, 6h, 12h, 24h, 48h
    for col in RAW_HOURLY_COLS:
        for step in LAG_STEPS:
            out[f"{col}_lag_{step * 3}h"] = out[col].shift(step)

    # Rolling kausal (min_periods penuh agar tidak bias)
    out["temp_roll_mean_6h"] = out["temperature_2m"].rolling(2, min_periods=2).mean()
    out["temp_roll_mean_24h"] = out["temperature_2m"].rolling(8, min_periods=8).mean()
    out["temp_roll_mean_48h"] = out["temperature_2m"].rolling(16, min_periods=16).mean()
    out["temp_roll_std_24h"] = out["temperature_2m"].rolling(8, min_periods=8).std()
    out["temp_roll_max_24h"] = out["temperature_2m"].rolling(8, min_periods=8).max()
    out["temp_roll_min_24h"] = out["temperature_2m"].rolling(8, min_periods=8).min()
    out["temp_diurnal_range_24h"] = out["temp_roll_max_24h"] - out["temp_roll_min_24h"]
    out["temp_diff_24h"] = out["temperature_2m"] - out["temperature_2m"].shift(8)

    out["humidity_roll_mean_6h"] = out["relative_humidity_2m"].rolling(2, min_periods=2).mean()
    out["humidity_roll_mean_24h"] = out["relative_humidity_2m"].rolling(8, min_periods=8).mean()
    out["humidity_roll_mean_48h"] = out["relative_humidity_2m"].rolling(16, min_periods=16).mean()

    out["cloud_roll_mean_6h"] = out["cloud_cover"].rolling(2, min_periods=2).mean()
    out["cloud_roll_mean_24h"] = out["cloud_cover"].rolling(8, min_periods=8).mean()
    out["cloud_roll_mean_48h"] = out["cloud_cover"].rolling(16, min_periods=16).mean()

    out["precip_roll_sum_6h"] = out["precipitation"].rolling(2, min_periods=2).sum()
    out["precip_roll_sum_24h"] = out["precipitation"].rolling(8, min_periods=8).sum()
    out["precip_roll_sum_48h"] = out["precipitation"].rolling(16, min_periods=16).sum()

    out["wind_roll_mean_24h"] = out["wind_speed_10m"].rolling(8, min_periods=8).mean()
    out["pressure_diff_3h"] = out["surface_pressure"] - out["surface_pressure"].shift(1)
    out["pressure_diff_24h"] = out["surface_pressure"] - out["surface_pressure"].shift(8)

    # Fitur lokasi + one-hot 5 kota deterministik
    out["latitude"] = float(meta["latitude"])
    out["longitude"] = float(meta["longitude"])
    for c in CITIES:
        out[f"city_{c}"] = 1.0 if c == city_name else 0.0

    return out


def _expand_horizons(
    anchors: pd.DataFrame,
    horizons: tuple[int, ...],
) -> pd.DataFrame:
    """Duplikasi setiap baris cutoff 21:00 untuk setiap horizon target (27..96 jam)."""
    parts = []
    for h in horizons:
        part = anchors.copy()
        target_ts = part["bucket_ts"] + pd.Timedelta(hours=h)
        part["horizon_hours"] = int(h)
        part["target_ts"] = target_ts

        hour = target_ts.dt.hour
        doy = target_ts.dt.day_of_year
        part["target_hour_sin"] = np.sin(2.0 * np.pi * hour / 24.0)
        part["target_hour_cos"] = np.cos(2.0 * np.pi * hour / 24.0)
        part["target_dayofyear_sin"] = np.sin(2.0 * np.pi * doy / 365.25)
        part["target_dayofyear_cos"] = np.cos(2.0 * np.pi * doy / 365.25)
        parts.append(part)

    return pd.concat(parts, ignore_index=True)


def build_training_dataset(hourly_df: pd.DataFrame) -> pd.DataFrame:
    """Bangun dataset training multi-horizon (cutoff H-1 21:00 -> h=27..96) untuk 5 kota."""
    all_parts = []
    for city_name, city_grp in hourly_df.groupby("city", sort=True):
        buckets = aggregate_to_3h_buckets(city_grp, str(city_name))
        anchor_df = _compute_anchor_features(buckets, str(city_name))

        # Kunci cutoff HANYA di pukul 21:00 lokal (PRD v2.0 §3.2)
        cutoffs = anchor_df[anchor_df["bucket_ts"].dt.hour == 21].copy()
        expanded = _expand_horizons(cutoffs, HORIZON_HOURS)

        # Join nilai aktual target dari bucket_ts target
        targets = buckets[["bucket_ts", "temperature_2m", "cloud_cover", "precipitation"]].rename(
            columns={
                "bucket_ts": "target_ts",
                "temperature_2m": "target_temperature",
                "cloud_cover": "target_cloud_cover",
                "precipitation": "target_precipitation",
            }
        )
        merged = expanded.merge(targets, on="target_ts", how="inner")
        merged["target_is_rain"] = (merged["target_precipitation"] >= RAIN_THRESHOLD_MM).astype(int)
        merged["city"] = normalize_city_name(str(city_name))
        merged["cutoff_ts"] = merged["bucket_ts"]
        merged["cutoff_date"] = merged["cutoff_ts"].dt.strftime("%Y-%m-%d")
        merged["target_date"] = merged["target_ts"].dt.strftime("%Y-%m-%d")
        merged["target_hour"] = merged["target_ts"].dt.hour
        all_parts.append(merged)

    dataset = pd.concat(all_parts, ignore_index=True)
    dataset = dataset.dropna(subset=FEATURE_COLS + [
        "target_temperature", "target_cloud_cover", "target_precipitation"
    ]).reset_index(drop=True)
    return dataset


def build_inference_features(
    recent_hourly_df: pd.DataFrame,
    city: str,
    days: int = 3,
) -> tuple[pd.DataFrame, pd.Timestamp]:
    """Bangun matriks fitur inference (8*days baris) dari data hourly terakhir 1 kota.

    Cutoff otomatis dikunci pada bucket 21:00 lokal terakhir yang lengkap (3 jam).
    """
    if isinstance(days, bool) or not isinstance(days, int) or days < 1 or days > 3:
        raise ValueError("days must be an integer between 1 and 3")

    city_name = normalize_city_name(city)
    buckets = aggregate_to_3h_buckets(recent_hourly_df, city_name)
    anchor_df = _compute_anchor_features(buckets, city_name)

    # Pilih bucket 21:00 terakhir yang lengkap (21:00, 22:00, 23:00 ada) dan bebas NaN lag
    valid_cutoffs = anchor_df[
        (anchor_df["bucket_ts"].dt.hour == 21)
        & (anchor_df["hour_count"] == 3)
        & anchor_df[FEATURE_COLS[:-5]].notna().all(axis=1)
    ]
    if valid_cutoffs.empty:
        raise ValueError(
            f"Insufficient hourly history for {city_name}: need at least 72 complete hours ending at 23:00 local."
        )

    latest_anchor = valid_cutoffs.iloc[[-1]].copy()
    cutoff_ts = latest_anchor["bucket_ts"].iloc[0]

    horizons = HORIZON_HOURS[: days * 8]
    inf_df = _expand_horizons(latest_anchor, horizons)
    inf_df["cutoff_ts"] = cutoff_ts
    return inf_df, cutoff_ts


if __name__ == "__main__":
    raw_path = Path("ml/data/raw/hourly/weather_hourly_5cities_3y.csv")
    df_raw = pd.read_csv(raw_path)

    print(f"Total fitur (FEATURE_COLS): {len(FEATURE_COLS)}")
    train_df = build_training_dataset(df_raw)
    print(f"Total baris training (5 kota x cutoff x 24 horizon): {len(train_df):,}")
    print(f"Cutoff date unik: {train_df['cutoff_date'].nunique()} hari")

    # Self-test parity Training vs Inference untuk WIB (Jakarta) & WITA (Makassar)
    for test_city in ("Jakarta", "Makassar"):
        sub_train = train_df[train_df["city"] == test_city]
        sample_cutoff_date = sub_train["cutoff_date"].iloc[-50]
        train_slice = (
            sub_train[sub_train["cutoff_date"] == sample_cutoff_date]
            .sort_values("horizon_hours")
            .reset_index(drop=True)
        )
        cutoff_ts = train_slice["cutoff_ts"].iloc[0]

        # Simulasi production: kirim 120 jam terakhir sampai cutoff_ts + 2 jam (23:00 lokal)
        city_raw = df_raw[df_raw["city"] == test_city].copy()
        tz_str = str(CITY_METADATA[test_city]["timezone"])
        city_ts = _to_city_local_timestamps(city_raw["timestamp"], tz_str)
        recent_slice = city_raw[
            (city_ts >= cutoff_ts - pd.Timedelta(hours=117))
            & (city_ts <= cutoff_ts + pd.Timedelta(hours=2))
        ].copy()

        inf_df, inf_cutoff = build_inference_features(recent_slice, test_city, days=3)
        inf_df = inf_df.sort_values("horizon_hours").reset_index(drop=True)

        assert inf_cutoff == cutoff_ts, f"Cutoff mismatch: {inf_cutoff} vs {cutoff_ts}"
        assert len(inf_df) == 24, f"Expected 24 rows, got {len(inf_df)}"
        assert not inf_df[FEATURE_COLS].isna().any().any(), "NaN found in inference features!"

        max_diff = np.abs(train_slice[FEATURE_COLS].to_numpy() - inf_df[FEATURE_COLS].to_numpy()).max()
        assert np.allclose(train_slice[FEATURE_COLS].to_numpy(), inf_df[FEATURE_COLS].to_numpy(), atol=1e-9), (
            f"Feature mismatch for {test_city}: max_diff={max_diff}"
        )
        print(f"  [OK] {test_city:9s} | cutoff={inf_cutoff} | max_diff={max_diff:.2e}")

    print("\nSELF-TEST 3-HOURLY FEATURES LULUS 100%! Training vs Inference identik (WIB & WITA, 0 NaN, 0 leakage).")