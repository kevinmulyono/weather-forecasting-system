import type { CitiesResponse, City, ForecastDay, ForecastResponse, HistoryPoint, WeatherResponse } from "../types/forecast";
import { FALLBACK_CITIES } from "../lib/cities";
import { deriveCondition } from "../lib/weather";
import { parseDate, todayInTz } from "../lib/format";

/**
 * Data contoh untuk mode demo (VITE_USE_MOCK=true). Bentuknya persis kontrak PRD Bagian 7,
 * dibuat deterministik per kota & tanggal supaya tampilan stabil saat di-refresh.
 */

interface Climate {
  temp: number;
  humidity: number;
  wind: number;
  pressure: number;
  /** peluang hari hujan */
  wet: number;
}

const CLIMATE: Record<string, Climate> = {
  Jakarta: { temp: 28.2, humidity: 80, wind: 10.5, pressure: 1009.4, wet: 0.55 },
  Bandung: { temp: 23.0, humidity: 84, wind: 6.8, pressure: 927.6, wet: 0.65 },
  Surabaya: { temp: 28.8, humidity: 75, wind: 13.2, pressure: 1008.9, wet: 0.4 },
  Medan: { temp: 26.9, humidity: 83, wind: 7.9, pressure: 1009.9, wet: 0.6 },
  Makassar: { temp: 27.6, humidity: 81, wind: 14.1, pressure: 1009.1, wet: 0.5 },
};

const MODEL_INFO = { name: "LightGBM", version: "1.0" };
const HISTORY_DAYS = 14;

function hash(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return h >>> 0;
}

/** Angka acak 0–1 yang selalu sama untuk kunci yang sama. */
function rand(...key: (string | number)[]): number {
  let x = hash(key.join("|"));
  x ^= x << 13;
  x ^= x >>> 17;
  x ^= x << 5;
  return (x >>> 0) / 4294967296;
}

const r1 = (v: number) => Math.round(v * 10) / 10;

function addDays(date: string, n: number): string {
  const d = parseDate(date);
  d.setDate(d.getDate() + n);
  const p = (x: number) => String(x).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

/** Kondisi "sebenarnya" untuk satu kota pada satu tanggal. */
function truth(city: string, date: string) {
  const c = CLIMATE[city];
  const dayOfYear = parseDate(date).getTime() / 86_400_000;
  const wave = Math.sin(dayOfYear / 4.3 + hash(city) % 7) * 0.9;
  const wetDay = rand(city, date, "wet") < c.wet;
  const precip = wetDay ? r1(1 + Math.pow(rand(city, date, "mm"), 1.8) * 34) : r1(rand(city, date, "drizzle") * 0.6);
  const temp = r1(c.temp + wave + (rand(city, date, "t") - 0.5) * 1.6 - (precip > 10 ? 0.8 : 0));
  const humidity = Math.round(Math.min(97, c.humidity + (wetDay ? 5 : -3) + (rand(city, date, "h") - 0.5) * 6));
  const wind = r1(Math.max(2, c.wind + (rand(city, date, "w") - 0.5) * 6));
  const pressure = r1(c.pressure + (rand(city, date, "p") - 0.5) * 3);
  return { temp, precip, humidity, wind, pressure, wetDay };
}

function cityToday(city: City): string {
  return todayInTz(city.timezone);
}

export function mockCities(): CitiesResponse {
  return { cities: FALLBACK_CITIES };
}

export function mockWeather(city: City): WeatherResponse {
  const today = cityToday(city);
  const now = truth(city.city, today);

  const recent_history: HistoryPoint[] = [];
  for (let i = HISTORY_DAYS; i >= 1; i--) {
    const date = addDays(today, -i);
    const a = truth(city.city, date);
    recent_history.push({
      date,
      actual_temperature: a.temp,
      predicted_temperature: r1(a.temp + (rand(city.city, date, "pt") - 0.5) * 2.0),
      actual_precipitation_mm: a.precip,
      predicted_precipitation_mm: r1(Math.max(0, a.precip * (0.65 + rand(city.city, date, "pm") * 0.7) + (rand(city.city, date, "pn") - 0.6) * 3)),
      humidity: a.humidity,
    });
  }

  return {
    location: { city: city.city, latitude: city.latitude, longitude: city.longitude, timezone: city.timezone },
    today: {
      date: today,
      temperature_mean: now.temp,
      temperature_max: r1(now.temp + 2.6 + rand(city.city, today, "mx") * 1.2),
      temperature_min: r1(now.temp - 2.2 - rand(city.city, today, "mn") * 1.0),
      precipitation_mm: now.precip,
      humidity: now.humidity,
      wind_speed: now.wind,
      surface_pressure: now.pressure,
    },
    recent_history,
  };
}

export function mockForecast(city: City, days: number): ForecastResponse {
  const today = cityToday(city);
  const forecast: ForecastDay[] = [];
  for (let i = 1; i <= days; i++) {
    const date = addDays(today, i);
    const a = truth(city.city, date);
    const rain_probability = Math.round((a.wetDay ? 0.5 + rand(city.city, date, "rp") * 0.42 : 0.05 + rand(city.city, date, "rp") * 0.42) * 100) / 100;
    const precipitation_mm = rain_probability >= 0.5 ? a.precip : r1(Math.min(a.precip, 0.9));
    forecast.push({
      date,
      temperature: a.temp,
      rain_probability,
      precipitation_mm,
      humidity: a.humidity,
      wind_speed: a.wind,
      weather_condition: deriveCondition(rain_probability, precipitation_mm),
    });
  }
  return {
    location: { city: city.city, latitude: city.latitude, longitude: city.longitude },
    forecast,
    model_info: MODEL_INFO,
  };
}
