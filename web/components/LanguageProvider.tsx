"use client";

import { Fragment, useEffect, useState, type ReactNode } from "react";

import { checkDemoToday } from "@/lib/api";
import { SIM_TODAY } from "@/lib/format";
import { LanguageContext, setCurrentLanguage } from "@/lib/i18n";
import { getActiveDisplayPrefs, SETTINGS_EVENT, type AppLanguage } from "@/lib/settings";

/**
 * App-wide language provider. The server cannot read localStorage so it always renders Vietnamese;
 * the initial browser render matches it (avoiding hydration mismatches), then switches to the saved
 * preference from Settings. Changing language remounts the subtree (via key) so all t() calls update.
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
