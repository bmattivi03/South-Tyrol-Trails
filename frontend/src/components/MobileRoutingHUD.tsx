"use client";
import { useState } from "react";
import { useAppStore } from "@/store/appStore";
import { planRoute } from "@/lib/apiClient";
import { t } from "@/i18n";

export function MobileRoutingHUD() {
  const {
    lang,
    routingStart,
    setRoutingStart,
    routingEnd,
    setRoutingEnd,
    routeData,
    setRouteData,
    fetchWeather,
    isStartFromGPS,
    setIsStartFromGPS,
    isNavigating,
    setIsNavigating,
    setUserLocation,
  } = useAppStore();

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const useGPS = () => {
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setIsStartFromGPS(true);
        setRoutingStart({ lat: pos.coords.latitude, lon: pos.coords.longitude });
        setError(null);
      },
      (err) => setError("GPS non disponibile: " + err.message)
    );
  };

  const calculate = async () => {
    if (!routingStart || !routingEnd) return;
    setLoading(true);
    setError(null);
    try {
      const data = await planRoute(routingStart, routingEnd);
      setRouteData(data);
      fetchWeather();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Errore nel calcolo");
    } finally {
      setLoading(false);
    }
  };

  const reset = () => {
    setRoutingStart(null);
    setRoutingEnd(null);
    setRouteData(null);
    setIsStartFromGPS(false);
    setError(null);
  };

  const toggleNav = () => {
    if (isNavigating) {
      setIsNavigating(false);
      setUserLocation(null);
    } else {
      setIsNavigating(true);
    }
  };

  // ── Post-calculation strip ────────────────────────────────────────────────
  if (routeData) {
    return (
      <div className="fixed bottom-0 left-0 right-0 z-40 bg-background border-t border-border shadow-xl md:hidden">
        <div className="flex items-center gap-3 px-4 py-3">
          <div className="flex-1 min-w-0">
            <p className="text-[10px] uppercase text-muted-foreground font-semibold">Percorso calcolato</p>
            <p className="text-sm font-bold text-amber-600">{routeData.total_distance_km.toFixed(2)} km</p>
          </div>
          {isStartFromGPS && (
            <button
              onClick={toggleNav}
              className={`flex-shrink-0 flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-bold transition-colors ${
                isNavigating
                  ? "bg-red-500 hover:bg-red-600 text-white"
                  : "bg-blue-600 hover:bg-blue-700 text-white"
              }`}
            >
              {isNavigating ? (
                <>
                  <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>
                  {t(lang, "nav.stop_short")}
                </>
              ) : (
                <>
                  <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><polygon points="5 3 19 12 5 21 5 3"/></svg>
                  {t(lang, "nav.routing")}
                </>
              )}
            </button>
          )}
          <button
            onClick={reset}
            className="flex-shrink-0 px-3 py-2 rounded-lg text-xs font-bold bg-muted text-muted-foreground hover:text-foreground transition-colors"
          >
            Reset
          </button>
        </div>
      </div>
    );
  }

  // ── Point-setting strip ───────────────────────────────────────────────────
  const bothSet = routingStart && routingEnd;
  const instruction = !routingStart
    ? "Tocca la mappa per il punto di partenza"
    : !routingEnd
    ? "Ora tocca la mappa per il punto di arrivo"
    : null;

  return (
    <div className="fixed bottom-0 left-0 right-0 z-40 bg-background border-t border-border shadow-xl md:hidden">
      {/* Instruction */}
      {instruction && (
        <p className="text-[11px] text-muted-foreground text-center pt-2 px-4">{instruction}</p>
      )}

      {/* Pills row */}
      <div className="flex items-center gap-2 px-4 pt-2 pb-2">
        {/* Start pill */}
        <div className={`flex items-center gap-1.5 flex-1 min-w-0 px-2.5 py-2 rounded-lg border text-xs font-medium ${
          routingStart
            ? "bg-green-50 border-green-200 text-green-700"
            : "bg-muted/50 border-dashed border-border text-muted-foreground"
        }`}>
          <span className={`w-2 h-2 rounded-full flex-shrink-0 ${routingStart ? "bg-green-500" : "bg-muted-foreground/30"}`} />
          <span className="truncate">
            {routingStart
              ? `${routingStart.lat.toFixed(3)}, ${routingStart.lon.toFixed(3)}`
              : t(lang, "routing.start_label")}
          </span>
        </div>

        <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" className="text-muted-foreground flex-shrink-0">
          <path d="m9 18 6-6-6-6"/>
        </svg>

        {/* End pill */}
        <div className={`flex items-center gap-1.5 flex-1 min-w-0 px-2.5 py-2 rounded-lg border text-xs font-medium ${
          routingEnd
            ? "bg-red-50 border-red-200 text-red-700"
            : "bg-muted/50 border-dashed border-border text-muted-foreground"
        }`}>
          <span className={`w-2 h-2 rounded-full flex-shrink-0 ${routingEnd ? "bg-red-500" : "bg-muted-foreground/30"}`} />
          <span className="truncate">
            {routingEnd
              ? `${routingEnd.lat.toFixed(3)}, ${routingEnd.lon.toFixed(3)}`
              : t(lang, "routing.end_label")}
          </span>
        </div>

        {/* Calculate button — appears when both points are set */}
        {bothSet && (
          <button
            onClick={calculate}
            disabled={loading}
            className="flex-shrink-0 flex items-center gap-1.5 px-3 py-2 bg-amber-500 hover:bg-amber-600 disabled:bg-amber-300 text-white text-xs font-bold rounded-lg transition-colors"
          >
            {loading
              ? <div className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              : <><svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><polygon points="5 3 19 12 5 21 5 3"/></svg>Calcola</>
            }
          </button>
        )}
      </div>

      {/* GPS + Reset row */}
      <div className="flex items-center justify-between px-4 pb-3">
        {!routingStart ? (
          <button
            onClick={useGPS}
            className="flex items-center gap-1.5 text-[11px] font-bold text-amber-600 hover:text-amber-700 transition-colors"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="12" cy="12" r="3"/><path d="M12 2v3m0 14v3M2 12h3m14 0h3"/>
            </svg>
            {t(lang, "routing.use_gps")}
          </button>
        ) : (
          <span />
        )}
        {(routingStart || routingEnd) && (
          <button
            onClick={reset}
            className="text-[11px] font-bold text-muted-foreground hover:text-foreground transition-colors"
          >
            {t(lang, "routing.reset")}
          </button>
        )}
      </div>

      {error && (
        <p className="text-[10px] text-red-500 px-4 pb-2 font-medium">{error}</p>
      )}
    </div>
  );
}
