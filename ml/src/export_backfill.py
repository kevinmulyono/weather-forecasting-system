"""Export 14-day historical ML predictions for the Actual vs Predicted dashboard chart.

Output columns strictly match backend/app/models/prediction.py (`public.predictions`)
so Backend (Izzan/Arkan) can seed historical predictions into PostgreSQL safely.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from ml.src.features import CITY_LIST, RAW_WEATHER_COLS
from ml.src.inference import load_model, predict

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DATA_PATH = ROOT_DIR / "ml/data/processed/weather_clean_5cities.csv"
DEFAULT_OUT_PATH = ROOT_DIR / "ml/data/processed/backfill_predictions_14d.csv"


def generate_backfill_rows(
    city_df: pd.DataFrame,
    city: str,
    n_days: int = 14,
    history_window: int = 14,
) -> list[dict[str, Any]]:
    """Generate out-of-sample predictions for the last `n_days` origin dates of a city.

    Requires at least `n_days + history_window` consecutive daily rows.
    """
    sub = city_df.copy()
    sub["date"] = pd.to_datetime(sub["date"])
    sub = sub.sort_values("date").reset_index(drop=True)

    if len(sub) < n_days + history_window:
        raise ValueError(
            f"Need at least {n_days + history_window} rows for {city}, got {len(sub)}."
        )

    rows: list[dict[str, Any]] = []
    # Origin date bergerak mundur dari hari terakhir - 1 (agar minimal t+1 punya nilai aktual!)
    start_idx = len(sub) - n_days - 1
    end_idx = len(sub) - 1  # eksklusif -> origin terakhir adalah H-1 dari akhir dataset

    for origin_idx in range(start_idx, end_idx):
        win = sub.iloc[origin_idx - history_window + 1 : origin_idx + 1][["date", *RAW_WEATHER_COLS]].copy()
        win["date"] = win["date"].dt.strftime("%Y-%m-%d")
        origin_date_str = win["date"].iloc[-1]

        res = predict(win, city=city, days=3)
        model_info = res["model_info"]

        for h, item in enumerate(res["forecast"], start=1):
            # Verifikasi constraint PostgreSQL Izzan: target_date == origin_date + horizon
            expected_target = (pd.Timestamp(origin_date_str) + pd.Timedelta(days=h)).strftime("%Y-%m-%d")
            assert item["date"] == expected_target, f"Date mismatch: {item['date']} != {expected_target}"

            rows.append(
                {
                    "city": res["location"]["city"],
                    "origin_date": origin_date_str,
                    "target_date": item["date"],
                    "horizon": h,
                    "model_name": model_info["name"],
                    "model_version": model_info["version"],
                    "temperature": item["temperature"],
                    "rain_probability": item["rain_probability"],
                    "precipitation_mm": item["precipitation_mm"],
                    "humidity": int(item["humidity"]),
                    "wind_speed": item["wind_speed"],
                    "weather_condition": item["weather_condition"],
                }
            )

    return rows


def export_backfill_csv(
    data_path: Path = DEFAULT_DATA_PATH,
    out_path: Path = DEFAULT_OUT_PATH,
    n_days: int = 14,
) -> pd.DataFrame:
    """Run backfill generation across all 5 locked cities and save to CSV."""
    load_model()
    df = pd.read_csv(data_path)

    all_rows: list[dict[str, Any]] = []
    for city in CITY_LIST:
        city_df = df[df["city"] == city]
        all_rows.extend(generate_backfill_rows(city_df, city=city, n_days=n_days))

    out_df = pd.DataFrame(all_rows)

    # Validasi akhir terhadap semua constraint tabel `public.predictions` Izzan
    assert len(out_df) == len(CITY_LIST) * n_days * 3
    assert out_df["horizon"].between(1, 3).all()
    assert out_df["rain_probability"].between(0.0, 1.0).all()
    assert (out_df["precipitation_mm"] >= 0.0).all()
    assert out_df["humidity"].between(0, 100).all()
    assert (out_df["wind_speed"] >= 0.0).all()
    assert out_df["weather_condition"].isin({"Heavy Rain", "Rainy", "Cloudy", "Clear"}).all()
    assert not out_df.duplicated(
        subset=["city", "origin_date", "horizon", "model_name", "model_version"]
    ).any()

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(out_path, index=False)
    return out_df


if __name__ == "__main__":
    result_df = export_backfill_csv()
    print(f"Backfill tersimpan: {DEFAULT_OUT_PATH} ({len(result_df)} baris)")
    print(
        f"Rentang origin_date: {result_df['origin_date'].min()} s.d. {result_df['origin_date'].max()}"
    )
    print(
        f"Rentang target_date: {result_df['target_date'].min()} s.d. {result_df['target_date'].max()}"
    )
    print("\nContoh 5 baris pertama:")
    print(result_df.head().to_string(index=False))