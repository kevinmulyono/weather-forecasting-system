import type {
  CitiesResponse,
  City,
  ForecastDay,
  ForecastResponse,
  HistoryPoint,
  TodaySummary,
  WeatherResponse,
} from "../types/forecast";
import { mockCities, mockForecast, mockWeather } from "../data/mockForecast";
import { FALLBACK_CITIES, findCity } from "./cities";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ?? "";
const USE_MOCK = (import.meta.env.VITE_USE_MOCK as string | undefined) === "true" || !API_BASE_URL;
/** Free tier (Render/Railway) bisa butuh 30–60 detik untuk bangun dari sleep. */
const TIMEOUT_MS = 70_000;

export const isMockMode = USE_MOCK;

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly kind: "not_found" | "network" | "timeout" | "server" | "unavailable" | "invalid",
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/* ---------------- validasi ringan sesuai kontrak ---------------- */

const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const isNumOrNull = (v: unknown) => v === null || isNum(v);
const isDate = (v: unknown): v is string => typeof v === "string" && /^\d{4}-\d{2}-\d{2}$/.test(v);
const isObj = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object";

const invalid = (what: string) => new ApiError(`Format data ${what} dari server tidak sesuai kontrak.`, "invalid");
const byDate = <T extends { date: string }>(a: T, b: T) => a.date.localeCompare(b.date);

function isCity(x: unknown): x is City {
  return isObj(x) && typeof x.city === "string" && isNum(x.latitude) && isNum(x.longitude) && typeof x.timezone === "string";
}

function isLocation(x: unknown): boolean {
  return isObj(x) && typeof x.city === "string" && isNum(x.latitude) && isNum(x.longitude);
}

function isToday(x: unknown): x is TodaySummary {
  return (
    isObj(x) &&
    isDate(x.date) &&
    isNum(x.temperature_mean) &&
    isNum(x.temperature_max) &&
    isNum(x.temperature_min) &&
    isNum(x.precipitation_mm) &&
    isNum(x.humidity) &&
    isNum(x.wind_speed) &&
    isNum(x.surface_pressure)
  );
}

function isHistoryPoint(x: unknown): x is HistoryPoint {
  return (
    isObj(x) &&
    isDate(x.date) &&
    isNumOrNull(x.actual_temperature) &&
    isNumOrNull(x.predicted_temperature) &&
    isNumOrNull(x.actual_precipitation_mm) &&
    isNumOrNull(x.predicted_precipitation_mm) &&
    isNumOrNull(x.humidity ?? null)
  );
}

function isForecastDay(x: unknown): x is ForecastDay {
  return (
    isObj(x) &&
    isDate(x.date) &&
    isNum(x.temperature) &&
    isNum(x.rain_probability) &&
    isNum(x.precipitation_mm) &&
    isNum(x.humidity) &&
    isNum(x.wind_speed) &&
    typeof x.weather_condition === "string"
  );
}

export function parseCities(data: unknown): CitiesResponse {
  if (!isObj(data) || !Array.isArray(data.cities) || !data.cities.every(isCity)) throw invalid("/cities");
  return { cities: data.cities };
}

export function parseWeather(data: unknown): WeatherResponse {
  if (!isObj(data) || !isLocation(data.location) || !isToday(data.today)) throw invalid("/weather");
  const history = data.recent_history ?? [];
  if (!Array.isArray(history) || !history.every(isHistoryPoint)) throw invalid("/weather");
  const loc = data.location as WeatherResponse["location"];
  return {
    location: { ...loc, timezone: typeof loc.timezone === "string" ? loc.timezone : "Asia/Jakarta" },
    today: data.today,
    recent_history: history.map((h) => ({ ...h, humidity: h.humidity ?? null })).sort(byDate),
  };
}

export function parseForecast(data: unknown): ForecastResponse {
  const ok =
    isObj(data) &&
    isLocation(data.location) &&
    Array.isArray(data.forecast) &&
    data.forecast.every(isForecastDay) &&
    isObj(data.model_info) &&
    typeof data.model_info.name === "string" &&
    typeof data.model_info.version === "string";
  if (!ok) throw invalid("/forecast");
  const x = data as unknown as ForecastResponse;
  return { ...x, forecast: [...x.forecast].sort(byDate) };
}

