"use client";
import { useEffect, useRef } from "react";
import mapboxgl from "mapbox-gl";
import { useAppStore } from "@/store/appStore";
import { MAP_GEOJSON_URL, API_BASE } from "@/lib/apiClient";

interface Props {
  map: mapboxgl.Map;
}

export function RouteLayer({ map }: Props) {
  const { selectedId, selectHike, hikes, activeKind, isRoutingMode } = useAppStore();
  const selectedIdRef = useRef(selectedId);
  selectedIdRef.current = selectedId;
  const isRoutingModeRef = useRef(isRoutingMode);
  isRoutingModeRef.current = isRoutingMode;

  // Load source & layers once
  useEffect(() => {
    const setup = () => {
      if (map.getSource("hikes")) return;

      map.addSource("hikes", {
        type: "geojson",
        data: MAP_GEOJSON_URL,
        promoteId: "id",
      });

      // Glow halo behind all routes (wide + very transparent)
      map.addLayer({
        id: "hike-lines-glow",
        type: "line",
        source: "hikes",
        paint: {
          "line-color": "#22d3ee",
          "line-width": 8,
          "line-opacity": 0.12,
          "line-blur": 4,
        },
      });

      // Main route lines
      map.addLayer({
        id: "hike-lines-bg",
        type: "line",
        source: "hikes",
        paint: {
          "line-color": "#22d3ee",
          "line-width": 2.5,
          "line-opacity": 0.8,
        },
      });

      // Highlighted selected route glow
      map.addLayer({
        id: "hike-lines-selected-glow",
        type: "line",
        source: "hikes",
        filter: ["==", ["get", "id"], ""],
        paint: {
          "line-color": "#fbbf24",
          "line-width": 12,
          "line-opacity": 0.3,
          "line-blur": 6,
        },
      });

      // Highlighted selected route (rendered on top)
      map.addLayer({
        id: "hike-lines-selected",
        type: "line",
        source: "hikes",
        filter: ["==", ["get", "id"], ""],
        paint: {
          "line-color": "#fbbf24",
          "line-width": 4.5,
          "line-opacity": 1,
        },
      });

      // Wide transparent hit area
      map.addLayer({
        id: "hike-lines-click",
        type: "line",
        source: "hikes",
        paint: { "line-color": "transparent", "line-width": 14 },
      });

      map.on("click", "hike-lines-click", (e) => {
        if (isRoutingModeRef.current) return;
        const f = e.features?.[0];
        if (!f) return;
        const id = f.properties?.id as string;
        const current = selectedIdRef.current;
        selectHike(id === current ? null : id);
      });

      map.on("mouseenter", "hike-lines-click", () => {
        if (isRoutingModeRef.current) return;
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "hike-lines-click", () => {
        if (isRoutingModeRef.current) return;
        map.getCanvas().style.cursor = "";
      });

      // Click on background to deselect
      map.on("click", (e) => {
        if (isRoutingModeRef.current) return;
        const features = map.queryRenderedFeatures(e.point, {
          layers: ["hike-lines-click"],
        });
        if (features.length === 0) {
          selectHike(null);
        }
      });
    };

    // Re-setup after style changes
    const onStyleData = () => setup();
    map.on("styledata", onStyleData);
    if (map.isStyleLoaded()) setup();

    return () => {
      map.off("styledata", onStyleData);
    };
  }, [map, selectHike]);

  // Swap source data when activity kind changes (hiking ↔ cycling)
  useEffect(() => {
    const source = map.getSource("hikes") as mapboxgl.GeoJSONSource | undefined;
    if (!source) return;
    source.setData(`${API_BASE}/v1/activities/map-geojson?kind=${activeKind}`);
  }, [activeKind, map]);

  // Update selection highlight + fly
  useEffect(() => {
    if (
      !map.getLayer("hike-lines-selected") ||
      !map.getLayer("hike-lines-selected-glow") ||
      !map.getLayer("hike-lines-bg") ||
      !map.getLayer("hike-lines-glow")
    ) return;

    if (selectedId === null) {
      map.setFilter("hike-lines-selected", ["==", ["get", "id"], ""]);
      map.setFilter("hike-lines-selected-glow", ["==", ["get", "id"], ""]);
      map.setPaintProperty("hike-lines-bg", "line-opacity", 0.8);
      map.setPaintProperty("hike-lines-glow", "line-opacity", 0.12);
    } else {
      map.setFilter("hike-lines-selected", ["==", ["get", "id"], selectedId]);
      map.setFilter("hike-lines-selected-glow", ["==", ["get", "id"], selectedId]);
      map.setPaintProperty("hike-lines-bg", "line-opacity", 0.2);
      map.setPaintProperty("hike-lines-glow", "line-opacity", 0.05);

      const hike = hikes.find((h) => h.id === selectedId);
      if (hike?.startLat && hike?.startLon) {
        map.flyTo({
          center: [hike.startLon, hike.startLat],
          zoom: 12,
          pitch: 55,
          duration: 1500,
        });
      }
    }
  }, [selectedId, map, hikes]);

  return null;
}
