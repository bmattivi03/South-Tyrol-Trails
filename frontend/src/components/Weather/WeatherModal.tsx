"use client";
import { useAppStore } from "@/store/appStore";

interface Props {
  isOpen: boolean;
  onClose: () => void;
}

export function WeatherModal({ isOpen, onClose }: Props) {
  const { weatherData } = useAppStore();

  if (!isOpen || !weatherData) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-md overflow-hidden animate-in zoom-in-95 duration-200">
        {/* Header */}
        <div className="bg-blue-600 p-6 text-white relative">
          <button
            onClick={onClose}
            className="absolute top-4 right-4 p-1 hover:bg-white/20 rounded-full transition-colors"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
          </button>
          
          <div className="flex items-center gap-4">
            <img src={weatherData.iconUrl} alt="Today" className="w-16 h-16 object-contain filter drop-shadow-md" />
            <div>
              <h3 className="text-2xl font-bold">Meteo Alto Adige</h3>
              <p className="text-blue-100 text-sm font-medium">{weatherData.description}</p>
            </div>
          </div>
        </div>

        {/* Details */}
        <div className="p-6 space-y-6 max-h-[70vh] overflow-y-auto">
          {/* Temperatures Grid */}
          <div className="grid grid-cols-3 gap-3">
            {[
              { label: "1000m", val: weatherData.temp1000 },
              { label: "2000m", val: weatherData.temp2000 },
              { label: "3000m", val: weatherData.temp3000 }
            ].map(t => (
              <div key={t.label} className="bg-blue-50 p-3 rounded-xl border border-blue-100 text-center">
                <div className="text-[10px] uppercase font-bold text-blue-500 mb-1">{t.label}</div>
                <div className="text-lg font-black text-blue-900">{t.val}°</div>
              </div>
            ))}
          </div>

          {/* Info Rows */}
          <div className="grid grid-cols-2 gap-4 text-sm border-t border-gray-100 pt-6">
            <div className="space-y-4">
              <div>
                <div className="text-[10px] uppercase font-bold text-gray-400">Zero Termico</div>
                <div className="font-bold text-gray-700">{weatherData.zeroLimit}</div>
              </div>
              <div>
                <div className="text-[10px] uppercase font-bold text-gray-400">Limite Neve</div>
                <div className="font-bold text-gray-700">{weatherData.snowLimit}</div>
              </div>
            </div>
            <div className="space-y-4">
              <div>
                <div className="text-[10px] uppercase font-bold text-gray-400">Alba / Tramonto</div>
                <div className="font-bold text-gray-700">{weatherData.sunrise} - {weatherData.sunset}</div>
              </div>
              <div>
                <div className="text-[10px] uppercase font-bold text-gray-400">Attendibilità</div>
                <div className="font-bold text-gray-700">{weatherData.reliability}%</div>
              </div>
            </div>
          </div>

          {/* Wind */}
          <div className="bg-gray-50 p-4 rounded-xl border border-gray-100">
            <div className="text-[10px] uppercase font-bold text-gray-400 mb-1">Vento in quota</div>
            <div className="text-xs text-gray-600 italic leading-relaxed">{weatherData.windDesc}</div>
          </div>

          {/* Forecast List */}
          <div>
            <div className="text-[10px] uppercase font-bold text-gray-400 mb-3">Prossimi giorni</div>
            <div className="space-y-2">
              {weatherData.forecasts.map((f, i) => (
                <div key={i} className="flex items-center justify-between p-2 hover:bg-gray-50 rounded-lg transition-colors border border-transparent hover:border-gray-100">
                  <div className="text-sm font-bold text-gray-700 w-24">
                    {new Date(f.date).toLocaleDateString('it-IT', { weekday: 'short', day: 'numeric', month: 'short' })}
                  </div>
                  <img src={f.iconUrl} alt="Forecast" className="w-8 h-8 object-contain" />
                  <div className="text-sm font-black text-gray-900 w-16 text-right">
                    {f.tempMin}° / {f.tempMax}°
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