/* ---------------- HTTP ---------------- */

async function getJson(path: string, signal?: AbortSignal): Promise<unknown> {
  const controller = new AbortController();
  let timedOut = false;
  const timeout = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, TIMEOUT_MS);
  const onAbort = () => controller.abort();
  signal?.addEventListener("abort", onAbort);

  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, { signal: controller.signal, headers: { Accept: "application/json" } });
  } catch (err) {
    if (signal?.aborted) throw err;
    if (timedOut) throw new ApiError("Server terlalu lama merespons. Mungkin sedang bangun (cold start) — coba lagi sebentar.", "timeout");
    throw new ApiError("Tidak dapat terhubung ke server. Periksa koneksi atau coba lagi.", "network");
  } finally {
    clearTimeout(timeout);
    signal?.removeEventListener("abort", onAbort);
  }

  // Pesan backend kadang berbahasa Inggris ("Unsupported city"), jadi 404 memakai pesan sendiri.
  if (res.status === 404 || res.status === 400) {
    throw new ApiError("Kota ini tidak didukung. Pilih salah satu dari 5 kota yang tersedia.", "not_found");
  }
  if (res.status === 422) throw new ApiError(await errorDetail(res, "Parameter permintaan tidak valid."), "invalid");
  // 503 = server hidup tetapi data/database belum siap (mis. data cuaca belum di-update hari ini).
  if (res.status === 503) {
    throw new ApiError(await errorDetail(res, "Data cuaca sementara belum tersedia. Coba lagi beberapa saat lagi."), "unavailable");
  }
  if (!res.ok) throw new ApiError(`Server mengembalikan error (${res.status}).`, "server");

  try {
    return await res.json();
  } catch {
    throw new ApiError("Respons server bukan JSON yang valid.", "invalid");
  }
}

/** Ambil pesan `detail` gaya FastAPI kalau ada. */
async function errorDetail(res: Response, fallback: string): Promise<string> {
  try {
    const body: unknown = await res.json();
    if (isObj(body) && typeof body.detail === "string") {
      // Pesan internal berbahasa Inggris tidak ditampilkan ke pengguna.
      return /\b(the|has|not|unable|insufficient|invalid)\b/i.test(body.detail) ? fallback : body.detail;
    }
  } catch {
    /* abaikan */
  }
  return fallback;
}

function mockDelay<T>(make: () => T, signal?: AbortSignal, ms = 700): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const t = setTimeout(() => {
      try {
        resolve(make());
      } catch (e) {
        reject(e);
      }
    }, ms);
    signal?.addEventListener("abort", () => {
      clearTimeout(t);
      reject(new DOMException("Aborted", "AbortError"));
    });
  });
}

function mockCity(name: string): City {
  const c = findCity(FALLBACK_CITIES, name);
  if (!c) throw new ApiError(`Kota "${name}" tidak tersedia. Pilih salah satu dari 5 kota yang didukung.`, "not_found");
  return c;
}

/* ---------------- endpoint ---------------- */

/** GET /cities */
export function fetchCities(signal?: AbortSignal): Promise<CitiesResponse> {
  if (USE_MOCK) return mockDelay(() => parseCities(mockCities()), signal, 200);
  return getJson("/cities", signal).then(parseCities);
}

/** GET /weather/{city} — ringkasan hari ini + riwayat grafik */
export function fetchWeather(city: string, signal?: AbortSignal): Promise<WeatherResponse> {
  if (USE_MOCK) return mockDelay(() => parseWeather(mockWeather(mockCity(city))), signal);
  return getJson(`/weather/${encodeURIComponent(city)}`, signal).then(parseWeather);
}

/** GET /forecast?city=&days= — output model ML */
export function fetchForecast(city: string, days: number, signal?: AbortSignal): Promise<ForecastResponse> {
  if (USE_MOCK) return mockDelay(() => parseForecast(mockForecast(mockCity(city), days)), signal);
  return getJson(`/forecast?${new URLSearchParams({ city, days: String(days) })}`, signal).then(parseForecast);
}
