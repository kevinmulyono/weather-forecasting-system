import { IconChart, IconHome, IconInfo, IconPin, IconRefresh, WeatherIcon } from "./Icons";

/** Navigasi melompat ke bagian dashboard (aplikasi satu halaman). */
const NAV = [
  { label: "Dashboard", Icon: IconHome, target: "top" },
  { label: "Kota", Icon: IconPin, target: "kota" },
  { label: "Evaluasi Model", Icon: IconChart, target: "evaluasi" },
  { label: "Tentang", Icon: IconInfo, target: "tentang" },
];

function go(target: string) {
  if (target === "top") {
    window.scrollTo({ top: 0, behavior: "smooth" });
    return;
  }
  document.getElementById(target)?.scrollIntoView({ behavior: "smooth", block: "start" });
}

export function Sidebar({ updatedAt }: { updatedAt: string }) {
  return (
    <aside className="glass-card sticky top-6 hidden h-[calc(100vh-48px)] w-[76px] shrink-0 flex-col items-center py-5 lg:flex">
      <div className="grid h-11 w-11 place-items-center rounded-[14px] bg-gradient-to-br from-[#F7B84B] to-accent">
        <WeatherIcon kind="partly" size={28} />
      </div>
      <nav className="mt-10 flex flex-col gap-3" aria-label="Navigasi utama">
        {NAV.map(({ label, Icon, target }) => (
          <button
            key={label}
            type="button"
            title={label}
            aria-label={label}
            onClick={() => go(target)}
            className="grid h-12 w-12 place-items-center rounded-[14px] text-ink-muted transition hover:bg-white/5 hover:text-ink focus-visible:bg-white/10 focus-visible:text-ink"
          >
            <Icon size={22} />
          </button>
        ))}
      </nav>
      <div className="mt-auto flex flex-col items-center gap-1 text-center text-[10px] font-medium leading-tight text-ink-dim">
        <IconRefresh size={18} className="text-ink-muted" />
        <span>Diperbarui</span>
        <span>{updatedAt}</span>
      </div>
    </aside>
  );
}

export function BottomNav() {
  return (
    <nav className="glass-card fixed inset-x-4 bottom-4 z-20 flex justify-around rounded-full py-2 lg:hidden" aria-label="Navigasi utama">
      {NAV.map(({ label, Icon, target }) => (
        <button
          key={label}
          type="button"
          aria-label={label}
          onClick={() => go(target)}
          className="grid h-12 w-12 place-items-center rounded-full text-ink-muted hover:text-ink"
        >
          <Icon size={22} />
        </button>
      ))}
    </nav>
  );
}
