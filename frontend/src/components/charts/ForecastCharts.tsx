import type { ReactElement } from "react";
import {
  Area,
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ForecastDay, HistoryPoint, TodaySummary } from "../../types/forecast";
import { formatShortDate } from "../../lib/format";
import { useTempUnit } from "../../lib/units";
import { Card, CardHeader } from "../Card";
import { IconChart } from "../Icons";

const AXIS = { fill: "#6B6E75", fontSize: 11 };
const GRID = "rgba(255,255,255,0.06)";
const C = {
  actual: "#7FB2E5",
  predicted: "#F28C3A",
  rain: "#5AA9F0",
  rainPred: "#F7A866",
  humidity: "#5BC98B",
};

/* ---------------- data gabungan: riwayat + hari ini + prakiraan ---------------- */

interface TrendRow {
  date: string;
  label: string;
  tempActual?: number;
  tempForecast?: number;
  precipActual?: number;
  precipForecast?: number;
  rainProb?: number;
  humActual?: number;
  humForecast?: number;
}

export interface TrendInput {
  history: HistoryPoint[];
  today: TodaySummary;
  forecast: ForecastDay[];
}

const val = (v: number | null | undefined) => (v === null || v === undefined ? undefined : v);

function buildTrend({ history, today, forecast }: TrendInput, t: (c: number) => number): TrendRow[] {
  const rows: TrendRow[] = history
    .filter((h) => h.date < today.date)
    .map((h) => ({
      date: h.date,
      label: formatShortDate(h.date),
      tempActual: h.actual_temperature === null ? undefined : t(h.actual_temperature),
      precipActual: val(h.actual_precipitation_mm),
      humActual: val(h.humidity),
    }));

  // Hari ini menyambung garis aktual dan garis prakiraan.
  const tToday = t(today.temperature_mean);
  rows.push({
    date: today.date,
    label: "Hari ini",
    tempActual: tToday,
    tempForecast: forecast.length ? tToday : undefined,
    precipActual: today.precipitation_mm,
    humActual: today.humidity,
    humForecast: forecast.length ? today.humidity : undefined,
  });

  for (const f of forecast) {
    rows.push({
      date: f.date,
      label: formatShortDate(f.date),
      tempForecast: t(f.temperature),
      precipForecast: f.precipitation_mm,
      rainProb: Math.round(f.rain_probability * 100),
      humForecast: f.humidity,
    });
  }
  return rows;
}

/* ---------------- tooltip ---------------- */

interface TooltipEntry {
  dataKey?: string | number;
  name?: string | number;
  value?: string | number;
  color?: string;
}

function ChartTooltip({
  active,
  payload,
  label,
  unit,
}: {
  active?: boolean;
  payload?: TooltipEntry[];
  label?: string | number;
  unit: Record<string, string>;
}) {
  if (!active || !payload?.length) return null;
  // Hindari duplikat titik sambung "Hari ini" (aktual & prakiraan bernilai sama).
  const seen = new Set<string>();
  const items = payload.filter((p) => {
    if (p.value === undefined || p.value === null) return false;
    const k = `${p.name}`;
    if (seen.has(k)) return false;
    seen.add(k);
    return true;
  });
  return (
    <div className="rounded-xl border border-white/10 bg-panel/95 px-3 py-2 text-xs shadow-xl backdrop-blur">
      <p className="mb-1 font-semibold text-ink">{label}</p>
      {items.map((p) => (
        <p key={String(p.dataKey)} className="flex items-center gap-2 text-ink-muted">
          <span className="h-2 w-2 rounded-full" style={{ background: p.color }} />
          {p.name}:{" "}
          <span className="font-semibold text-ink">
            {typeof p.value === "number" ? Number(p.value.toFixed(1)) : p.value}
            {unit[String(p.dataKey)] ?? ""}
          </span>
        </p>
      ))}
    </div>
  );
}

const legendStyle = { fontSize: 11, color: "#9B9DA3", paddingTop: 8 };

