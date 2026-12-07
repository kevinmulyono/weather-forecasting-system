import type { ForecastResponse, WeatherResponse } from "../types/forecast";
import { tzLabel } from "../lib/cities";
import { Card } from "./Card";
import { IconCpu } from "./Icons";

export function ModelInfoCard({ forecast, weather }: { forecast: ForecastResponse | null; weather: WeatherResponse }) {
  const { location } = weather;
  const days = forecast?.forecast ?? [];
  const items = [
    { label: "Model", value: forecast?.model_info.name ?? "–" },
    { label: "Versi", value: forecast?.model_info.version ?? "–" },
    { label: "Koordinat", value: `${location.latitude.toFixed(4)}, ${location.longitude.toFixed(4)}` },
    { label: "Zona waktu", value: `${location.timezone} (${tzLabel(location.timezone)})` },
    { label: "Rentang prakiraan", value: days.length ? `${days[0].date} → ${days[days.length - 1].date}` : "–" },
  ];

  return (
    <Card className="scroll-mt-6 p-6" id="tentang">
      <div className="flex flex-col gap-5 xl:flex-row xl:items-center">
        <div className="xl:w-72">
          <div className="flex items-center gap-2 text-[15px] font-semibold text-ink">
            <IconCpu size={20} className="text-accent" /> Info Model
          </div>
          <p className="mt-1 text-xs leading-relaxed text-ink-muted">
            Prediksi dibuat oleh model ML milik tim (bukan diteruskan dari API pihak ketiga). Data historis &amp; ringkasan harian dari
            Open-Meteo.
          </p>
        </div>
        <dl className="grid flex-1 grid-cols-2 gap-4 lg:grid-cols-5">
          {items.map((it) => (
            <div key={it.label} className="min-w-0 border-l border-white/10 pl-4">
              <dt className="text-[11px] font-medium text-ink-muted">{it.label}</dt>
              <dd className="mt-1 truncate text-sm font-semibold text-ink" title={it.value}>
                {it.value}
              </dd>
            </div>
          ))}
        </dl>
      </div>
      <p className="mt-5 border-t border-white/10 pt-4 text-[11px] leading-relaxed text-ink-dim">
        Kondisi cuaca: Hujan Lebat (peluang ≥ 50% &amp; ≥ 20 mm) · Hujan (peluang ≥ 50%) · Berawan (25–50%) · Cerah (&lt; 25%). Ringkasan
        hari ini memakai agregat harian Open-Meteo untuk hari berjalan, bukan observasi final 24 jam.
      </p>
    </Card>
  );
}
