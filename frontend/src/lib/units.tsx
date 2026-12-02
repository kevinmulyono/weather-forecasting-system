import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";

/**
 * F-07 (bonus): toggle °C / °F. Konversi murni di frontend — API/JSON tetap °C.
 */
export type TempUnit = "C" | "F";

const STORAGE_KEY = "weather.tempUnit";

function readStored(): TempUnit {
  try {
    return localStorage.getItem(STORAGE_KEY) === "F" ? "F" : "C";
  } catch {
    return "C";
  }
}

interface TempUnitValue {
  unit: TempUnit;
  setUnit: (u: TempUnit) => void;
  /** Konversi nilai suhu °C ke satuan aktif. */
  t: (celsius: number) => number;
  /** Konversi selisih suhu (mis. MAE) ke satuan aktif. */
  tDelta: (celsiusDelta: number) => number;
  /** Format "28.7°" pada satuan aktif. */
  fmt: (celsius: number) => string;
  symbol: string;
}

const Ctx = createContext<TempUnitValue | null>(null);

export function TempUnitProvider({ children }: { children: ReactNode }) {
  const [unit, setUnitState] = useState<TempUnit>(readStored);

  const setUnit = useCallback((u: TempUnit) => {
    setUnitState(u);
    try {
      localStorage.setItem(STORAGE_KEY, u);
    } catch {
      /* abaikan: storage tidak tersedia */
    }
  }, []);

  const value = useMemo<TempUnitValue>(() => {
    const t = (c: number) => (unit === "F" ? Math.round((c * 9) / 5 * 10 + 320) / 10 : c);
    const tDelta = (d: number) => (unit === "F" ? (d * 9) / 5 : d);
    return { unit, setUnit, t, tDelta, fmt: (c: number) => `${t(c).toFixed(1)}°`, symbol: `°${unit}` };
  }, [unit, setUnit]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useTempUnit(): TempUnitValue {
  const v = useContext(Ctx);
  if (!v) throw new Error("useTempUnit harus dipakai di dalam <TempUnitProvider>");
  return v;
}
