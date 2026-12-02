import { useCallback, useEffect, useState } from "react";
import type { City, ForecastResponse, WeatherResponse } from "../types/forecast";
import { ApiError, fetchCities, fetchForecast, fetchWeather } from "../lib/api";
import { FALLBACK_CITIES } from "../lib/cities";

/* ---------------- resource generik ---------------- */

type Resource<T> =
  | { status: "loading"; data: T | null; error: null }
  | { status: "success"; data: T; error: null }
  | { status: "error"; data: null; error: Error };

function useResource<T>(load: (signal: AbortSignal) => Promise<T>, deps: unknown[], reloadKey: number): Resource<T> {
  const [state, setState] = useState<Resource<T>>({ status: "loading", data: null, error: null });

  useEffect(() => {
    const controller = new AbortController();
    // Pertahankan data lama selagi memuat ulang (mis. ganti horizon) — hanya tandai loading.
    setState((s) => ({ status: "loading", data: s.status === "success" ? s.data : null, error: null }));

    load(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setState({ status: "success", data, error: null });
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setState({ status: "error", data: null, error: err instanceof Error ? err : new Error(String(err)) });
      });

    return () => controller.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, reloadKey]);

  return state;
}

/* ---------------- GET /cities ---------------- */

/** Daftar kota dari API; kalau gagal pakai daftar cadangan 5 kota supaya UI tetap jalan. */
export function useCities(): { cities: City[]; fromApi: boolean } {
  const res = useResource((s) => fetchCities(s), [], 0);
  if (res.status === "success" && res.data.cities.length > 0) return { cities: res.data.cities, fromApi: true };
  return { cities: FALLBACK_CITIES, fromApi: false };
}

/* ---------------- dashboard: /weather + /forecast ---------------- */

export type DashboardState =
  | { status: "loading"; slow: boolean }
  | { status: "not_found"; error: ApiError }
  | { status: "error"; error: Error }
  | { status: "success"; weather: WeatherResponse; forecast: ForecastResponse; refreshingForecast: boolean };

/** Lama loading sebelum menampilkan pesan cold start. */
const SLOW_MS = 4000;

export function useDashboard(city: string, days: number): DashboardState & { retry: () => void } {
  const [reloadKey, setReloadKey] = useState(0);
  const retry = useCallback(() => setReloadKey((k) => k + 1), []);

  // Data hari ini/riwayat hanya bergantung pada kota; prakiraan bergantung pada kota + horizon.
  const weather = useResource((s) => fetchWeather(city, s), [city], reloadKey);
  const forecast = useResource((s) => fetchForecast(city, days, s), [city, days], reloadKey);

  const loading = weather.status === "loading" || forecast.status === "loading";
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    setSlow(false);
    if (!loading) return;
    const t = setTimeout(() => setSlow(true), SLOW_MS);
    return () => clearTimeout(t);
  }, [loading, city, reloadKey]);

  const err = weather.error ?? forecast.error;
  if (err) {
    if (err instanceof ApiError && err.kind === "not_found") return { status: "not_found", error: err, retry };
    return { status: "error", error: err, retry };
  }

  // Data kota baru belum ada → skeleton. Kalau hanya horizon yang berubah, tampilkan data lama.
  const w = weather.data;
  const f = forecast.data;
  const sameCity = (name?: string) => !!name && name.toLowerCase() === city.toLowerCase();
  if (w && f && sameCity(w.location.city) && sameCity(f.location.city)) {
    return { status: "success", weather: w, forecast: f, refreshingForecast: forecast.status === "loading", retry };
  }
  return { status: "loading", slow, retry };
}
