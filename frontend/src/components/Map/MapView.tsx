"use client";
import { useEffect, useRef, useState } from "react";
import mapboxgl from "mapbox-gl";
import "mapbox-gl/dist/mapbox-gl.css";
import { RouteLayer } from "./RouteLayer";
import { POILayer } from "./POILayer";
import { RoutePathLayer } from "./RoutePathLayer";
import { UserLocationLayer } from "./UserLocationLayer";
import { usePOIs } from "@/hooks/usePOIs";
import { useAppStore } from "@/store/appStore";
import { fetchActivityGeometry } from "@/lib/apiClient";

const INITIAL_CENTER: [number, number] = [11.4, 46.65];
const INITIAL_ZOOM = 8.5;
const INITIAL_PITCH = 50;
const INITIAL_BEARING = -10;

const STYLE_LIGHT = "mapbox://styles/mapbox/outdoors-v12";

export function MapView() {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<mapboxgl.Map | null>(null);
  const [mapReady, setMapReady] = useState(false);
  const [is3D, setIs3D] = useState(true);
  const {
    selectedId,
    setElevationData,
    isRoutingMode,
    routingStart,
    setRoutingStart,
    routingEnd,
    setRoutingEnd,
  } = useAppStore();
  const pois = usePOIs(selectedId);

  // Crosshair cursor while routing mode is active
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const canvas = map.getCanvas();
    canvas.style.cursor = isRoutingMode ? "crosshair" : "";
    return () => {
      canvas.style.cursor = "";
    };
  }, [mapReady, isRoutingMode]);

  // Restore 3D view when exiting routing mode
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || isRoutingMode) return;
    setIs3D(true);
    map.easeTo({ pitch: INITIAL_PITCH, duration: 800 });
  }, [isRoutingMode, mapReady]); // eslint-disable-line react-hooks/exhaustive-deps

  // Routing click handler
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || !isRoutingMode) return;

    const onMapClick = (e: mapboxgl.MapMouseEvent) => {
      const { lng, lat } = e.lngLat;

      if (!routingStart) {
        useAppStore.getState().setIsStartFromGPS(false);
        setRoutingStart({ lat, lon: lng });
      } else if (!routingEnd) {
        setRoutingEnd({ lat, lon: lng });
      }
    };

    map.on("click", onMapClick);
    return () => {
      map.off("click", onMapClick);
    };
  }, [mapReady, isRoutingMode, routingStart, routingEnd, setRoutingStart, setRoutingEnd]);

  // Elevation calculation when selection changes
  useEffect(() => {
    const map = mapRef.current;

    if (!map || !mapReady || selectedId === null) {
      if (selectedId === null) setElevationData(null);
      return;
    }

    let cancelled = false;

    const calculate = (coords: number[][]) => {
      if (cancelled) return;
      let min = Infinity;
      let max = -Infinity;
      let gain = 0;
      let prevEle: number | null = null;

      const step = Math.max(1, Math.floor(coords.length / 200));

      for (let i = 0; i < coords.length; i += step) {
        const [lng, lat] = coords[i];
        const ele = map.queryTerrainElevation([lng, lat], { exaggerated: false });
        if (ele != null) {
          if (ele < min) min = ele;
          if (ele > max) max = ele;
          if (prevEle !== null && ele > prevEle) gain += ele - prevEle;
          prevEle = ele;
        }
      }

      if (!cancelled && min !== Infinity) {
        setElevationData({
          min: Math.round(min),
          max: Math.round(max),
          gain: Math.round(gain),
        });
      }
    };

    // Fetch geometry immediately, then wait for map idle (terrain tiles fully loaded
    // after the flyTo animation) before querying elevation.
    let geomCache: number[][] | null = null;

    const runCalculation = () => {
      if (!cancelled && geomCache) calculate(geomCache);
    };

    fetchActivityGeometry(selectedId, "simplified").then((geom) => {
      if (cancelled || !geom?.coordinates) return;
      geomCache =
        geom.type === "MultiLineString"
          ? (geom.coordinates as number[][][]).flat()
          : (geom.coordinates as number[][]);

      // If map is already idle (no animation running), calculate immediately;
      // otherwise wait for the next idle event so terrain tiles are loaded.
      if (!map.isMoving() && !map.isZooming() && !map.isRotating()) {
        runCalculation();
      } else {
        map.once("idle", runCalculation);
      }
    });

    return () => {
      cancelled = true;
      map.off("idle", runCalculation);
    };
  }, [selectedId, mapReady, setElevationData]);

  // Init map once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const token = process.env.NEXT_PUBLIC_MAPBOX_TOKEN;
    if (!token) {
      console.error("NEXT_PUBLIC_MAPBOX_TOKEN is not set");
      return;
    }
    mapboxgl.accessToken = token;

    const map = new mapboxgl.Map({
      container: containerRef.current,
      style: STYLE_LIGHT,
      center: INITIAL_CENTER,
      zoom: INITIAL_ZOOM,
      pitch: INITIAL_PITCH,
      bearing: INITIAL_BEARING,
      antialias: true,
    });

    map.addControl(new mapboxgl.NavigationControl({ visualizePitch: true }), "top-right");
    map.addControl(new mapboxgl.ScaleControl({ unit: "metric" }), "bottom-right");

    map.on("load", () => {
      // Terrain
      map.addSource("mapbox-dem", {
        type: "raster-dem",
        url: "mapbox://mapbox.mapbox-terrain-dem-v1",
        tileSize: 512,
        maxzoom: 14,
      });
      map.setTerrain({ source: "mapbox-dem", exaggeration: 1.5 });

      // Sky
      map.addLayer({
        id: "sky",
        type: "sky",
        paint: {
          "sky-type": "atmosphere",
          "sky-atmosphere-sun": [0.0, 90.0],
          "sky-atmosphere-sun-intensity": 15,
        },
      });

      mapRef.current = map;
      setMapReady(true);
    });

    return () => {
      map.remove();
      mapRef.current = null;
      setMapReady(false);
    };
  }, []);

  // Toggle 2D / 3D
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    if (is3D) {
      if (!map.getSource("mapbox-dem")) {
        map.addSource("mapbox-dem", {
          type: "raster-dem",
          url: "mapbox://mapbox.mapbox-terrain-dem-v1",
          tileSize: 512,
          maxzoom: 14,
        });
      }
      map.setTerrain({ source: "mapbox-dem", exaggeration: 1.5 });
      map.easeTo({ pitch: INITIAL_PITCH, duration: 800 });
    } else {
      map.setTerrain(null);
      map.easeTo({ pitch: 0, bearing: 0, duration: 800 });
    }
  }, [is3D, mapReady]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="relative w-full h-full">
      <div ref={containerRef} className="w-full h-full" />

      {/* 2D / 3D toggle */}
      <button
        onClick={() => setIs3D((v) => !v)}
        title={is3D ? "Passa a 2D" : "Passa a 3D"}
        className="absolute bottom-10 right-3 z-10 flex items-center gap-1.5 bg-background/90 backdrop-blur-sm border border-border rounded-lg px-3 py-1.5 text-xs font-bold shadow-md hover:bg-muted transition-colors select-none"
      >
        {is3D ? (
          <>
            <svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/></svg>
            2D
          </>
        ) : (
          <>
            <svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/></svg>
            3D
          </>
        )}
      </button>

      {mapReady && mapRef.current && (
        <>
          <RouteLayer map={mapRef.current} />
          <POILayer map={mapRef.current} pois={pois} />
          <RoutePathLayer map={mapRef.current} />
          <UserLocationLayer map={mapRef.current} />
        </>
      )}
    </div>
  );
}
