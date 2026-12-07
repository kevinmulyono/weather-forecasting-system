import type { ReactNode } from "react";
import type { TodaySummary } from "../types/forecast";
import { todayMeta } from "../lib/weather";
import { dayDiff, fmtHumidity, fmtMm, fmtPressure, fmtWind, formatShortDate, formatWeekday, todayInTz } from "../lib/format";
import { useTempUnit } from "../lib/units";
import { IconDrop, IconGauge, IconUmbrella, IconWind, WeatherIcon } from "./Icons";

/** F-02: Ringkasan Cuaca Hari Ini (data harian dari GET /weather/{city}). */
export function TodaySummaryCard({ today, tz, timezone }: { today: TodaySummary; tz: string; timezone: string }) {
  const { t, fmt, symbol } = useTempUnit();
  const meta = todayMeta(today.precipitation_mm);
  // Backend memakai data terakhir (maks. 14 hari lalu) kalau update harian belum jalan hari ini.
  const staleDays = dayDiff(todayInTz(timezone), today.date);
  const [whole, dec] = t(today.temperature_mean).toFixed(1).split(".");

  return (
    <section
      id="ringkasan"
      aria-label="Ringkasan Cuaca Hari Ini"
      className="relative scroll-mt-6 overflow-hidden rounded-card border border-white/10 bg-gradient-to-br from-[#3A3D42] via-[#202225] to-[#17181A] p-6 md:p-8"
    >
      {/* tekstur awan */}
      <div aria-hidden="true" className="pointer-events-none absolute inset-0">
        <div className="absolute -top-16 left-[35%] h-56 w-[28rem] rounded-full bg-[#8A8F97]/40 blur-3xl" />
        <div className="absolute right-[-4rem] top-10 h-52 w-96 rounded-full bg-[#6E737B]/40 blur-3xl" />
        <div className="absolute -bottom-20 left-10 h-52 w-[30rem] rounded-full bg-[#55595F]/40 blur-3xl" />
        <div className="absolute inset-0 bg-gradient-to-r from-bg/60 via-transparent to-bg/30" />
      </div>

      <div className="relative flex flex-col gap-6 md:flex-row md:justify-between">
        <div className="min-w-0">
          <h2 className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/10 px-3 py-1.5 text-xs font-medium text-ink">
            <span className={`h-2 w-2 rounded-full ${staleDays > 0 ? "bg-accent" : "bg-chart-green"}`} aria-hidden="true" />
            Ringkasan Cuaca Hari Ini
          </h2>
          {staleDays > 0 && (
            <p className="mt-2 text-[11px] font-medium text-accent-soft">
              Data terbaru per {today.date} ({staleDays} hari lalu) · menunggu update harian
            </p>
          )}

          <div className="mt-3 flex items-start" aria-label={`Suhu rata-rata ${fmt(today.temperature_mean)}${symbol.slice(1)}`}>
            <span className="text-[96px] font-light leading-none tracking-[-0.06em] text-ink md:text-[120px]">{whole}</span>
            <span className="mt-3 text-4xl font-light text-ink md:text-5xl">.{dec}°</span>
            <span className="ml-1 mt-4 text-lg text-ink-muted">{symbol.slice(1)}</span>
          </div>
          <p className="mt-1 text-xs font-medium text-ink-muted">Suhu rata-rata harian</p>

          <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-2 text-[15px] text-ink">
            <span>
              <span className="text-ink-muted">Maks </span>
              <span className="font-semibold">{fmt(today.temperature_max)}</span>
            </span>
            <span>
              <span className="text-ink-muted">Min </span>
              <span className="font-semibold">{fmt(today.temperature_min)}</span>
            </span>
            <span className="flex items-center gap-2">
              <WeatherIcon kind={meta.icon} size={26} title={meta.label} />
              <span className="text-ink/80">{meta.label}</span>
            </span>
          </div>
          <p className="mt-2 text-[13px] capitalize text-ink/60">
            {formatWeekday(today.date)}, {formatShortDate(today.date)} · {tz}
          </p>
        </div>

        <dl className="grid w-full grid-cols-2 gap-3 self-center md:w-[17rem]">
          <Stat icon={<IconDrop size={16} />} label="Kelembapan" value={fmtHumidity(today.humidity)} />
          <Stat icon={<IconWind size={16} />} label="Kecepatan angin" value={fmtWind(today.wind_speed)} />
          <Stat icon={<IconGauge size={16} />} label="Tekanan udara" value={fmtPressure(today.surface_pressure)} />
          <Stat icon={<IconUmbrella size={16} />} label="Curah hujan" value={fmtMm(today.precipitation_mm)} accent />
        </dl>
      </div>
    </section>
  );
}

function Stat({ icon, label, value, accent }: { icon: ReactNode; label: string; value: string; accent?: boolean }) {
  return (
    <div className="rounded-[18px] border border-white/10 bg-bg/45 p-3.5 backdrop-blur-md">
      <dt className="flex items-center gap-1.5 text-[11px] font-medium text-ink-muted">
        <span className={accent ? "text-chart-rain" : ""}>{icon}</span>
        {label}
      </dt>
      <dd className="mt-1.5 text-[15px] font-semibold text-ink">{value}</dd>
    </div>
  );
}
