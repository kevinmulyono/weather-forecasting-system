import { useState } from "react";
import { useCities, useDashboard } from "./hooks/useForecast";
import { DEFAULT_CITY, findCity, tzLabel, type Horizon } from "./lib/cities";
import { isMockMode } from "./lib/api";
import { formatTimeInTz, todayInTz } from "./lib/format";
import { TempUnitProvider } from "./lib/units";
import { Sidebar, BottomNav } from "./components/Sidebar";
import { Header } from "./components/Header";
import { TodaySummaryCard } from "./components/HeroCard";
import { NextDayCard } from "./components/ConditionsCard";
import { ForecastList } from "./components/ForecastList";
import { CityList } from "./components/CityList";
import { ActualVsPredictedChart, HumidityChart, RainChart, TemperatureChart } from "./components/charts/ForecastCharts";
import { ModelInfoCard } from "./components/ModelInfoCard";
import { EmptyState, ErrorState, LoadingState } from "./components/States";
import { IconRefresh } from "./components/Icons";
import type { City, ForecastResponse, WeatherResponse } from "./types/forecast";

export default function App() {
  return (
    <TempUnitProvider>
      <Dashboard />
    </TempUnitProvider>
  );
}

function Dashboard() {
  const [city, setCity] = useState<string>(DEFAULT_CITY);
  const [horizon, setHorizon] = useState<Horizon>(3);
  const { cities } = useCities();
  const result = useDashboard(city, horizon);

  const timezone =
    (result.status === "success" ? result.weather.location.timezone : undefined) ?? findCity(cities, city)?.timezone ?? "Asia/Jakarta";
  const updatedAt = `${formatTimeInTz(new Date(), timezone)} ${tzLabel(timezone)}`;
  const modelStatus = result.status === "loading" ? "loading" : result.status === "success" ? "online" : "offline";

  return (
    <div className="mx-auto flex min-h-screen max-w-[1440px] gap-5 p-4 pb-28 md:p-6 lg:pb-6">
      <Sidebar updatedAt={updatedAt} />

      <main className="flex min-w-0 flex-1 flex-col gap-5">
        <Header
          city={city}
          cities={cities}
          timezone={timezone}
          onSelectCity={setCity}
          modelInfo={result.status === "success" ? (result.forecast?.model_info ?? null) : null}
          modelStatus={result.status === "success" && !result.forecast ? "offline" : modelStatus}
        />

        {isMockMode && (
          <p className="rounded-2xl border border-accent/30 bg-accent/10 px-4 py-2 text-xs text-accent-soft">
            Mode demo: menampilkan data contoh. Set <code>VITE_USE_MOCK=false</code> dan <code>VITE_API_BASE_URL</code> untuk memakai API asli.
          </p>
        )}

        {result.status === "loading" && <LoadingState city={city} slow={result.slow} />}

        {result.status === "error" && <ErrorState message={result.error.message} onRetry={result.retry} />}

        {result.status === "not_found" && <EmptyState city={city} cities={cities} onPick={setCity} message={result.error.message} />}

        {result.status === "success" && (
          <SuccessView
            weather={result.weather}
            forecast={result.forecast}
            forecastError={result.forecastError}
            refreshing={result.refreshingForecast}
            timezone={timezone}
            horizon={horizon}
            onHorizonChange={setHorizon}
            cities={cities}
            city={city}
            onSelectCity={setCity}
            onRetry={result.retry}
          />
        )}
      </main>

      <BottomNav />
    </div>
  );
}

interface SuccessProps {
  weather: WeatherResponse;
  forecast: ForecastResponse | null;
  forecastError: Error | null;
  refreshing: boolean;
  timezone: string;
  horizon: Horizon;
  onHorizonChange: (h: Horizon) => void;
  cities: City[];
  city: string;
  onSelectCity: (c: string) => void;
  onRetry: () => void;
}

function SuccessView({ weather, forecast, forecastError, refreshing, timezone, horizon, onHorizonChange, cities, city, onSelectCity, onRetry }: SuccessProps) {
  const days = forecast?.forecast ?? [];
  // Label "Besok/Lusa" relatif terhadap tanggal sebenarnya di zona waktu kota, bukan tanggal data terakhir.
  const realToday = todayInTz(timezone);
  const unavailable = <ForecastUnavailable message={forecastError?.message} onRetry={forecastError ? onRetry : undefined} />;

  return (
    <>
      <div className="grid gap-5 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <TodaySummaryCard today={weather.today} tz={tzLabel(timezone)} timezone={timezone} />
        </div>
        {forecast && days[0] ? <NextDayCard day={days[0]} today={weather.today} refDate={realToday} modelInfo={forecast.model_info} /> : unavailable}
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="lg:col-span-2">
          {forecast && days.length > 0 ? (
            <ForecastList
              days={days}
              today={realToday}
              modelInfo={forecast.model_info}
              horizon={horizon}
              onHorizonChange={onHorizonChange}
              refreshing={refreshing}
            />
          ) : (
            unavailable
          )}
        </div>
        <CityList cities={cities} selected={city} onSelect={onSelectCity} />
      </div>

      <div className="grid gap-5 xl:grid-cols-3">
        <TemperatureChart history={weather.recent_history} today={weather.today} forecast={days} />
        <RainChart history={weather.recent_history} today={weather.today} forecast={days} />
        <HumidityChart history={weather.recent_history} today={weather.today} forecast={days} />
      </div>

      <ActualVsPredictedChart history={weather.recent_history} />

      <ModelInfoCard forecast={forecast} weather={weather} />
    </>
  );
}

function ForecastUnavailable({ message, onRetry }: { message?: string; onRetry?: () => void }) {
  return (
    <div className="glass-card flex h-full flex-col items-center justify-center gap-3 p-6 text-center">
      <p className="text-[13px] font-semibold text-ink">Prakiraan ML belum tersedia</p>
      <p className="max-w-xs text-xs leading-relaxed text-ink-muted">{message ?? "Model belum mengirim prakiraan untuk kota ini."}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-4 py-2 text-xs font-semibold text-ink hover:bg-white/15"
        >
          <IconRefresh size={14} /> Coba lagi
        </button>
      )}
    </div>
  );
}