function ChartCard({ title, subtitle, label, children, id }: { title: string; subtitle: string; label: string; children: ReactElement; id?: string }) {
  return (
    <Card className="p-6" id={id}>
      <CardHeader title={title} subtitle={subtitle} />
      <div className="mt-4 h-64" role="img" aria-label={label}>
        <ResponsiveContainer width="100%" height="100%">
          {children}
        </ResponsiveContainer>
      </div>
    </Card>
  );
}

/* ---------------- F-04: grafik tren ---------------- */

export function TemperatureChart(input: TrendInput) {
  const { t, symbol } = useTempUnit();
  const rows = buildTrend(input, t);
  const temps = rows.flatMap((r) => [r.tempActual, r.tempForecast]).filter((v): v is number => v !== undefined);
  const min = Math.floor(Math.min(...temps) - 1);
  const max = Math.ceil(Math.max(...temps) + 1);

  return (
    <ChartCard
      title="Tren Suhu"
      subtitle={`Rata-rata harian · ${symbol} · aktual vs prakiraan ML`}
      label={`Grafik suhu: ${rows.map((r) => `${r.label} ${r.tempActual ?? r.tempForecast}${symbol}`).join(", ")}`}
    >
      <ComposedChart data={rows} margin={{ top: 12, right: 12, left: -8, bottom: 0 }}>
        <defs>
          <linearGradient id="tempFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={C.actual} stopOpacity={0.25} />
            <stop offset="100%" stopColor={C.actual} stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="label" tick={AXIS} axisLine={false} tickLine={false} interval="preserveStartEnd" minTickGap={14} />
        <YAxis domain={[min, max]} tick={AXIS} axisLine={false} tickLine={false} unit="°" width={44} />
        <Tooltip content={<ChartTooltip unit={{ tempActual: symbol, tempForecast: symbol }} />} cursor={{ stroke: "rgba(255,255,255,0.15)" }} />
        <Legend wrapperStyle={legendStyle} iconType="circle" iconSize={8} />
        <ReferenceLine x="Hari ini" stroke="rgba(255,255,255,0.25)" strokeDasharray="3 3" />
        <Area type="monotone" dataKey="tempActual" name="Aktual" stroke={C.actual} strokeWidth={2.2} fill="url(#tempFill)" dot={false} activeDot={{ r: 5 }} />
        <Line type="monotone" dataKey="tempForecast" name="Prakiraan ML" stroke={C.predicted} strokeWidth={2.5} strokeDasharray="6 4" dot={{ r: 4, fill: C.predicted, strokeWidth: 0 }} />
      </ComposedChart>
    </ChartCard>
  );
}

export function RainChart(input: TrendInput) {
  const rows = buildTrend(input, (c) => c);
  const maxMm = Math.max(5, ...rows.map((r) => r.precipActual ?? r.precipForecast ?? 0));

  return (
    <ChartCard
      title="Curah Hujan"
      subtitle="Batang: mm/hari · garis: peluang hujan prakiraan %"
      label={`Grafik curah hujan: ${rows.map((r) => `${r.label} ${r.precipActual ?? r.precipForecast} mm`).join("; ")}`}
    >
      <ComposedChart data={rows} margin={{ top: 12, right: 0, left: -8, bottom: 0 }}>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="label" tick={AXIS} axisLine={false} tickLine={false} interval="preserveStartEnd" minTickGap={14} />
        <YAxis yAxisId="mm" domain={[0, Math.ceil(maxMm)]} tick={AXIS} axisLine={false} tickLine={false} unit=" mm" width={52} />
        <YAxis yAxisId="p" orientation="right" domain={[0, 100]} tick={AXIS} axisLine={false} tickLine={false} unit="%" width={40} />
        <Tooltip
          content={<ChartTooltip unit={{ precipActual: " mm", precipForecast: " mm", rainProb: "%" }} />}
          cursor={{ fill: "rgba(255,255,255,0.04)" }}
        />
        <Legend wrapperStyle={legendStyle} iconType="circle" iconSize={8} />
        <Bar yAxisId="mm" dataKey="precipActual" name="Aktual" stackId="mm" fill={C.rain} radius={[6, 6, 0, 0]} maxBarSize={22} />
        <Bar yAxisId="mm" dataKey="precipForecast" name="Prakiraan ML" stackId="mm" fill={C.rainPred} radius={[6, 6, 0, 0]} maxBarSize={22} />
        <Line yAxisId="p" type="monotone" dataKey="rainProb" name="Peluang hujan" stroke="#F4F4F2" strokeWidth={1.8} strokeDasharray="4 3" dot={{ r: 3, fill: "#F4F4F2" }} />
      </ComposedChart>
    </ChartCard>
  );
}

