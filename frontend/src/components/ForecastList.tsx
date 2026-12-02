import type { ForecastDay, ModelInfo } from "../types/forecast";
import { HORIZONS, type Horizon } from "../lib/cities";
import { conditionMeta } from "../lib/weather";
import { fmtHumidity, fmtMm, fmtPercent, fmtWind, formatShortWeekday, relativeDayLabel } from "../lib/format";
import { useTempUnit } from "../lib/units";
import { Card, CardHeader } from "./Card";
import { IconDrop, IconWind, WeatherIcon } from "./Icons";

interface Props {
  days: ForecastDay[];
  today: string;
  modelInfo: ModelInfo;
  horizon: Horizon;
  onHorizonChange: (h: Horizon) => void;
  refreshing: boolean;
}

/** F-03: kartu prakiraan ML 1–3 hari. */
export function ForecastList({ days, today, modelInfo, horizon, onHorizonChange, refreshing }: Props) {
  return (
    <Card className="p-6" id="prakiraan" aria-busy={refreshing}>
      <CardHeader
        title={`Prakiraan ML ${horizon} Hari ke Depan`}
        subtitle={`Model ${modelInfo.name} v${modelInfo.version} · suhu rata-rata harian`}
        right={
          <div role="tablist" aria-label="Jumlah hari prakiraan" className="flex shrink-0 rounded-full border border-white/10 bg-white/5 p-1">
            {HORIZONS.map((h) => (
              <button
                key={h}
                role="tab"
                type="button"
                aria-selected={h === horizon}
                onClick={() => onHorizonChange(h)}
                className={`rounded-full px-3 py-1.5 text-xs transition sm:px-4 ${
                  h === horizon ? "bg-white/15 font-semibold text-ink" : "font-medium text-ink-muted hover:text-ink"
                }`}
              >
                {h} hari
              </button>
            ))}
          </div>
        }
      />

      <div className={`mt-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-3 transition-opacity ${refreshing ? "opacity-50" : ""}`}>
        {days.map((d, i) => (
          <DayCard key={d.date} day={d} today={today} highlighted={i === 0} />
        ))}
      </div>

      {!refreshing && days.length < horizon && (
        <p className="mt-4 text-xs text-ink-dim">
          Model baru mengirim {days.length} dari {horizon} hari yang diminta.
        </p>
      )}
    </Card>
  );
}

function DayCard({ day, today, highlighted }: { day: ForecastDay; today: string; highlighted: boolean }) {
  const { fmt } = useTempUnit();
  const meta = conditionMeta(day.weather_condition);
  return (
    <article
      className={`rounded-[20px] border p-4 ${highlighted ? "border-white/15 bg-white/[0.09]" : "border-white/[0.06] bg-white/[0.035]"}`}
    >
      <div className="flex items-start justify-between">
        <div>
          <h3 className="text-[13px] font-semibold text-ink">{relativeDayLabel(day.date, today)}</h3>
          <p className="mt-0.5 text-[11px] text-ink-muted">
            <span className="capitalize">{formatShortWeekday(day.date)}</span> · <time dateTime={day.date}>{day.date}</time>
          </p>
        </div>
        <WeatherIcon kind={meta.icon} size={44} title={meta.label} />
      </div>

      <div className="mt-1 flex items-baseline gap-3">
        <span className="text-[34px] font-medium text-ink">{fmt(day.temperature)}</span>
        <span className="text-xs font-medium text-ink/75">{meta.label}</span>
      </div>

      <div className="mt-3 flex justify-between text-[11px]">
        <span className="text-ink-muted">Peluang hujan</span>
        <span className="font-semibold text-chart-rain">
          {fmtPercent(day.rain_probability)} · {fmtMm(day.precipitation_mm)}
        </span>
      </div>
      <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-white/10">
        <div className="h-full rounded-full bg-chart-rain" style={{ width: fmtPercent(day.rain_probability) }} />
      </div>

      <div className="mt-3 flex gap-5 text-[11px] font-medium text-ink-muted">
        <span className="flex items-center gap-1.5" title="Kelembapan">
          <IconDrop size={14} /> {fmtHumidity(day.humidity)}
        </span>
        <span className="flex items-center gap-1.5" title="Kecepatan angin">
          <IconWind size={14} /> {fmtWind(day.wind_speed)}
        </span>
      </div>
    </article>
  );
}
