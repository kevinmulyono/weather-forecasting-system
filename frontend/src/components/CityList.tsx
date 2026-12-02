import type { City } from "../types/forecast";
import { tzLabel } from "../lib/cities";
import { Card, CardHeader } from "./Card";
import { IconPin } from "./Icons";

/** F-01: pilih salah satu dari 5 kota (daftar dari GET /cities). */
export function CityList({ cities, selected, onSelect }: { cities: City[]; selected: string; onSelect: (c: string) => void }) {
  return (
    <Card className="scroll-mt-6 p-6" id="kota">
      <CardHeader title="Pilih Kota" right={<span className="text-xs font-medium text-ink-muted">{cities.length} kota · Indonesia</span>} />
      <ul className="mt-4 flex flex-col gap-1">
        {cities.map((c) => {
          const active = c.city.toLowerCase() === selected.toLowerCase();
          return (
            <li key={c.city}>
              <button
                type="button"
                onClick={() => onSelect(c.city)}
                aria-pressed={active}
                className={`flex w-full items-center gap-3 rounded-xl border px-3 py-2.5 text-left text-[13px] transition ${
                  active
                    ? "border-white/10 bg-white/[0.08] font-semibold text-ink"
                    : "border-transparent font-medium text-ink-muted hover:bg-white/[0.04] hover:text-ink"
                }`}
              >
                <IconPin size={16} className={active ? "text-accent" : "text-ink-dim"} />
                <span className="flex-1">{c.city}</span>
                <span className="text-[11px] font-medium text-ink-dim">{tzLabel(c.timezone)}</span>
                {active && <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />}
              </button>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}
