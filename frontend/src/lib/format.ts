/** Parse "YYYY-MM-DD" sebagai tanggal lokal (bukan UTC) supaya hari tidak bergeser. */
export function parseDate(date: string): Date {
  const [y, m, d] = date.split("-").map(Number);
  return new Date(y, m - 1, d);
}

const dayFmt = new Intl.DateTimeFormat("id-ID", { weekday: "long" });
const shortDayFmt = new Intl.DateTimeFormat("id-ID", { weekday: "short" });
const dateFmt = new Intl.DateTimeFormat("id-ID", { day: "numeric", month: "short" });

export const formatWeekday = (date: string) => dayFmt.format(parseDate(date));
export const formatShortWeekday = (date: string) => shortDayFmt.format(parseDate(date));
export const formatShortDate = (date: string) => dateFmt.format(parseDate(date));

/** Tanggal lengkap ("Kamis, 3 Desember 2026") pada zona waktu kota. */
export function formatFullDateInTz(now: Date, timeZone: string): string {
  return new Intl.DateTimeFormat("id-ID", { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone }).format(now);
}

/** Jam ("01.20") pada zona waktu kota. */
export function formatTimeInTz(now: Date, timeZone: string): string {
  return new Intl.DateTimeFormat("id-ID", { hour: "2-digit", minute: "2-digit", timeZone }).format(now);
}

/** "YYYY-MM-DD" hari ini pada zona waktu kota. */
export function todayInTz(timeZone: string, now = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", { year: "numeric", month: "2-digit", day: "2-digit", timeZone }).format(now);
}

/** Selisih hari antara dua tanggal "YYYY-MM-DD". */
export function dayDiff(date: string, from: string): number {
  return Math.round((parseDate(date).getTime() - parseDate(from).getTime()) / 86_400_000);
}

/** "Hari ini", "Besok", "Lusa", atau "+N hari" relatif terhadap tanggal hari ini kota (YYYY-MM-DD). */
export function relativeDayLabel(date: string, today: string): string {
  const diff = dayDiff(date, today);
  if (diff === 0) return "Hari ini";
  if (diff === 1) return "Besok";
  if (diff === 2) return "Lusa";
  if (diff > 2) return `+${diff} hari`;
  if (diff === -1) return "Kemarin";
  return formatWeekday(date);
}

export const fmtPercent = (p: number) => `${Math.round(p * 100)}%`;
export const fmtMm = (v: number) => `${v.toFixed(1)} mm`;
export const fmtWind = (v: number) => `${v.toFixed(1)} km/h`;
export const fmtPressure = (v: number) => `${v.toFixed(1)} hPa`;
export const fmtHumidity = (v: number) => `${Math.round(v)}%`;