export function HumidityChart(input: TrendInput) {
  const rows = buildTrend(input, (c) => c);
  return (
    <ChartCard
      title="Kelembapan"
      subtitle="Kelembapan relatif harian · %"
      label={`Grafik kelembapan: ${rows.map((r) => `${r.label} ${r.humActual ?? r.humForecast}%`).join(", ")}`}
    >
      <ComposedChart data={rows} margin={{ top: 12, right: 12, left: -8, bottom: 0 }}>
        <defs>
          <linearGradient id="humFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={C.humidity} stopOpacity={0.28} />
            <stop offset="100%" stopColor={C.humidity} stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke={GRID} vertical={false} />
        <XAxis dataKey="label" tick={AXIS} axisLine={false} tickLine={false} interval="preserveStartEnd" minTickGap={14} />
        <YAxis domain={[40, 100]} ticks={[40, 55, 70, 85, 100]} tick={AXIS} axisLine={false} tickLine={false} unit="%" width={50} />
        <Tooltip content={<ChartTooltip unit={{ humActual: "%", humForecast: "%" }} />} cursor={{ stroke: "rgba(255,255,255,0.15)" }} />
        <Legend wrapperStyle={legendStyle} iconType="circle" iconSize={8} />
        <ReferenceLine x="Hari ini" stroke="rgba(255,255,255,0.25)" strokeDasharray="3 3" />
        <Area type="monotone" dataKey="humActual" name="Aktual" stroke={C.humidity} strokeWidth={2.2} fill="url(#humFill)" dot={false} activeDot={{ r: 5 }} />
        <Line type="monotone" dataKey="humForecast" name="Prakiraan ML" stroke={C.predicted} strokeWidth={2.2} strokeDasharray="6 4" dot={{ r: 3.5, fill: C.predicted, strokeWidth: 0 }} />
      </ComposedChart>
    </ChartCard>
  );
}

/* ---------------- F-04: Actual vs Predicted ---------------- */

function errorStats(pairs: [number, number][]) {
  if (!pairs.length) return null;
  const abs = pairs.map(([a, p]) => Math.abs(a - p));
  const mae = abs.reduce((s, v) => s + v, 0) / abs.length;
  const rmse = Math.sqrt(abs.reduce((s, v) => s + v * v, 0) / abs.length);
  return { mae, rmse, n: pairs.length };
}

