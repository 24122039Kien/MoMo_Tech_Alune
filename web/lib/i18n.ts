"use client";

import { useEffect, useState } from "react";

import { usePersona } from "@/lib/session";
import {
  getActiveDisplayPrefs,
  loadAppSettings,
  SETTINGS_EVENT,
  type AppLanguage,
} from "@/lib/settings";

export function useLanguage(): AppLanguage {
  const session = usePersona();
  const userId = session.status === "ready" ? session.persona.user_id : null;
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const sync = () => setTick((t) => t + 1);
    window.addEventListener(SETTINGS_EVENT, sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener(SETTINGS_EVENT, sync);
      window.removeEventListener("storage", sync);
    };
  }, []);

  void tick;
  if (userId) {
    return loadAppSettings(userId).general.language;
  }
  return getActiveDisplayPrefs().language;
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
