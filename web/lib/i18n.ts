"use client";

import { createContext, useContext } from "react";

import type { AppLanguage } from "@/lib/settings";

// Display language. LanguageProvider (components/LanguageProvider.tsx) owns this value:
// initial render is always Vietnamese to match the server and avoid hydration mismatch;
// once the saved preference is read, it switches to English.
let current: AppLanguage = "vi";

export const LanguageContext = createContext<AppLanguage>("vi");

/** Called only by LanguageProvider, before rendering child components. */
export function setCurrentLanguage(lang: AppLanguage): void {
  current = lang;
}

export function currentLanguage(): AppLanguage {
  return current;
}

/** Pick text for the current language. Works outside components too (notifications, suggestions). */
export function t(vi: string, en: string): string {
  return current === "en" ? en : vi;
}

export function useLanguage(): AppLanguage {
  return useContext(LanguageContext);
}

const EXPENSE_CAT_EN: Record<string, string> = {
  "Ăn uống": "Food & Dining",
  "Mua sắm": "Shopping",
  "Di chuyển": "Transport",
  "Nhà ở": "Housing",
  "Học tập": "Education",
  "Giải trí": "Entertainment",
  "Sức khỏe": "Health",
  "Hóa đơn": "Bills",
  "Khác": "Other",
};

export function translateExpenseCategory(cat: string, lang: AppLanguage): string {
  if (lang !== "en") return cat;
  return EXPENSE_CAT_EN[cat] ?? cat;
}
