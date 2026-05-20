export interface HikeTitle {
  it: string;
  en: string;
  de: string;
}

export interface POIContact {
  address?: string | null;
  city?: string | null;
  phone?: string | null;
  url?: string | null;
}

export interface POIItem {
  id: string;
  title: string;
  lat: number;
  lon: number;
  distanceM: number;
  tags: string[];
  contact: POIContact;
}

export type POICategory =
  | "gastronomy"
  | "castles"
  | "churches"
  | "parks"
  | "water_points"
  | "accommodations";

export type POISet = Record<POICategory, POIItem[]>;

export type ActivityKind = "hiking" | "cycling";

export type LengthPreset = "all" | "short" | "medium" | "long";

export interface HikeIndex {
  id: string;
  kind: ActivityKind;
  title: HikeTitle;
  lengthKm: number;
  cities: string[];
  startLat: number | null;
  startLon: number | null;
  poiCounts: Record<POICategory, number>;
}

export type Lang = "it" | "en" | "de";

export const CITIES = [
  "Bolzano",
  "Merano",
  "Vipiteno",
  "Bressanone",
  "Plan de Corones",
  "Val Gardena",
  "Obereggen",
  "Val Pusteria",
] as const;

export type City = (typeof CITIES)[number];

export const POI_CATEGORIES: POICategory[] = [
  "gastronomy",
  "castles",
  "churches",
  "parks",
  "water_points",
  "accommodations",
];

export const POI_COLORS: Record<POICategory, string> = {
  gastronomy: "#f59e0b",
  castles: "#8b5cf6",
  churches: "#3b82f6",
  parks: "#22c55e",
  water_points: "#06b6d4",
  accommodations: "#f97316",
};

export const POI_ICONS: Record<POICategory, string> = {
  gastronomy: "🍽",
  castles: "🏰",
  churches: "⛪",
  parks: "🌿",
  water_points: "💧",
  accommodations: "🏠",
};

export interface RouteData {
  start_input: { lat: number; lon: number };
  end_input: { lat: number; lon: number };
  graph_start_point: { lat: number; lon: number };
  graph_end_point: { lat: number; lon: number };
  start_to_graph_distance_m: number;
  end_to_graph_distance_m: number;
  path_distance_m: number;
  path_node_count: number;
  total_distance_km: number;
  route_sequence: { track_id: string; track_title: string | null }[];
  used_tracks: { track_id: string; track_title: string | null }[];
  path_coordinates: [number, number][]; // [lon, lat]
}

export interface WeatherData {
  date: string;
  iconUrl: string;
  description: string;
  temp1000: number;
  temp2000: number;
  temp3000: number;
  snowLimit: string;
  zeroLimit: string;
  windDesc: string;
  reliability: string;
  sunrise: string;
  sunset: string;
  forecasts: {
    date: string;
    tempMin: number;
    tempMax: number;
    iconUrl: string;
  }[];
}
