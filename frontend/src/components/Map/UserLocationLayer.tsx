"use client";
import { useEffect, useRef, useState } from "react";
import mapboxgl from "mapbox-gl";
import { useAppStore } from "@/store/appStore";

interface Props {
  map: mapboxgl.Map;
}

const NAV_ZOOM = 18;
const NAV_PITCH = 60;
const NAV_CAMERA_MS = 600;

// SVG navigation arrow pointing "up" (north). Marker.setRotation() rotates it in map space.
function createNavArrowElement(): HTMLElement {
  const el = document.createElement("div");
  el.style.cssText = "position:relative;display:flex;align-items:center;justify-content:center;";
  el.innerHTML = `
    <div style="position:absolute;width:44px;height:44px;background:rgba(59,130,246,0.18);border-radius:50%;animation:ping 1.5s cubic-bezier(0,0,0.2,1) infinite;"></div>
    <svg xmlns="http://www.w3.org/2000/svg" width="34" height="34" viewBox="0 0 34 34"
      style="filter:drop-shadow(0 2px 5px rgba(0,0,0,0.45));">
      <circle cx="17" cy="17" r="16" fill="rgba(59,130,246,0.15)"/>
      <polygon points="17,4 26,28 17,22 8,28" fill="#3b82f6" stroke="white" stroke-width="1.8" stroke-linejoin="round"/>
      <circle cx="17" cy="17" r="3.5" fill="white"/>
    </svg>
  `;
  return el;
}

export function UserLocationLayer({ map }: Props) {
  const { isNavigating, userLocation, setUserLocation } = useAppStore();
  const markerRef = useRef<mapboxgl.Marker | null>(null);
  const watchIdRef = useRef<number | null>(null);
  const [needsCompassPermission, setNeedsCompassPermission] = useState(false);

  // 1. Geolocation watcher — uses GPS movement heading as fallback when no compass
  useEffect(() => {
    if (!isNavigating) {
      if (watchIdRef.current !== null) {
        navigator.geolocation.clearWatch(watchIdRef.current);
        watchIdRef.current = null;
      }
      return;
    }

    watchIdRef.current = navigator.geolocation.watchPosition(
      (pos) => {
        const currentLoc = useAppStore.getState().userLocation;
        const compassHeading = currentLoc?.heading ?? null;
        // Geolocation API provides movement heading when speed > 0
        const gpsHeading =
          pos.coords.heading != null && !isNaN(pos.coords.heading)
            ? pos.coords.heading
            : null;
        setUserLocation({
          lat: pos.coords.latitude,
          lon: pos.coords.longitude,
          accuracy: pos.coords.accuracy,
          heading: compassHeading ?? gpsHeading,
        });
      },
      (err) => console.error("GPS Error:", err.message),
      { enableHighAccuracy: true, maximumAge: 1000, timeout: 10000 }
    );

    return () => {
      if (watchIdRef.current !== null) navigator.geolocation.clearWatch(watchIdRef.current);
    };
  }, [isNavigating, setUserLocation]);

  // 2. Compass / Device Orientation
  useEffect(() => {
    if (!isNavigating) return;

    const handleOrientation = (e: any) => {
      let heading = e.webkitCompassHeading || (e.absolute ? e.alpha : null);
      if (heading !== null && heading !== undefined) {
        if (!e.webkitCompassHeading && e.absolute) heading = 360 - heading;
        const currentLoc = useAppStore.getState().userLocation;
        if (currentLoc) setUserLocation({ ...currentLoc, heading });
      }
    };

    if (typeof (DeviceOrientationEvent as any).requestPermission === "function") {
      setNeedsCompassPermission(true);
    } else {
      window.addEventListener("deviceorientation", handleOrientation, true);
      window.addEventListener("deviceorientationabsolute", handleOrientation, true);
    }

    return () => {
      window.removeEventListener("deviceorientation", handleOrientation);
      window.removeEventListener("deviceorientationabsolute", handleOrientation);
    };
  }, [isNavigating, setUserLocation]);

  // 3. Marker placement + camera follow
  useEffect(() => {
    if (!userLocation) {
      if (markerRef.current) {
        markerRef.current.remove();
        markerRef.current = null;
      }
      return;
    }

    if (!markerRef.current) {
      markerRef.current = new mapboxgl.Marker({
        element: createNavArrowElement(),
        // rotationAlignment:'map' means setRotation() treats degrees as geographic bearing
        rotationAlignment: "map",
        pitchAlignment: "map",
        rotation: userLocation.heading ?? 0,
      })
        .setLngLat([userLocation.lon, userLocation.lat])
        .addTo(map);
    } else {
      markerRef.current.setLngLat([userLocation.lon, userLocation.lat]);
    }

    // Keep arrow pointed in travel direction (setRotation works in map/geographic space)
    markerRef.current.setRotation(userLocation.heading ?? 0);

    if (isNavigating) {
      const opts: mapboxgl.EaseToOptions = {
        center: [userLocation.lon, userLocation.lat],
        zoom: NAV_ZOOM,
        pitch: NAV_PITCH,
        duration: NAV_CAMERA_MS,
        essential: true,
      };
      // Rotate the map to face travel direction when heading is known
      if (userLocation.heading !== null) {
        opts.bearing = userLocation.heading;
      }
      map.easeTo(opts);
    }
  }, [userLocation, map, isNavigating]);

  const requestPermission = async () => {
    try {
      const res = await (DeviceOrientationEvent as any).requestPermission();
      if (res === "granted") {
        setNeedsCompassPermission(false);
        window.location.reload();
      }
    } catch (e) {
      console.error(e);
    }
  };

  if (needsCompassPermission && isNavigating) {
    return (
      <button
        onClick={requestPermission}
        className="absolute top-20 left-1/2 -translate-x-1/2 z-[100] bg-blue-600 text-white px-4 py-2 rounded-full font-bold shadow-2xl animate-bounce text-sm"
      >
        🧭 Attiva Rotazione Mappa
      </button>
    );
  }

  return null;
}
