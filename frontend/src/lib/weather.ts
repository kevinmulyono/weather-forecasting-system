import type { WeatherCondition } from "../types/forecast";

export type WeatherIconKind = "sun" | "partly" | "cloud" | "rain" | "heavy";
export type Tone = "low" | "mid" | "high" | "severe";

interface ConditionMeta {
  label: string;
  icon: WeatherIconKind;
  tone: Tone;
}

/** 4 kondisi tetap dari model (PRD Bagian 6) → label Bahasa Indonesia + ikon. */
const MAP: Record<string, ConditionMeta> = {
  "heavy rain": { label: "Hujan Lebat", icon: "heavy", tone: "severe" },
  rainy: { label: "Hujan", icon: "rain", tone: "high" },
  cloudy: { label: "Berawan", icon: "cloud", tone: "mid" },
  clear: { label: "Cerah", icon: "sun", tone: "low" },
};

export function conditionMeta(condition: WeatherCondition): ConditionMeta {
  return MAP[condition.trim().toLowerCase()] ?? { label: condition, icon: "cloud", tone: "mid" };
}

/**
 * Aturan penentuan weather_condition (sama dengan ml/src/inference.py).
 * Dipakai oleh data mock; di produksi nilainya datang dari API.
 */
export function deriveCondition(rainProbability: number, precipitationMm: number): WeatherCondition {
  if (rainProbability >= 0.5) return precipitationMm >= 20 ? "Heavy Rain" : "Rainy";
  if (rainProbability >= 0.25) return "Cloudy";
  return "Clear";
}

/**
 * Ringkasan hari ini tidak punya rain_probability/weather_condition di kontrak,
 * jadi ikonnya hanya diturunkan dari curah hujan (ambang hujan >= 1.0 mm, sama dengan model).
 */
export function todayMeta(precipitationMm: number): { label: string; icon: WeatherIconKind } {
  if (precipitationMm >= 20) return { label: "Hujan lebat", icon: "heavy" };
  if (precipitationMm >= 1) return { label: "Hujan", icon: "rain" };
  return { label: "Tanpa hujan berarti", icon: "partly" };
}

export const TONE_CLASS: Record<Tone, string> = {
  severe: "border-danger/50 bg-danger/15 text-danger",
  high: "border-accent/50 bg-accent/15 text-accent-soft",
  mid: "border-chart-rain/40 bg-chart-rain/10 text-chart-rain",
  low: "border-chart-green/40 bg-chart-green/10 text-chart-green",
};
