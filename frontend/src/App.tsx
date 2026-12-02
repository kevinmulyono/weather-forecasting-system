import { useState } from "react";
import { useCities, useDashboard } from "./hooks/useForecast";
import { DEFAULT_CITY, findCity, tzLabel, type Horizon } from "./lib/cities";
import { isMockMode } from "./lib/api";
import { formatTimeInTz } from "./lib/format";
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
          modelInfo={result.status === "success" ? result.forecast.model_info : null}
          modelStatus={modelStatus}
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
          <>
            <div className="grid gap-5 lg:grid-cols-3">
              <div className="lg:col-span-2">
                <TodaySummaryCard today={result.weather.today} tz={tzLabel(timezone)} />
              </div>
              {result.forecast.forecast[0] ? (
                <NextDayCard day={result.forecast.forecast[0]} today={result.weather.today} modelInfo={result.forecast.model_info} />
              ) : (
                <EmptyForecastNote />
              )}
            </div>

            <div className="grid gap-5 lg:grid-cols-3">
              <div className="lg:col-span-2">
                {result.forecast.forecast.length > 0 ? (
                  <ForecastList
                    days={result.forecast.forecast}
                    today={result.weather.today.date}
                    modelInfo={result.forecast.model_info}
                    horizon={horizon}
                    onHorizonChange={setHorizon}
                    refreshing={result.refreshingForecast}
                  />
                ) : (
                  <EmptyForecastNote />
                )}
              </div>
              <CityList cities={cities} selected={city} onSelect={setCity} />
            </div>

            <div className="grid gap-5 xl:grid-cols-3">
              <TemperatureChart history={result.weather.recent_history} today={result.weather.today} forecast={result.forecast.forecast} />
              <RainChart history={result.weather.recent_history} today={result.weather.today} forecast={result.forecast.forecast} />
              <HumidityChart history={result.weather.recent_history} today={result.weather.today} forecast={result.forecast.forecast} />
            </div>

            <ActualVsPredictedChart history={result.weather.recent_history} />

            <ModelInfoCard forecast={result.forecast} weather={result.weather} />
          </>
        )}
      </main>

      <BottomNav />
    </div>
  );
}

function EmptyForecastNote() {
  return (
    <div className="glass-card flex h-full items-center justify-center p-6 text-center text-xs text-ink-muted">
      Model belum mengirim prakiraan untuk kota ini.
    </div>
  );
}
