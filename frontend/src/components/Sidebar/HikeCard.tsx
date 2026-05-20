"use client";
import type { HikeIndex, Lang } from "@/types";
import { POI_ICONS } from "@/types";

interface Props {
  hike: HikeIndex;
  isSelected: boolean;
  lang: Lang;
  onClick: () => void;
}

export function HikeCard({ hike, isSelected, lang, onClick }: Props) {
  const title = hike.title[lang] || hike.title.it || hike.title.en || hike.title.de || "—";
  const city = hike.cities[0] ?? null;

  const poiIcons = Object.entries(hike.poiCounts)
    .filter(([, count]) => count > 0)
    .slice(0, 3)
    .map(([cat]) => (POI_ICONS as Record<string, string>)[cat] ?? "")
    .join(" ");

  return (
    <button
      onClick={onClick}
      className={`w-full text-left p-2.5 rounded-xl transition-all border flex flex-col gap-1.5 ${
        isSelected
          ? "bg-amber-500/10 border-amber-500/50 shadow-sm"
          : "border-border hover:bg-muted/60 hover:border-border"
      }`}
    >
      <p
        className={`text-xs font-semibold leading-snug line-clamp-2 ${
          isSelected ? "text-amber-600" : "text-foreground"
        }`}
      >
        {title}
      </p>

      <div className="flex items-center justify-between gap-1 mt-auto">
        <span className="text-[10px] font-bold text-amber-500 bg-amber-500/10 px-1.5 py-0.5 rounded-full whitespace-nowrap">
          {hike.lengthKm.toFixed(1)} km
        </span>
        {poiIcons && (
          <span className="text-[11px] leading-none">{poiIcons}</span>
        )}
      </div>

      {city && (
        <p className="text-[10px] text-muted-foreground truncate">{city}</p>
      )}
    </button>
  );
}
