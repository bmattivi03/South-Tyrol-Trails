"use client";
import { useEffect, useRef } from "react";
import mapboxgl from "mapbox-gl";
import { useAppStore } from "@/store/appStore";

interface Props {
  map: mapboxgl.Map;
}

export function RoutePathLayer({ map }: Props) {
  const { routeData, routingStart, routingEnd } = useAppStore();
  const markersRef = useRef<mapboxgl.Marker[]>([]);

  useEffect(() => {
    // Setup source and layer
    if (!map.getSource("calculated-route")) {
      map.addSource("calculated-route", {
        type: "geojson",
        data: {
          type: "Feature",
          properties: {},
          geometry: {
            type: "LineString",
            coordinates: [],
          },
        },
      });

      // Outer glow — wide, semi-transparent so it's visible against both dark and light map styles
      map.addLayer({
        id: "calculated-route-glow",
        type: "line",
        source: "calculated-route",
        paint: {
          "line-color": "#f97316",
          "line-width": 16,
          "line-opacity": 0.35,
          "line-blur": 6,
        },
      });

      // White border below the coloured line for contrast against dark trail colours
      map.addLayer({
        id: "calculated-route-border",
        type: "line",
        source: "calculated-route",
        paint: {
          "line-color": "#ffffff",
          "line-width": 9,
          "line-opacity": 0.9,
        },
      });

      map.addLayer({
        id: "calculated-route-line",
        type: "line",
        source: "calculated-route",
        paint: {
          "line-color": "#f97316",
          "line-width": 6,
          "line-opacity": 1,
        },
      });
    }

    // Cleanup markers
    const clearMarkers = () => {
      markersRef.current.forEach((m) => m.remove());
      markersRef.current = [];
    };

    // Update path data
    const source = map.getSource("calculated-route") as mapboxgl.GeoJSONSource;
    if (source) {
      source.setData({
        type: "FeatureCollection",
        features: routeData ? [{
          type: "Feature",
          properties: {},
          geometry: {
            type: "LineString",
            coordinates: routeData.path_coordinates,
          },
        }] : [],
      });
    }

    // Add markers for start and end
    clearMarkers();

    // Determine what to show for markers
    const sPos = routeData ? { lat: routeData.start_input.lat, lon: routeData.start_input.lon } : routingStart;
    const ePos = routeData ? { lat: routeData.end_input.lat, lon: routeData.end_input.lon } : routingEnd;

    // Start marker (Green)
    if (sPos) {
      const startEl = document.createElement("div");
      startEl.className = "flex items-center justify-center w-8 h-8 bg-green-500 border-2 border-white rounded-full shadow-lg text-white font-bold text-xs pointer-events-none";
      startEl.textContent = "S";
      const startMarker = new mapboxgl.Marker({ element: startEl })
        .setLngLat([sPos.lon, sPos.lat])
        .addTo(map);
      markersRef.current.push(startMarker);
    }

    // End marker (Red)
    if (ePos) {
      const endEl = document.createElement("div");
      endEl.className = "flex items-center justify-center w-8 h-8 bg-red-500 border-2 border-white rounded-full shadow-lg text-white font-bold text-xs pointer-events-none";
      endEl.textContent = "E";
      const endMarker = new mapboxgl.Marker({ element: endEl })
        .setLngLat([ePos.lon, ePos.lat])
        .addTo(map);
      markersRef.current.push(endMarker);
    }

    // Fit bounds only when we get new routeData
    if (routeData && routeData.path_coordinates.length > 0) {
      const bounds = new mapboxgl.LngLatBounds();
      routeData.path_coordinates.forEach((coord) => bounds.extend(coord as [number, number]));
      bounds.extend([routeData.start_input.lon, routeData.start_input.lat]);
      bounds.extend([routeData.end_input.lon, routeData.end_input.lat]);

      map.fitBounds(bounds, { padding: 80, duration: 2000 });
    }

    return () => clearMarkers();
  }, [map, routeData, routingStart, routingEnd]);

  return null;
}
