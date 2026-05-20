"use client";
import { useState } from "react";
import { useAppStore } from "@/store/appStore";
import { t } from "@/i18n";
import { planRoute } from "@/lib/apiClient";
import { WeatherModal } from "../Weather/WeatherModal";

export function RoutingPanel() {
  const { 
    lang, 
    setRouteData, 
    routeData, 
    routingStart, 
    setRoutingStart, 
    routingEnd, 
    setRoutingEnd,
    weatherData,
    fetchWeather,
    isNavigating,
    setIsNavigating,
    setUserLocation,
    isStartFromGPS,
    setIsStartFromGPS
  } = useAppStore();
  
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isWeatherOpen, setIsWeatherOpen] = useState(false);

  const toggleNavigation = () => {
    if (isNavigating) {
      setIsNavigating(false);
      setUserLocation(null);
    } else {
      setIsNavigating(true);
    }
  };

  const handleUseMyLocation = () => {
    if (!navigator.geolocation) {
      alert("Geolocalizzazione non supportata");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setIsStartFromGPS(true);
        setRoutingStart({
          lat: pos.coords.latitude,
          lon: pos.coords.longitude,
        });
      },
      (err) => {
        alert("Errore nel recupero della posizione: " + err.message);
      }
    );
  };

  const calculateRoute = async () => {
    if (!routingStart || !routingEnd) {
      alert("Seleziona i punti di partenza e arrivo cliccando sulla mappa");
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const data = await planRoute(routingStart, routingEnd);
      setRouteData(data);
      // Fetch weather as well
      fetchWeather();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const resetPoints = () => {
    setRoutingStart(null);
    setRoutingEnd(null);
    setRouteData(null);
    setError(null);
  };

  return (
    <div className="flex flex-col h-full overflow-y-auto">
      <div className="p-4 space-y-6">
        <p className="text-xs text-muted-foreground leading-relaxed">
          {t(lang, "routing.click_map")}
        </p>

        {/* Start Point */}
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <label className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
              {t(lang, "routing.start_label")}
            </label>
            {!routeData && (
              <button
                onClick={handleUseMyLocation}
                className="text-[10px] font-bold text-amber-600 hover:text-amber-700 transition-colors uppercase"
              >
                {t(lang, "routing.use_gps")}
              </button>
            )}
          </div>
          <div className={`flex items-center justify-center p-3 rounded-lg border border-dashed transition-colors ${
            routingStart ? "bg-green-50 border-green-200" : "bg-muted/50 border-border"
          }`}>
            <span className={`text-xs font-medium ${routingStart ? "text-green-700" : "text-muted-foreground"}`}>
              {routingStart 
                ? `${routingStart.lat.toFixed(4)}, ${routingStart.lon.toFixed(4)}` 
                : t(lang, "routing.set_start")}
            </span>
          </div>
        </div>

        {/* End Point */}
        <div className="space-y-2">
          <label className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
            {t(lang, "routing.end_label")}
          </label>
          <div className={`flex items-center justify-center p-3 rounded-lg border border-dashed transition-colors ${
            routingEnd ? "bg-red-50 border-red-200" : "bg-muted/50 border-border"
          }`}>
            <span className={`text-xs font-medium ${routingEnd ? "text-red-700" : "text-muted-foreground"}`}>
              {routingEnd 
                ? `${routingEnd.lat.toFixed(4)}, ${routingEnd.lon.toFixed(4)}` 
                : routingStart ? t(lang, "routing.set_start") : t(lang, "routing.set_end")}
            </span>
          </div>
        </div>

        <div className="flex flex-col gap-2 pt-2">
          <button
            onClick={calculateRoute}
            disabled={loading || !routingStart || !routingEnd}
            className="w-full bg-amber-500 hover:bg-amber-600 disabled:bg-amber-500/30 disabled:text-white/50 text-white font-bold py-3 rounded-lg transition-colors shadow-sm flex items-center justify-center gap-2"
          >
            {loading ? (
              <>
                <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                {t(lang, "routing.calculating")}
              </>
            ) : (
              t(lang, "routing.calculate")
            )}
          </button>

          {(routingStart || routingEnd) && !loading && (
            <button
              onClick={resetPoints}
              className="w-full py-2 text-[10px] font-bold uppercase text-muted-foreground hover:text-foreground transition-colors"
            >
              {t(lang, "routing.reset")}
            </button>
          )}
        </div>

        {error && (
          <div className="p-3 bg-red-50 text-red-600 rounded-lg text-xs font-medium border border-red-100">
            {error}
          </div>
        )}

        {/* Route Summary */}
        {routeData && (
          <div className="pt-6 border-t border-border space-y-4 animate-in fade-in slide-in-from-bottom-2">
            {weatherData && (
              <>
                <button
                  onClick={() => setIsWeatherOpen(true)}
                  className="w-full flex items-center gap-3 p-2 bg-blue-50/50 rounded-lg border border-blue-100/50 hover:bg-blue-50 transition-colors text-left group"
                >
                  <img src={weatherData.iconUrl} alt="Weather" className="w-10 h-10 object-contain group-hover:scale-110 transition-transform" />
                  <div className="flex flex-col overflow-hidden">
                    <div className="flex items-center justify-between">
                      <span className="text-[10px] font-bold text-blue-600 uppercase">{t(lang, "weather.current")}</span>
                      <svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" className="text-blue-400"><path d="m9 18 6-6-6-6"/></svg>
                    </div>
                    <span className="text-xs font-medium text-foreground truncate" title={weatherData.description}>
                      {weatherData.description}
                    </span>
                  </div>
                </button>
                <WeatherModal isOpen={isWeatherOpen} onClose={() => setIsWeatherOpen(false)} />
              </>
            )}

            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase text-muted-foreground">{t(lang, "routing.total_distance")}</span>
              <span className="text-sm font-bold text-amber-600">
                {routeData.total_distance_km.toFixed(2)} km
              </span>
            </div>

            {/* Navigation Button (Only if start is GPS) */}
            {isStartFromGPS && (
              <button
                onClick={toggleNavigation}
                className={`w-full py-2 px-4 rounded-lg font-bold text-sm flex items-center justify-center gap-2 transition-all ${
                  isNavigating 
                    ? "bg-red-500 hover:bg-red-600 text-white" 
                    : "bg-blue-600 hover:bg-blue-700 text-white"
                } shadow-lg shadow-blue-500/10`}
              >
                {isNavigating ? (
                  <>
                    <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><rect x="6" y="6" width="12" height="12" rx="2"/></svg>
                    {t(lang, "nav.stop_short")}
                  </>
                ) : (
                  <>
                    <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><polygon points="5 3 19 12 5 21 5 3"/></svg>
                    {t(lang, "nav.routing")}
                  </>
                )}
              </button>
            )}

            <div className="space-y-2">
              <span className="text-xs font-bold uppercase text-muted-foreground block">{t(lang, "routing.used_tracks")}</span>
              <div className="space-y-1.5">
                {routeData.used_tracks.map((track, i) => (
                  <div key={i} className="text-[11px] bg-muted px-2 py-1.5 rounded border border-border/50 truncate">
                    {track.track_title || t(lang, "routing.no_name")}
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
