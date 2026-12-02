/**
 * Tipe data mengikuti KONTRAK API di PRD v0.2 Bagian 7 (jangan diubah sepihak).
 * Satuan: suhu °C, hujan mm, kelembapan %, angin km/h, tekanan hPa, tanggal YYYY-MM-DD.
 */

/* ---------- GET /cities ---------- */

export interface City {
  city: string;
  latitude: number;
  longitude: number;
  /** IANA timezone, mis. "Asia/Jakarta" atau "Asia/Makassar" */
  timezone: string;
}

export interface CitiesResponse {
  cities: City[];
}

/* ---------- GET /weather/{city} ---------- */

export interface Location {
  city: string;
  latitude: number;
  longitude: number;
  /** Ada di /weather, tidak ada di /forecast */
  timezone?: string;
}

/** Ringkasan Cuaca Hari Ini (data harian / daily dari Open-Meteo + cache PostgreSQL). */
export interface TodaySummary {
  date: string;
  /** °C */
  temperature_mean: number;
  /** °C */
  temperature_max: number;
  /** °C */
  temperature_min: number;
  /** mm */
  precipitation_mm: number;
  /** % */
  humidity: number;
  /** km/h */
  wind_speed: number;
  /** hPa */
  surface_pressure: number;
}

/** Satu hari riwayat untuk grafik tren & Actual vs Predicted. Nilai bisa null jika belum ada / belum di-backfill. */
export interface HistoryPoint {
  date: string;
  actual_temperature: number | null;
  predicted_temperature: number | null;
  actual_precipitation_mm: number | null;
  predicted_precipitation_mm: number | null;
  humidity: number | null;
}

export interface WeatherResponse {
  location: Location & { timezone: string };
  today: TodaySummary;
  recent_history: HistoryPoint[];
}

/* ---------- GET /forecast?city=&days= ---------- */

/** 4 kondisi tetap dari ml/src/inference.py. String lain tetap diterima (fallback). */
export type KnownWeatherCondition = "Heavy Rain" | "Rainy" | "Cloudy" | "Clear";
export type WeatherCondition = KnownWeatherCondition | (string & {});

export interface ForecastDay {
  /** Format YYYY-MM-DD */
  date: string;
  /** °C */
  temperature: number;
  /** 0–1 */
  rain_probability: number;
  /** mm */
  precipitation_mm: number;
  /** % */
  humidity: number;
  /** km/h */
  wind_speed: number;
  weather_condition: WeatherCondition;
}

export interface ModelInfo {
  name: string;
  version: string;
}

export interface ForecastResponse {
  location: Location;
  forecast: ForecastDay[];
  model_info: ModelInfo;
}
