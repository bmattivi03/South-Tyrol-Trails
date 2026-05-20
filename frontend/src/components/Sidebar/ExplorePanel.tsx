"use client";
import { useMemo, useState, useEffect, useCallback } from "react";
import { useAppStore } from "@/store/appStore";
import { t } from "@/i18n";
import { type City, type LengthPreset, CITIES } from "@/types";
import { HikeCard } from "./HikeCard";

const LENGTH_PRESETS: { key: LengthPreset; label: string; min: number; max: number }[] = [
  { key: "short",  label: "filter.short",  min: 0,   max: 10  },
  { key: "medium", label: "filter.medium", min: 10,  max: 25  },
  { key: "long",   label: "filter.long",   min: 25,  max: 9999 },
  { key: "all",    label: "filter.all",    min: 0,   max: 9999 },
];

export function ExplorePanel() {
  const {
    lang,
    hikes,
    activeKind,
    setActiveKind,
    fetchActivities,
    lengthPreset,
    setLengthPreset,
    selectedZone,
    setSelectedZone,
    searchQuery,
    setSearchQuery,
    selectedId,
    selectHike,
  } = useAppStore();

  const [inputValue, setInputValue] = useState(searchQuery);

  useEffect(() => {
    const id = setTimeout(() => setSearchQuery(inputValue), 180);
    return () => clearTimeout(id);
  }, [inputValue, setSearchQuery]);

  const preset = LENGTH_PRESETS.find((p) => p.key === lengthPreset) ?? LENGTH_PRESETS[3];

  const filtered = useMemo(() => {
    const q = searchQuery.toLowerCase();
    return hikes.filter((h) => {
      if (h.lengthKm < preset.min || h.lengthKm > preset.max) return false;
      if (selectedZone !== "all" && !h.cities.includes(selectedZone)) return false;
      if (q) {
        const title = h.title[lang] || h.title.it || h.title.en || h.title.de || "";
        if (!title.toLowerCase().includes(q)) return false;
      }
      return true;
    });
  }, [hikes, preset, selectedZone, searchQuery, lang]);

  const handleKindSwitch = useCallback(
    (kind: "hiking" | "cycling") => {
      if (kind === activeKind) return;
      setActiveKind(kind);
      fetchActivities(kind);
    },
    [activeKind, setActiveKind, fetchActivities]
  );

  const handleHikeClick = useCallback(
    (id: string) => selectHike(id === selectedId ? null : id),
    [selectedId, selectHike]
  );

  return (
    <>
      {/* Activity type toggle */}
      <div className="p-3 border-b border-border">
        <div className="flex rounded-xl overflow-hidden border border-border bg-muted/40">
          <button
            onClick={() => handleKindSwitch("hiking")}
            className={`flex-1 py-2.5 text-xs font-bold transition-colors flex items-center justify-center gap-1.5 ${
              activeKind === "hiking"
                ? "bg-amber-500 text-white shadow-sm"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            🥾 {t(lang, "activity.hiking")}
          </button>
          <button
            onClick={() => handleKindSwitch("cycling")}
            className={`flex-1 py-2.5 text-xs font-bold transition-colors flex items-center justify-center gap-1.5 ${
              activeKind === "cycling"
                ? "bg-amber-500 text-white shadow-sm"
                : "text-muted-foreground hover:text-foreground"
            }`}
          >
            🚴 {t(lang, "activity.cycling")}
          </button>
        </div>
      </div>

      {/* Search */}
      <div className="px-3 pt-3 pb-2">
        <input
          type="text"
          value={inputValue}
          onChange={(e) => setInputValue(e.target.value)}
          placeholder={t(lang, "sidebar.search")}
          className="w-full rounded-lg border border-border bg-muted px-3 py-2 text-sm placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-amber-500/50"
        />
      </div>

      {/* Filters row */}
      <div className="px-3 pb-3 border-b border-border space-y-2">
        {/* Length presets */}
        <div className="flex gap-1">
          {LENGTH_PRESETS.map((p) => (
            <button
              key={p.key}
              onClick={() => setLengthPreset(p.key)}
              className={`flex-1 text-[10px] font-bold py-1.5 rounded-lg border transition-colors ${
                lengthPreset === p.key
                  ? "bg-amber-500 text-white border-amber-500"
                  : "border-border text-muted-foreground hover:border-amber-400 hover:text-foreground"
              }`}
            >
              {t(lang, p.label)}
            </button>
          ))}
        </div>

        {/* Zone dropdown */}
        <select
          value={selectedZone}
          onChange={(e) => setSelectedZone(e.target.value as City | "all")}
          className="w-full rounded-lg border border-border bg-muted px-2 py-1.5 text-xs text-foreground focus:outline-none focus:ring-2 focus:ring-amber-500/50"
        >
          <option value="all">{t(lang, "filter.allZones")}</option>
          {CITIES.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
      </div>

      {/* Results count */}
      <div className="px-3 py-2 text-xs text-muted-foreground">
        <span className="font-semibold text-foreground">{filtered.length}</span>{" "}
        {t(lang, "sidebar.results")}
      </div>

      {/* Card grid */}
      <div className="flex-1 overflow-y-auto px-2 pb-2">
        {filtered.length === 0 ? (
          <p className="text-sm text-muted-foreground text-center py-8">
            {t(lang, "sidebar.noResults")}
          </p>
        ) : (
          <div className="grid grid-cols-2 gap-2">
            {filtered.map((hike) => (
              <HikeCard
                key={hike.id}
                hike={hike}
                isSelected={hike.id === selectedId}
                lang={lang}
                onClick={() => handleHikeClick(hike.id)}
              />
            ))}
          </div>
        )}
      </div>
    </>
  );
}
