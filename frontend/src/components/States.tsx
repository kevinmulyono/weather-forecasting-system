import type { City } from "../types/forecast";
import { Card } from "./Card";
import { IconAlert, IconRefresh, IconSearch } from "./Icons";

const Sk = ({ className }: { className: string }) => <div className={`animate-pulse rounded-xl bg-white/[0.07] ${className}`} />;

/** F-05: skeleton + pesan ramah cold start. */
export function LoadingState({ city, slow }: { city: string; slow: boolean }) {
  return (
    <div className="flex flex-col gap-5" aria-busy="true">
      <div role="status" aria-live="polite" className="flex items-center gap-3 rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3">
        <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/20 border-t-accent" aria-hidden="true" />
        <div>
          <p className="text-[13px] font-medium text-ink">Memuat server &amp; model ML...</p>
          <p className="text-[11px] text-ink-muted">
            {slow
              ? "Server sedang bangun dari mode tidur (cold start). Ini bisa memakan waktu 30–60 detik, mohon tunggu."
              : `Menyiapkan data cuaca untuk ${city}.`}
          </p>
        </div>
      </div>
      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="p-8 lg:col-span-2">
          <Sk className="h-7 w-48 rounded-full" />
          <Sk className="mt-6 h-24 w-56" />
          <Sk className="mt-6 h-6 w-64" />
          <div className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4">
            <Sk className="h-16" />
            <Sk className="h-16" />
            <Sk className="h-16" />
            <Sk className="h-16" />
          </div>
        </Card>
        <Card className="flex flex-col gap-3 p-6">
          <Sk className="h-5 w-36" />
          <Sk className="mt-4 h-14 w-40" />
          <Sk className="mt-4 h-2 w-full rounded-full" />
          <div className="mt-auto grid grid-cols-3 gap-3">
            <Sk className="h-20" />
            <Sk className="h-20" />
            <Sk className="h-20" />
          </div>
        </Card>
        <Card className="p-6 lg:col-span-3">
          <Sk className="h-5 w-52" />
          <div className="mt-5 grid gap-4 sm:grid-cols-3">
            <Sk className="h-40" />
            <Sk className="h-40" />
            <Sk className="h-40" />
          </div>
        </Card>
      </div>
    </div>
  );
}

export function EmptyState({ city, cities, onPick, message }: { city: string; cities: City[]; onPick: (c: string) => void; message?: string }) {
  return (
    <Card className="flex flex-col items-center px-6 py-14 text-center">
      <div className="grid h-20 w-20 place-items-center rounded-full border border-white/10 bg-white/5 text-ink-muted">
        <IconSearch size={32} />
      </div>
      <h2 className="mt-5 text-base font-semibold text-ink">Data untuk “{city}” tidak tersedia</h2>
      <p className="mt-2 max-w-sm text-xs leading-relaxed text-ink-muted">
        {message ?? "Model belum mengirim data untuk kota ini."} Prakiraan tersedia untuk {cities.map((c) => c.city).join(", ")}.
      </p>
      <div className="mt-5 flex flex-wrap justify-center gap-2">
        {cities.map((c) => (
          <button
            key={c.city}
            type="button"
            onClick={() => onPick(c.city)}
            className="rounded-full border border-white/15 bg-white/10 px-4 py-2 text-xs font-semibold text-ink hover:bg-white/15"
          >
            {c.city}
          </button>
        ))}
      </div>
    </Card>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <Card className="flex flex-col items-center px-6 py-14 text-center" aria-live="assertive">
      <div className="grid h-20 w-20 place-items-center rounded-full border border-danger/35 bg-danger/10 text-danger">
        <IconAlert size={32} />
      </div>
      <h2 className="mt-5 text-base font-semibold text-ink">Gagal memuat data cuaca</h2>
      <p className="mt-2 max-w-sm text-xs leading-relaxed text-ink-muted">{message}</p>
      <button
        type="button"
        onClick={onRetry}
        className="mt-5 inline-flex items-center gap-2 rounded-full bg-accent px-5 py-2.5 text-xs font-bold text-[#1A1208] hover:brightness-110"
      >
        <IconRefresh size={16} /> Coba lagi
      </button>
    </Card>
  );
}
