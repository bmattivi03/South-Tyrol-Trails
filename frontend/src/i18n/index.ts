import it from "./it.json";
import en from "./en.json";
import de from "./de.json";
import type { Lang } from "@/types";

const translations = { it, en, de } as const;

export function t(lang: Lang, key: string): string {
  const dict = translations[lang] as Record<string, string>;
  return dict[key] ?? key;
}
