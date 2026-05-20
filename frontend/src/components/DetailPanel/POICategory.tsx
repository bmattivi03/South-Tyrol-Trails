"use client";
import { type POICategory, type POIItem, type Lang, POI_COLORS, POI_ICONS } from "@/types";
import { t } from "@/i18n";
import { useAppStore } from "@/store/appStore";

interface Props {
  category: POICategory;
  items: POIItem[];
  lang: Lang;
}

export function POICategorySection({ category, items, lang }: Props) {
  const { activePOICategories, togglePOICategory } = useAppStore();
  const isActive = activePOICategories.has(category);
  const color = POI_COLORS[category];
  const icon = POI_ICONS[category];

  if (items.length === 0) return null;

  return (
    <div className="mb-4">
      {/* Category header — click to toggle */}
      <button
        onClick={() => togglePOICategory(category)}
        className="flex items-center gap-2 w-full mb-1.5 group"
      >
        <div
          className="w-2.5 h-2.5 rounded-full flex-shrink-0 transition-opacity"
          style={{ background: color, opacity: isActive ? 1 : 0.25 }}
        />
        <span
          className={`text-xs font-semibold uppercase tracking-wider transition-colors ${
            isActive ? "text-foreground" : "text-muted-foreground/50"
          }`}
        >
          {icon} {t(lang, `poi.${category}`)}
        </span>
        <span className="ml-auto text-xs text-muted-foreground">{items.length}</span>
        {/* Eye icon */}
        <svg
          xmlns="http://www.w3.org/2000/svg"
          width="12"
          height="12"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          className={`flex-shrink-0 transition-opacity ${
            isActive ? "opacity-60" : "opacity-20"
          }`}
        >
          {isActive ? (
            <>
              <path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z" />
              <circle cx="12" cy="12" r="3" />
            </>
          ) : (
            <>
              <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94" />
              <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19" />
              <line x1="1" y1="1" x2="23" y2="23" />
            </>
          )}
        </svg>
      </button>

      {/* POI list */}
      {isActive && (
        <ul className="space-y-1.5 pl-4 border-l-2" style={{ borderColor: `${color}40` }}>
          {items.slice(0, 15).map((poi) => (
            <li key={poi.id}>
              <div className="flex items-start justify-between gap-1">
                <span className="text-sm font-medium leading-tight line-clamp-1">
                  {poi.title}
                </span>
                <span className="text-xs text-muted-foreground whitespace-nowrap flex-shrink-0">
                  {poi.distanceM < 1000
                    ? `${poi.distanceM}m`
                    : `${(poi.distanceM / 1000).toFixed(1)}km`}
                </span>
              </div>
              {poi.contact.address && (
                <p className="text-xs text-muted-foreground">{poi.contact.address}</p>
              )}
              {poi.contact.city && (
                <p className="text-xs text-muted-foreground">{poi.contact.city}</p>
              )}
              {poi.contact.phone && (
                <a
                  href={`tel:${poi.contact.phone}`}
                  className="text-xs text-blue-600 hover:underline block"
                >
                  📞 {poi.contact.phone}
                </a>
              )}
              {poi.contact.url && (
                <a
                  href={poi.contact.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-xs text-blue-600 hover:underline block truncate"
                >
                  🌐 {poi.contact.url.replace(/^https?:\/\//, "")}
                </a>
              )}
            </li>
          ))}
          {items.length > 15 && (
            <li className="text-xs text-muted-foreground italic">
              + {items.length - 15} altri
            </li>
          )}
        </ul>
      )}
    </div>
  );
}
