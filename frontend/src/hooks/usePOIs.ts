import { useEffect } from "react";
import { useAppStore } from "@/store/appStore";
import { fetchActivityPOIs } from "@/lib/apiClient";

export function usePOIs(id: string | null) {
  const { poisCache, setPOIs, lang } = useAppStore();

  useEffect(() => {
    if (id === null) return;
    if (poisCache[id]) return;

    fetchActivityPOIs(id, lang)
      .then((data) => setPOIs(id, data))
      .catch((e) => console.error(`Failed to load POIs for activity ${id}:`, e));
  }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  return id !== null ? (poisCache[id] ?? null) : null;
}
