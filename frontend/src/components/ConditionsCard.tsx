import type { ReactNode } from "react";
import type { ForecastDay, ModelInfo, TodaySummary } from "../types/forecast";
import { conditionMeta, TONE_CLASS } from "../lib/weather";
import { fmtHumidity, fmtMm, fmtPercent, fmtWind, relativeDayLabel } from "../lib/format";
import { useTempUnit } from "../lib/units";
import { Card, CardHeader } from "./Card";
import { IconCpu, IconDrop, IconUmbrella, IconWind, WeatherIcon } from "./Icons";

/** Sorotan prediksi ML untuk hari berikutnya (t+1) dibanding ringkasan hari ini. */
export function NextDayCard({ day, today, refDate, modelInfo }: { day: ForecastDay; today: TodaySummary; refDate: string; modelInfo: ModelInfo }) {
  const { fmt, tDelta } = useTempUnit();
  const meta = conditionMeta(day.weather_condition);
  const delta = tDelta(day.temperature - today.temperature_mean);

  return (
    <Card className="flex flex-col p-6">
      <CardHeader
        title={`Prediksi ${relativeDayLabel(day.date, refDate)}`}
        subtitle={day.date}
        right={
          <span className={`whitespace-nowrap rounded-full border px-3 py-1 text-xs font-semibold ${TONE_CLASS[meta.tone]}`}>
            {meta.label}
          </span>
        }
      />

      <div className="mt-5 flex items-center gap-4">
        <WeatherIcon kind={meta.icon} size={56} title={meta.label} />
        <div>
          <p className="text-4xl font-medium text-ink">{fmt(day.temperature)}</p>
          <p className="mt-0.5 text-xs text-ink/70">
            {delta >= 0 ? "↑" : "↓"} {Math.abs(delta).toFixed(1)}° dari rata-rata data terbaru
          </p>
        </div>
      </div>

      {/* bar peluang hujan */}
      <div className="mt-5">
        <div className="flex justify-between text-xs">
          <span className="text-ink-muted">Peluang hujan</span>
          <span className="font-semibold text-chart-rain">{fmtPercent(day.rain_probability)}</span>
        </div>
        <div
          className="mt-2 h-2 overflow-hidden rounded-full bg-white/10"
          role="meter"
          aria-label="Peluang hujan"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(day.rain_probability * 100)}
        >
          <div className="h-full rounded-full bg-chart-rain" style={{ width: fmtPercent(day.rain_probability) }} />
        </div>
      </div>

      <div className="mt-5 grid grid-cols-3 gap-3 border-t border-white/10 pt-5">
        <Stat icon={<IconUmbrella size={16} />} value={fmtMm(day.precipitation_mm)} label="Curah hujan" />
        <Stat icon={<IconDrop size={16} />} value={fmtHumidity(day.humidity)} label="Kelembapan" />
        <Stat icon={<IconWind size={16} />} value={fmtWind(day.wind_speed)} label="Angin" />
      </div>

      <p className="mt-auto flex items-center gap-1.5 pt-4 text-[11px] text-ink-muted">
        <IconCpu size={14} className="text-accent" /> Dihitung oleh {modelInfo.name} v{modelInfo.version}
      </p>
    </Card>
  );
}

function Stat({ icon, value, label }: { icon: ReactNode; value: string; label: string }) {
  return (
    <div className="rounded-2xl border border-white/[0.06] bg-white/[0.04] p-3">
      <div className="text-ink-muted">{icon}</div>
      <p className="mt-2 text-sm font-semibold text-ink">{value}</p>
      <p className="text-[11px] text-ink-muted">{label}</p>
    </div>
  );
}
