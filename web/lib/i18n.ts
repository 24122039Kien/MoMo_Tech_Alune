"use client";

import { createContext, useContext } from "react";

import type { AppLanguage } from "@/lib/settings";

// Ngôn ngữ hiển thị. LanguageProvider (components/LanguageProvider.tsx) giữ giá trị này:
// lần vẽ đầu luôn là tiếng Việt như server, nên không lệch hydration; đọc xong lựa chọn đã lưu
// mới chuyển sang tiếng Anh.
let current: AppLanguage = "vi";

export const LanguageContext = createContext<AppLanguage>("vi");

/** Chỉ LanguageProvider gọi, trước khi vẽ các component con. */
export function setCurrentLanguage(lang: AppLanguage): void {
  current = lang;
}

export function currentLanguage(): AppLanguage {
  return current;
}

/** Chọn câu theo ngôn ngữ hiện tại. Dùng được ở cả hàm ngoài component (thông báo, gợi ý). */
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
