"use client";

import { useEffect, useState } from "react";

import {
  getActiveDisplayPrefs,
  SETTINGS_EVENT,
  type AppLanguage,
} from "@/lib/settings";

export function useLanguage(): AppLanguage {
  const [lang, setLang] = useState<AppLanguage>(
    () => getActiveDisplayPrefs().language,
  );

  useEffect(() => {
    const sync = () => setLang(getActiveDisplayPrefs().language);
    window.addEventListener(SETTINGS_EVENT, sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener(SETTINGS_EVENT, sync);
      window.removeEventListener("storage", sync);
    };
  }, []);

  return lang;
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
