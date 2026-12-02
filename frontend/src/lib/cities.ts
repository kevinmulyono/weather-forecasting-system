import type { City } from "../types/forecast";

/**
 * Daftar 5 kota terkunci (PRD Bagian 7). Daftar resmi dimuat dari GET /cities;
 * ini hanya cadangan kalau endpoint itu belum bisa dihubungi.
 */
export const FALLBACK_CITIES: City[] = [
  { city: "Jakarta", latitude: -6.2088, longitude: 106.8456, timezone: "Asia/Jakarta" },
  { city: "Bandung", latitude: -6.9175, longitude: 107.6191, timezone: "Asia/Jakarta" },
  { city: "Surabaya", latitude: -7.2575, longitude: 112.7521, timezone: "Asia/Jakarta" },
  { city: "Medan", latitude: 3.5952, longitude: 98.6722, timezone: "Asia/Jakarta" },
  { city: "Makassar", latitude: -5.1477, longitude: 119.4327, timezone: "Asia/Makassar" },
];

export const DEFAULT_CITY = "Jakarta";

/** Horizon prakiraan yang didukung API (days = 1–3). */
export const HORIZONS = [1, 2, 3] as const;
export type Horizon = (typeof HORIZONS)[number];

/** Label zona waktu Indonesia dari IANA timezone. */
export function tzLabel(timezone: string | undefined): string {
  switch (timezone) {
    case "Asia/Makassar":
      return "WITA";
    case "Asia/Jayapura":
      return "WIT";
    default:
      return "WIB";
  }
}

export function findCity(cities: City[], name: string): City | undefined {
  const n = name.trim().toLowerCase();
  return cities.find((c) => c.city.toLowerCase() === n);
}
