"use client";
import { useEffect, useState } from "react";
import { useAppStore } from "@/store/appStore";
import { usePOIs } from "@/hooks/usePOIs";
import { t } from "@/i18n";
import { POI_CATEGORIES } from "@/types";
import { POICategorySection } from "./POICategory";
import { WeatherModal } from "../Weather/WeatherModal";

export function DetailPanel() {
  const {
    selectedId,
    selectHike,
    hikes,
    lang,
    elevationData,
    weatherData,
    fetchWeather,
    isNavigating,
    setIsNavigating,
    setUserLocation,
  } = useAppStore();
  const pois = usePOIs(selectedId);
  const [isWeatherOpen, setIsWeatherOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    if (selectedId !== null && !weatherData) fetchWeather();
    // collapse the sheet whenever a new route is selected
    setExpanded(false);
  }, [selectedId]); // eslint-disable-line react-hooks/exhaustive-deps

  if (selectedId === null) return null;
  const hike = hikes.find((h) => h.id === selectedId);
  if (!hike) return null;

  const title = hike.title[lang] || hike.title.it || hike.title.en || hike.title.de;

  const close = () => {
    selectHike(null);
    setIsNavigating(false);
    setUserLocation(null);
    setExpanded(false);
  };

  return (
    <>
      {/* ── Mobile bottom sheet ── */}
      <div
        className={`
          fixed bottom-0 left-0 right-0 z-40 bg-background rounded-t-2xl shadow-xl
          border-t border-border flex flex-col
          transition-all duration-300 ease-in-out
          md:hidden
          ${expanded ? "max-h-[70vh]" : "max-h-[112px]"}
        `}
      >
        {/* Tap strip — always visible, toggles expand */}
        <div className="flex items-center gap-3 px-4 pt-3 pb-3 flex-shrink-0">
          <div
            className="flex-1 min-w-0 flex items-center gap-2 cursor-pointer"
            onClick={() => setExpanded((e) => !e)}
          >
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 mb-0.5">
                <span className="text-xs font-bold text-amber-500">{hike.lengthKm.toFixed(1)} km</span>
                {hike.cities[0] && (
                  <span className="text-xs text-muted-foreground truncate">{hike.cities[0]}</span>
                )}
              </div>
              <p className="text-sm font-semibold leading-tight truncate">{title}</p>
            </div>
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="16" height="16"
              viewBox="0 0 24 24" fill="none"
              stroke="currentColor" strokeWidth="2.5"
              strokeLinecap="round" strokeLinejoin="round"
              className={`text-muted-foreground transition-transform duration-200 flex-shrink-0 ${expanded ? "rotate-180" : ""}`}
            >
              <path d="m18 15-6-6-6 6" />
            </svg>
          </div>
          <button
            onClick={close}
            className="p-1 rounded-full text-muted-foreground hover:text-foreground hover:bg-muted transition-colors flex-shrink-0"
            aria-label="Chiudi"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
              <line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>

        {/* Expanded content */}
        {expanded && (
          <div className="flex-1 overflow-y-auto border-t border-border">
            {/* Elevation row */}
            <div className="flex gap-6 px-4 py-3 border-b border-border/50">
              <div>
                <p className="text-[10px] uppercase text-muted-foreground font-semibold">{t(lang, "detail.elevation_gain")}</p>
                <p className="text-sm font-bold">{elevationData ? `+${elevationData.gain}m` : "…"}</p>
              </div>
              <div>
                <p className="text-[10px] uppercase text-muted-foreground font-semibold">Min / Max</p>
                <p className="text-sm font-bold">{elevationData ? `${elevationData.min}m / ${elevationData.max}m` : "…"}</p>
              </div>
            </div>

            {/* Weather */}
            {weatherData && (
              <div className="px-4 py-3 border-b border-border/50">
                <button
                  onClick={() => setIsWeatherOpen(true)}
                  className="w-full flex items-center gap-3 p-2 bg-blue-50/50 rounded-lg border border-blue-100/50 text-left"
                >
                  <img src={weatherData.iconUrl} alt="Weather" className="w-8 h-8 object-contain" />
                  <div className="flex flex-col overflow-hidden">
                    <span className="text-[10px] font-bold text-blue-600 uppercase">{t(lang, "weather.mountain")}</span>
                    <span className="text-xs font-medium truncate">{weatherData.description}</span>
                    <div className="flex gap-2 text-[10px] font-bold text-blue-800 mt-0.5">
                      <span>1000m: {weatherData.temp1000}°</span>
                      <span>2000m: {weatherData.temp2000}°</span>
                    </div>
                  </div>
                </button>
                <WeatherModal isOpen={isWeatherOpen} onClose={() => setIsWeatherOpen(false)} />
              </div>
            )}

            {/* POIs */}
            <div className="p-4">
              <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-3">
                {t(lang, "detail.poi.title")}
              </p>
              {!pois ? (
                <div className="flex justify-center py-6">
                  <div className="w-5 h-5 border-2 border-amber-500 border-t-transparent rounded-full animate-spin" />
                </div>
              ) : POI_CATEGORIES.every((cat) => (pois[cat] ?? []).length === 0) ? (
                <p className="text-xs text-muted-foreground text-center py-4">{t(lang, "detail.poi.empty")}</p>
              ) : (
                POI_CATEGORIES.map((cat) => (
                  <POICategorySection key={cat} category={cat} items={pois[cat] ?? []} lang={lang} />
                ))
              )}
            </div>
          </div>
        )}
      </div>

      {/* ── Desktop right sidebar (unchanged) ── */}
      <aside className="hidden md:flex flex-col h-full w-80 border-l border-border bg-background flex-shrink-0 shadow-xl overflow-hidden">
        <div className="p-4 border-b border-border bg-white z-10">
          <div className="flex items-start justify-between gap-2">
            <h2 className="font-semibold text-sm leading-snug line-clamp-3 flex-1">{title}</h2>
            <button
              onClick={close}
              className="p-1 hover:bg-muted rounded flex-shrink-0 text-muted-foreground hover:text-foreground transition-colors"
              aria-label="Chiudi"
            >
              <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" />
              </svg>
            </button>
          </div>
          <div className="flex flex-wrap items-center gap-2 mt-2">
            <span className="text-xs font-bold text-amber-500">{hike.lengthKm.toFixed(1)} km</span>
            {hike.cities.map((c) => (
              <span key={c} className="text-xs text-muted-foreground bg-muted px-1.5 py-0.5 rounded">{c}</span>
            ))}
          </div>
          <div className="flex gap-4 mt-4 py-2 border-y border-border/50">
            <div className="flex flex-col">
              <span className="text-[10px] uppercase text-muted-foreground font-semibold">{t(lang, "detail.elevation_gain")}</span>
              <span className="text-sm font-bold">{elevationData ? `+${elevationData.gain}m` : "..."}</span>
            </div>
            <div className="flex flex-col">
              <span className="text-[10px] uppercase text-muted-foreground font-semibold">Min / Max</span>
              <span className="text-sm font-bold">{elevationData ? `${elevationData.min}m / ${elevationData.max}m` : "..."}</span>
            </div>
          </div>
          {weatherData && (
            <>
              <button
                onClick={() => setIsWeatherOpen(true)}
                className="w-full flex items-center gap-3 mt-4 p-2 bg-blue-50/50 rounded-lg border border-blue-100/50 hover:bg-blue-50 transition-colors text-left group"
              >
                <img src={weatherData.iconUrl} alt="Weather" className="w-10 h-10 object-contain group-hover:scale-110 transition-transform" />
                <div className="flex flex-col overflow-hidden">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-bold text-blue-600 uppercase">{t(lang, "weather.mountain")}</span>
                    <svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" className="text-blue-400"><path d="m9 18 6-6-6-6"/></svg>
                  </div>
                  <span className="text-xs font-medium text-foreground truncate">{weatherData.description}</span>
                  <div className="flex gap-2 text-[10px] font-bold text-blue-800 mt-0.5">
                    <span>1000m: {weatherData.temp1000}°</span>
                    <span>2000m: {weatherData.temp2000}°</span>
                  </div>
                </div>
              </button>
              <WeatherModal isOpen={isWeatherOpen} onClose={() => setIsWeatherOpen(false)} />
            </>
          )}
        </div>
        <div className="flex-1 overflow-y-auto p-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground mb-4">{t(lang, "detail.poi.title")}</p>
          {!pois ? (
            <div className="flex items-center justify-center py-10">
              <div className="w-5 h-5 border-2 border-amber-500 border-t-transparent rounded-full animate-spin" />
            </div>
          ) : POI_CATEGORIES.every((cat) => (pois[cat] ?? []).length === 0) ? (
            <p className="text-xs text-muted-foreground text-center py-6">{t(lang, "detail.poi.empty")}</p>
          ) : (
            POI_CATEGORIES.map((cat) => (
              <POICategorySection key={cat} category={cat} items={pois[cat] ?? []} lang={lang} />
            ))
          )}
        </div>
      </aside>
    </>
  );
}
