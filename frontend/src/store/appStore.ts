import { create } from "zustand";
import {
  type HikeIndex,
  type Lang,
  type City,
  type POICategory,
  type POISet,
  type RouteData,
  type WeatherData,
  type ActivityKind,
  type LengthPreset,
  POI_CATEGORIES,
} from "@/types";
import { fetchActivities } from "@/lib/apiClient";

interface AppState {
  hikes: HikeIndex[];
  setHikes: (hikes: HikeIndex[]) => void;
  fetchActivities: (kind: ActivityKind) => Promise<void>;

  selectedId: string | null;
  selectHike: (id: string | null) => void;

  elevationData: { min: number; max: number; gain: number } | null;
  setElevationData: (data: { min: number; max: number; gain: number } | null) => void;

  weatherData: WeatherData | null;
  fetchWeather: () => Promise<void>;

  isRoutingMode: boolean;
  setIsRoutingMode: (v: boolean) => void;

  routingStart: { lat: number; lon: number } | null;
  setRoutingStart: (pos: { lat: number; lon: number } | null) => void;

  isStartFromGPS: boolean;
  setIsStartFromGPS: (v: boolean) => void;

  routingEnd: { lat: number; lon: number } | null;
  setRoutingEnd: (pos: { lat: number; lon: number } | null) => void;

  userLocation: { lat: number; lon: number; accuracy: number | null; heading: number | null } | null;
  setUserLocation: (loc: { lat: number; lon: number; accuracy: number | null; heading: number | null } | null) => void;

  isNavigating: boolean;
  setIsNavigating: (v: boolean) => void;

  routeData: RouteData | null;
  setRouteData: (data: RouteData | null) => void;

  poisCache: Record<string, POISet>;
  setPOIs: (id: string, data: POISet) => void;

  activePOICategories: Set<POICategory>;
  togglePOICategory: (cat: POICategory) => void;

  searchQuery: string;
  setSearchQuery: (q: string) => void;

  lang: Lang;
  setLang: (lang: Lang) => void;

  activeKind: ActivityKind;
  setActiveKind: (kind: ActivityKind) => void;

  lengthPreset: LengthPreset;
  setLengthPreset: (preset: LengthPreset) => void;

  selectedZone: City | "all";
  setSelectedZone: (zone: City | "all") => void;
}

export const useAppStore = create<AppState>((set, get) => ({
  hikes: [],
  setHikes: (hikes) => set({ hikes }),
  fetchActivities: async (kind) => {
    try {
      const hikes = await fetchActivities(kind);
      set({ hikes });
    } catch (err) {
      console.error("Error fetching activities", err);
    }
  },

  selectedId: null,
  selectHike: (id) => set({ selectedId: id, elevationData: null, weatherData: null }),

  elevationData: null,
  setElevationData: (elevationData) => set({ elevationData }),

  weatherData: null,
  fetchWeather: async () => {
    const { lang } = get();
    try {
      const res = await fetch(`https://tourism.api.opendatahub.com/v1/Weather?language=${lang}&extended=true`);
      const data = await res.json();
      const today = data.Conditions[0];
      const mountain = data.Mountain[0];

      set({
        weatherData: {
          date: today.Date,
          iconUrl: today.WeatherImgUrl,
          description: today.WeatherDesc,
          temp1000: mountain.Temp1000,
          temp2000: mountain.Temp2000,
          temp3000: mountain.Temp3000,
          snowLimit: mountain.Snowlimit,
          zeroLimit: mountain.Zerolimit,
          windDesc: mountain.Winddesc,
          reliability: today.Reliability,
          sunrise: mountain.Sunrise,
          sunset: mountain.Sunset,
          forecasts: data.Forecast.map((f: any) => ({
            date: f.Date,
            tempMin: f.TempMin,
            tempMax: f.TempMax,
            iconUrl: f.WeatherImgUrl,
          })),
        },
      });
    } catch (err) {
      console.error("Error fetching weather", err);
    }
  },

  isRoutingMode: false,
  setIsRoutingMode: (isRoutingMode) =>
    set({
      isRoutingMode,
      selectedId: null,
      elevationData: null,
      routingStart: null,
      routingEnd: null,
      routeData: null,
      weatherData: null,
    }),

  routingStart: null,
  setRoutingStart: (routingStart) => set({ routingStart }),

  isStartFromGPS: false,
  setIsStartFromGPS: (isStartFromGPS) => set({ isStartFromGPS }),

  routingEnd: null,
  setRoutingEnd: (routingEnd) => set({ routingEnd }),

  userLocation: null,
  setUserLocation: (userLocation) => set({ userLocation }),

  isNavigating: false,
  setIsNavigating: (isNavigating) => set({ isNavigating }),

  routeData: null,
  setRouteData: (routeData) => set({ routeData }),

  poisCache: {},
  setPOIs: (id, data) =>
    set((s) => ({ poisCache: { ...s.poisCache, [id]: data } })),

  activePOICategories: new Set(POI_CATEGORIES),
  togglePOICategory: (cat) =>
    set((s) => {
      const next = new Set(s.activePOICategories);
      next.has(cat) ? next.delete(cat) : next.add(cat);
      return { activePOICategories: next };
    }),

  searchQuery: "",
  setSearchQuery: (searchQuery) => set({ searchQuery }),

  lang: "it",
  setLang: (lang) => set({ lang }),

  activeKind: "hiking",
  setActiveKind: (activeKind) =>
    set({ activeKind, selectedId: null, elevationData: null, weatherData: null }),

  lengthPreset: "all",
  setLengthPreset: (lengthPreset) => set({ lengthPreset }),

  selectedZone: "all",
  setSelectedZone: (selectedZone) => set({ selectedZone }),
}));
