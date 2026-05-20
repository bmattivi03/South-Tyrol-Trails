import type { HikeIndex, POICategory, POIItem, POISet, Lang, RouteData, ActivityKind } from "@/types";
import { POI_CATEGORIES } from "@/types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8001";

// ── Raw shapes returned by the backend ────────────────────────────────────────

interface ApiActivity {
  id: string;
  kind: string;
  title: Record<string, string>;
  length_km: number | null;
  difficulty: string | null;
  elevation_gain: number | null;
  cities: string[];
  tags: string[];
  start_lat: number | null;
  start_lon: number | null;
  poi_counts: Record<string, number>;
}

interface ApiPOI {
  id: string;
  category: string;
  title: Record<string, string> | null;
  distance_m: number;
  geometry: { type: "Point"; coordinates: [number, number] } | null;
  tags: string[];
  contact: {
    address?: string | null;
    city?: string | null;
    phone?: string | null;
    url?: string | null;
  } | null;
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function resolveTitle(
  raw: Record<string, string> | null | undefined,
  lang: Lang,
): string {
  if (!raw) return "";
  return raw[lang] ?? raw.it ?? raw.en ?? raw.de ?? Object.values(raw)[0] ?? "";
}

// ── Public API ────────────────────────────────────────────────────────────────

export async function fetchActivities(kind: ActivityKind): Promise<HikeIndex[]> {
  const res = await fetch(`${API_BASE}/v1/activities?kind=${kind}&limit=1500`);
  if (!res.ok) throw new Error(`fetchActivities failed: ${res.status}`);
  const items: ApiActivity[] = await res.json();

  return items.map((item) => ({
    id: item.id,
    kind: item.kind as ActivityKind,
    title: {
      it: item.title?.it ?? "",
      en: item.title?.en ?? "",
      de: item.title?.de ?? "",
    },
    lengthKm: item.length_km ?? 0,
    cities: item.cities ?? [],
    startLat: item.start_lat ?? null,
    startLon: item.start_lon ?? null,
    poiCounts: Object.fromEntries(
      POI_CATEGORIES.map((cat) => [cat, item.poi_counts?.[cat] ?? 0]),
    ) as Record<POICategory, number>,
  }));
}

/**
 * Fetch all hiking trails as a GeoJSON FeatureCollection for Mapbox.
 * Hits GET /v1/activities/map-geojson
 */
export async function fetchMapGeojson(): Promise<
  GeoJSON.FeatureCollection<GeoJSON.LineString>
> {
  const res = await fetch(`${API_BASE}/v1/activities/map-geojson`);
  if (!res.ok) throw new Error(`fetchMapGeojson failed: ${res.status}`);
  return res.json();
}

/**
 * Fetch POIs for a single activity, transformed into a POISet keyed by category.
 * Hits GET /v1/activities/{id}/pois
 */
export async function fetchActivityPOIs(
  activityId: string,
  lang: Lang,
): Promise<POISet> {
  const res = await fetch(`${API_BASE}/v1/activities/${encodeURIComponent(activityId)}/pois`);
  if (!res.ok) throw new Error(`fetchActivityPOIs failed: ${res.status}`);
  const items: ApiPOI[] = await res.json();

  const poiSet: POISet = Object.fromEntries(
    POI_CATEGORIES.map((cat) => [cat, [] as POIItem[]]),
  ) as POISet;

  for (const item of items) {
    const cat = item.category as POICategory;
    if (!poiSet[cat]) continue;
    const [lon, lat] = item.geometry?.coordinates ?? [0, 0];
    poiSet[cat].push({
      id: item.id,
      title: resolveTitle(item.title, lang),
      lat,
      lon,
      distanceM: Math.round(item.distance_m),
      tags: item.tags ?? [],
      contact: {
        address: item.contact?.address ?? null,
        city: item.contact?.city ?? null,
        phone: item.contact?.phone ?? null,
        url: item.contact?.url ?? null,
      },
    });
  }

  return poiSet;
}

/** URL for the Mapbox source (avoids double-fetching). */
export const MAP_GEOJSON_URL = `${API_BASE}/v1/activities/map-geojson`;

// ── Routing ───────────────────────────────────────────────────────────────────

export type { RouteData };

/**
 * Plan a route between two lat/lon points via the backend A* engine.
 * Hits POST /v1/routing/plan
 */
export async function planRoute(
  start: { lat: number; lon: number },
  end: { lat: number; lon: number },
): Promise<RouteData> {
  const res = await fetch(`${API_BASE}/v1/routing/plan`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ start, end, profile: "hiking" }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(
      (err as { detail?: string }).detail ?? `Routing failed (${res.status})`,
    );
  }
  return res.json();
}

/**
 * Fetch a single activity's geometry (simplified by default) as a GeoJSON LineString.
 */
export async function fetchActivityGeometry(
  activityId: string,
  precision: "simplified" | "full" = "simplified",
): Promise<GeoJSON.LineString | null> {
  const res = await fetch(
    `${API_BASE}/v1/activities/${encodeURIComponent(activityId)}/geometry?precision=${precision}`,
  );
  if (!res.ok) return null;
  return res.json();
}
