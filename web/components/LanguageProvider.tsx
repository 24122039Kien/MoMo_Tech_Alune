"use client";

import { Fragment, useEffect, useState, type ReactNode } from "react";

import { checkDemoToday } from "@/lib/api";
import { SIM_TODAY } from "@/lib/format";
import { LanguageContext, setCurrentLanguage } from "@/lib/i18n";
import { getActiveDisplayPrefs, SETTINGS_EVENT, type AppLanguage } from "@/lib/settings";

/**
 * Ngôn ngữ của cả app. Server không đọc được localStorage nên luôn vẽ tiếng Việt; lần vẽ đầu
 * ở trình duyệt cũng vậy (không lệch hydration), rồi mới đổi theo lựa chọn đã lưu trong Cài đặt.
 * Đổi ngôn ngữ thì vẽ lại toàn bộ cây con (key), để mọi chỗ dùng t() đều cập nhật.
 */
export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<AppLanguage>("vi");

  useEffect(() => checkDemoToday(SIM_TODAY), []);

  useEffect(() => {
    const sync = () => setLang(getActiveDisplayPrefs().language);
    sync();
    window.addEventListener(SETTINGS_EVENT, sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener(SETTINGS_EVENT, sync);
      window.removeEventListener("storage", sync);
    };
  }, []);

  setCurrentLanguage(lang);
  return (
    <LanguageContext.Provider value={lang}>
      <Fragment key={lang}>{children}</Fragment>
    </LanguageContext.Provider>
  );
}
