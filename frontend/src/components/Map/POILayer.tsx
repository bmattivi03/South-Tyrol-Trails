"use client";
import { useEffect, useRef } from "react";
import mapboxgl from "mapbox-gl";
import { useAppStore } from "@/store/appStore";
import { type POISet, type POICategory, POI_COLORS, POI_ICONS } from "@/types";

interface Props {
  map: mapboxgl.Map;
  pois: POISet | null;
}

export function POILayer({ map, pois }: Props) {
  const { activePOICategories } = useAppStore();
  const markersRef = useRef<mapboxgl.Marker[]>([]);
  const activePopupRef = useRef<mapboxgl.Popup | null>(null);

  useEffect(() => {
    // Clear previous markers
    markersRef.current.forEach((m) => m.remove());
    markersRef.current = [];
    activePopupRef.current = null;

    if (!pois) return;

    (Object.keys(pois) as POICategory[]).forEach((cat) => {
      if (!activePOICategories.has(cat)) return;
      const color = POI_COLORS[cat];
      const icon = POI_ICONS[cat];

      pois[cat].forEach((poi) => {
        if (!poi.lat || !poi.lon) return;

        // Wrapper: fixed size
        const wrapper = document.createElement("div");
        wrapper.style.cssText = "width:28px;height:28px;cursor:pointer;";

        // Inner: all visual styling
        const el = document.createElement("div");
        el.textContent = icon;
        el.style.cssText = [
          "display:flex",
          "align-items:center",
          "justify-content:center",
          "width:28px",
          "height:28px",
          "border-radius:8px",
          `background:${color}`,
          "border:2px solid rgba(255,255,255,0.9)",
          "box-shadow:0 2px 6px rgba(0,0,0,0.5)",
          "font-size:14px",
          "line-height:1",
          "user-select:none",
          "transition:filter 0.15s ease,box-shadow 0.15s ease",
        ].join(";");
        wrapper.appendChild(el);

        wrapper.addEventListener("mouseenter", () => {
          el.style.filter = "brightness(1.3)";
          el.style.boxShadow = "0 4px 14px rgba(0,0,0,0.7)";
        });
        wrapper.addEventListener("mouseleave", () => {
          el.style.filter = "";
          el.style.boxShadow = "0 2px 6px rgba(0,0,0,0.5)";
        });

        const dist =
          poi.distanceM < 1000
            ? `${poi.distanceM}m`
            : `${(poi.distanceM / 1000).toFixed(1)}km`;

        const contactLines = [
          poi.contact.address || poi.contact.city
            ? `<div style="margin-top:4px;color:#4b5563;font-size:12px">${[poi.contact.address, poi.contact.city].filter(Boolean).join(", ")}</div>`
            : "",
          poi.contact.phone
            ? `<div style="margin-top:4px"><a href="tel:${poi.contact.phone}" style="color:#2563eb;text-decoration:none;font-weight:600;font-size:12px">📞 ${poi.contact.phone}</a></div>`
            : "",
          poi.contact.url
            ? `<div style="margin-top:4px"><a href="${poi.contact.url}" target="_blank" rel="noreferrer" style="color:#2563eb;text-decoration:none;font-weight:600;font-size:12px">🌐 Sito web ↗</a></div>`
            : "",
        ]
          .filter(Boolean)
          .join("");

        const popup = new mapboxgl.Popup({ 
          offset: 12, 
          maxWidth: "260px",
          closeButton: false,
          focusAfterOpen: false,
          closeOnClick: true // Ensure it closes when map is clicked
        }).setHTML(
          `<div style="font-family:inherit;padding:4px">
            <div style="font-weight:700;font-size:14px;color:#111827;line-height:1.2;margin-bottom:2px">${poi.title}</div>
            <div style="color:#6b7280;font-size:11px;font-weight:500;margin-bottom:8px">${dist} dal percorso</div>
            <div style="border-top:1px solid #f3f4f6;padding-top:6px">
              ${contactLines || '<div style="color:#9ca3af;font-size:11px;font-style:italic">Nessun contatto disponibile</div>'}
            </div>
          </div>`
        );

        const marker = new mapboxgl.Marker({ element: wrapper })
          .setLngLat([poi.lon, poi.lat])
          .setPopup(popup)
          .addTo(map);

        // Manage click to open popup exclusively
        wrapper.addEventListener("click", (e) => {
          e.stopPropagation(); // Prevents map from toggling trail selection, but not popup closing
          
          if (activePopupRef.current && activePopupRef.current !== popup) {
            activePopupRef.current.remove();
          }
          
          if (popup.isOpen()) {
            popup.remove();
            activePopupRef.current = null;
          } else {
            marker.togglePopup();
            activePopupRef.current = popup;
          }
        });

        markersRef.current.push(marker);
      });
    });
  }, [pois, activePOICategories, map]);

  return null;
}
