"use client";
import { useAppStore } from "@/store/appStore";
import type { Lang } from "@/types";
import { t } from "@/i18n";

const LANGS: { code: Lang; label: string }[] = [
  { code: "it", label: "IT" },
  { code: "en", label: "EN" },
  { code: "de", label: "DE" },
];

export function Header({ onToggleSidebar }: { onToggleSidebar?: () => void }) {
  const { lang, setLang, isRoutingMode, setIsRoutingMode } = useAppStore();

  return (
    <header className="flex items-center justify-between px-4 h-12 border-b border-border bg-background/90 backdrop-blur-sm z-10 flex-shrink-0">
      <div className="flex items-center gap-2">
        <button
          onClick={onToggleSidebar}
          className="md:hidden p-1.5 rounded-md text-muted-foreground hover:text-foreground hover:bg-muted transition-colors"
          aria-label="Toggle menu"
        >
          <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <line x1="3" y1="6" x2="21" y2="6"/>
            <line x1="3" y1="12" x2="21" y2="12"/>
            <line x1="3" y1="18" x2="21" y2="18"/>
          </svg>
        </button>
        <span className="text-base font-bold tracking-tight">
          ⛰ {t(lang, "app.title")}
        </span>
      </div>

      <div className="flex items-center gap-3">
        {/* Routing toggle */}
        <button
          onClick={() => setIsRoutingMode(!isRoutingMode)}
          title={isRoutingMode ? "Torna a Esplora" : "Apri Routing"}
          className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full border text-xs font-bold transition-colors ${
            isRoutingMode
              ? "bg-amber-500 text-white border-amber-500"
              : "border-border text-muted-foreground hover:text-foreground hover:border-amber-400"
          }`}
        >
          <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
            <path d="M3 17h4l2-4 4 8 2-4h6"/>
          </svg>
          Route
        </button>
        {/* Lang toggle */}
        <div className="flex items-center rounded-full border border-border overflow-hidden text-xs font-semibold">
          {LANGS.map(({ code, label }) => (
            <button
              key={code}
              onClick={() => setLang(code)}
              className={`px-3 py-1 transition-colors ${
                lang === code
                  ? "bg-primary text-primary-foreground"
                  : "hover:bg-muted text-muted-foreground"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
    </header>
  );
}
