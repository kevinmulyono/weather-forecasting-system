import { useId, useMemo, useRef, useState } from "react";
import type { City, ModelInfo } from "../types/forecast";
import { tzLabel } from "../lib/cities";
import { formatFullDateInTz } from "../lib/format";
import { useTempUnit, type TempUnit } from "../lib/units";
import { IconPin, IconSearch } from "./Icons";

interface Props {
  city: string;
  cities: City[];
  timezone: string;
  onSelectCity: (city: string) => void;
  modelInfo: ModelInfo | null;
  modelStatus: "online" | "loading" | "offline";
}

export function Header({ city, cities, timezone, onSelectCity, modelInfo, modelStatus }: Props) {
  return (
    <header className="flex flex-col gap-4 xl:flex-row xl:items-center xl:justify-between">
      <div className="flex items-start gap-2">
        <IconPin size={20} className="mt-0.5 text-ink" />
        <div>
          <h1 className="text-base font-semibold text-ink">{city}, Indonesia</h1>
          <p className="text-xs text-ink-muted">
            {formatFullDateInTz(new Date(), timezone)} · {tzLabel(timezone)} · Data harian
          </p>
        </div>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <CitySearch cities={cities} onSelect={onSelectCity} />
        <div className="flex gap-3">
          <UnitToggle />
          <ModelBadge info={modelInfo} status={modelStatus} />
        </div>
      </div>
    </header>
  );
}

function CitySearch({ cities, onSelect }: { cities: City[]; onSelect: (c: string) => void }) {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const listId = useId();
  const inputRef = useRef<HTMLInputElement>(null);

  const results = useMemo(() => cities.filter((c) => c.city.toLowerCase().includes(q.trim().toLowerCase())), [q, cities]);

  const choose = (c: string) => {
    onSelect(c);
    setQ("");
    setOpen(false);
    inputRef.current?.blur();
  };

  return (
    <div className="relative sm:w-72">
      <label htmlFor={`${listId}-input`} className="sr-only">
        Cari kota
      </label>
      <div className="flex h-11 items-center gap-2 rounded-full border border-white/10 bg-white/[0.06] px-4 focus-within:border-white/25">
        <IconSearch size={18} className="text-ink-muted" />
        <input
          ref={inputRef}
          id={`${listId}-input`}
          role="combobox"
          aria-expanded={open}
          aria-controls={listId}
          aria-autocomplete="list"
          value={q}
          placeholder="Cari kota… (Bandung, Medan)"
          className="w-full bg-transparent text-[13px] text-ink placeholder:text-ink-dim focus:outline-none"
          onChange={(e) => {
            setQ(e.target.value);
            setOpen(true);
            setActive(0);
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 120)}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") setActive((a) => Math.min(a + 1, results.length - 1));
            if (e.key === "ArrowUp") setActive((a) => Math.max(a - 1, 0));
            if (e.key === "Enter") {
              e.preventDefault();
              const picked = results[active];
              if (picked) choose(picked.city);
            }
            if (e.key === "Escape") setOpen(false);
          }}
        />
      </div>
      {open && (
        <ul
          id={listId}
          role="listbox"
          className="absolute z-30 mt-2 w-full overflow-hidden rounded-2xl border border-white/10 bg-panel/95 py-1 shadow-2xl backdrop-blur"
        >
          {results.length === 0 ? (
            <li className="px-4 py-2.5 text-[13px] text-ink-muted">
              “{q}” belum didukung. Tersedia: {cities.map((c) => c.city).join(", ")}.
            </li>
          ) : (
            results.map((c, i) => (
              <li
                key={c.city}
                role="option"
                aria-selected={i === active}
                onMouseDown={(e) => {
                  e.preventDefault();
                  choose(c.city);
                }}
                onMouseEnter={() => setActive(i)}
                className={`flex cursor-pointer justify-between px-4 py-2.5 text-[13px] ${i === active ? "bg-white/10 text-ink" : "text-ink-muted"}`}
              >
                <span>{c.city}</span>
                <span className="text-[11px] text-ink-dim">{tzLabel(c.timezone)}</span>
              </li>
            ))
          )}
        </ul>
      )}
    </div>
  );
}

function UnitToggle() {
  const { unit, setUnit } = useTempUnit();
  const opts: TempUnit[] = ["C", "F"];
  return (
    <div role="radiogroup" aria-label="Satuan suhu" className="flex h-11 shrink-0 items-center rounded-full border border-white/10 bg-white/[0.06] p-1">
      {opts.map((u) => (
        <button
          key={u}
          type="button"
          role="radio"
          aria-checked={unit === u}
          onClick={() => setUnit(u)}
          className={`h-full rounded-full px-3 text-[13px] transition ${unit === u ? "bg-white/15 font-semibold text-ink" : "font-medium text-ink-muted hover:text-ink"}`}
        >
          °{u}
        </button>
      ))}
    </div>
  );
}

function ModelBadge({ info, status }: { info: ModelInfo | null; status: Props["modelStatus"] }) {
  const dot = status === "online" ? "bg-chart-green" : status === "loading" ? "bg-accent animate-pulse" : "bg-danger";
  const text = status === "loading" ? "Memuat model…" : info ? `Model ${info.name} v${info.version}` : "Model tidak tersedia";
  return (
    <div className="flex h-11 min-w-0 items-center gap-2.5 rounded-full border border-white/10 bg-white/[0.06] px-4 text-[13px] font-medium text-ink">
      <span className={`h-2 w-2 shrink-0 rounded-full ${dot}`} aria-hidden="true" />
      <span className="truncate">{text}</span>
    </div>
  );
}