export function ActualVsPredictedChart({ history }: { history: HistoryPoint[] }) {
  const { t, tDelta, symbol } = useTempUnit();

  const tempPairs = history.filter((h) => h.actual_temperature !== null && h.predicted_temperature !== null);
  const rainPairs = history.filter((h) => h.actual_precipitation_mm !== null && h.predicted_precipitation_mm !== null);
  const enough = tempPairs.length >= 2 || rainPairs.length >= 2;

  const rows = history.map((h) => ({
    label: formatShortDate(h.date),
    actualTemp: h.actual_temperature === null ? undefined : t(h.actual_temperature),
    predTemp: h.predicted_temperature === null ? undefined : t(h.predicted_temperature),
    actualMm: val(h.actual_precipitation_mm),
    predMm: val(h.predicted_precipitation_mm),
  }));

  const tStats = errorStats(tempPairs.map((h) => [h.actual_temperature!, h.predicted_temperature!]));
  const rStats = errorStats(rainPairs.map((h) => [h.actual_precipitation_mm!, h.predicted_precipitation_mm!]));

  return (
    <Card className="scroll-mt-6 p-6" id="evaluasi">
      <CardHeader
        title="Aktual vs Prediksi"
        subtitle={`Kinerja model pada ${history.length} hari terakhir · suhu ${symbol} & curah hujan mm`}
      />

      {!enough ? (
        <div className="mt-5 flex flex-col items-center rounded-2xl border border-dashed border-white/10 px-6 py-12 text-center">
          <div className="grid h-14 w-14 place-items-center rounded-full border border-white/10 bg-white/5 text-ink-muted">
            <IconChart size={24} />
          </div>
          <p className="mt-4 text-sm font-semibold text-ink">Riwayat prediksi belum cukup</p>
          <p className="mt-1 max-w-sm text-xs leading-relaxed text-ink-muted">
            Grafik perbandingan muncul setelah ada minimal 2 hari data aktual dan prediksi. Data akan terisi otomatis setiap hari.
          </p>
        </div>
      ) : (
        <>
          <dl className="mt-5 grid grid-cols-2 gap-3 md:grid-cols-4">
            <Metric label="MAE suhu" value={tStats ? `${tDelta(tStats.mae).toFixed(2)}°` : "–"} />
            <Metric label="RMSE suhu" value={tStats ? `${tDelta(tStats.rmse).toFixed(2)}°` : "–"} />
            <Metric label="MAE hujan" value={rStats ? `${rStats.mae.toFixed(2)} mm` : "–"} />
            <Metric label="RMSE hujan" value={rStats ? `${rStats.rmse.toFixed(2)} mm` : "–"} />
          </dl>

          <div className="mt-5 grid gap-5 lg:grid-cols-2">
            <div className="h-60" role="img" aria-label="Grafik suhu aktual vs prediksi">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={rows} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
                  <CartesianGrid stroke={GRID} vertical={false} />
                  <XAxis dataKey="label" tick={AXIS} axisLine={false} tickLine={false} interval="preserveStartEnd" minTickGap={14} />
                  <YAxis
                    domain={[(min: number) => Math.floor(min - 1), (max: number) => Math.ceil(max + 1)]}
                    tick={AXIS}
                    axisLine={false}
                    tickLine={false}
                    unit="°"
                    width={44}
                    allowDecimals={false}
                  />
                  <Tooltip content={<ChartTooltip unit={{ actualTemp: symbol, predTemp: symbol }} />} cursor={{ stroke: "rgba(255,255,255,0.15)" }} />
                  <Legend wrapperStyle={legendStyle} iconType="circle" iconSize={8} />
                  <Line type="monotone" dataKey="actualTemp" name="Suhu aktual" stroke={C.actual} strokeWidth={2.2} dot={{ r: 2.5, fill: C.actual }} connectNulls />
                  <Line type="monotone" dataKey="predTemp" name="Suhu prediksi" stroke={C.predicted} strokeWidth={2.2} strokeDasharray="6 4" dot={{ r: 2.5, fill: C.predicted }} connectNulls />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
            <div className="h-60" role="img" aria-label="Grafik curah hujan aktual vs prediksi">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={rows} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
                  <CartesianGrid stroke={GRID} vertical={false} />
                  <XAxis dataKey="label" tick={AXIS} axisLine={false} tickLine={false} interval="preserveStartEnd" minTickGap={14} />
                  <YAxis tick={AXIS} axisLine={false} tickLine={false} unit=" mm" width={52} />
                  <Tooltip content={<ChartTooltip unit={{ actualMm: " mm", predMm: " mm" }} />} cursor={{ fill: "rgba(255,255,255,0.04)" }} />
                  <Legend wrapperStyle={legendStyle} iconType="circle" iconSize={8} />
                  <Bar dataKey="actualMm" name="Hujan aktual" fill={C.rain} radius={[4, 4, 0, 0]} maxBarSize={14} />
                  <Bar dataKey="predMm" name="Hujan prediksi" fill={C.rainPred} radius={[4, 4, 0, 0]} maxBarSize={14} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </div>
        </>
      )}
    </Card>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-white/[0.06] bg-white/[0.04] p-3">
      <dt className="text-[11px] font-medium text-ink-muted">{label}</dt>
      <dd className="mt-1 text-base font-semibold text-ink">{value}</dd>
    </div>
  );
}
