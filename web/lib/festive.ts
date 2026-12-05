/**
 * Vietnamese holiday & personal birthday effects system.
 * Stored in localStorage (alune.festive_settings) and dispatches `alune:festive-changed`
 * so changes on the Settings page take effect immediately across the app.
 */

export type FestiveTheme =
  | "christmas"
  | "tet"
  | "valentine"
  | "women_day"
  | "mid_autumn"
  | "national_day"
  | "birthday";

export type FestiveMode = "auto" | "off" | FestiveTheme;

export interface FestiveSettings {
  mode: FestiveMode;
  /** YYYY-MM-DD format (uses MM-DD to auto-trigger on the user's birthday) */
  birthday: string;
  /** Toggle falling particle effects on screen (snow, petals, confetti...) */
  fallingParticles: boolean;
}

export interface FestiveThemeConfig {
  id: FestiveTheme;
  icon: string;
  labelVi: string;
  labelEn: string;
  glyphs: string[];
  lightColors: string[];
  borderColor: string;
  glowColor: string;
  /** 4 corner ornament clusters: [top-left, top-right, bottom-left, bottom-right] */
  corners: [string, string, string, string];
  flakeColorLight: string;
  flakeColorDark: string;
  greetingVi?: string;
  greetingEn?: string;
}

export const FESTIVE_STORAGE_KEY = "alune.festive_settings";
export const FESTIVE_EVENT = "alune:festive-changed";

export const FESTIVE_CONFIGS: Record<FestiveTheme, FestiveThemeConfig> = {
  christmas: {
    id: "christmas",
    icon: "🎄",
    labelVi: "Giáng sinh",
    labelEn: "Christmas",
    glyphs: ["❄", "✦", "❄", "•"],
    lightColors: ["#A99BEF", "#65B995", "#E58BAF", "#E6BD70", "#C5B8FF", "#DF8FB7"],
    borderColor: "rgba(169, 155, 239, 0.35)",
    glowColor: "rgba(169, 155, 239, 0.16)",
    corners: ["🎄❄️", "🔔✨", "❄️🎁", "⛄🎄"],
    flakeColorLight: "#8172d5",
    flakeColorDark: "#e6ecff",
  },
  tet: {
    id: "tet",
    icon: "🧧",
    labelVi: "Tết Nguyên Đán",
    labelEn: "Lunar New Year",
    glyphs: ["🌸", "🌼", "🧧", "✨"],
    lightColors: ["#E55353", "#F4C44E", "#FF8FA3", "#F4C44E", "#E55353", "#FFD97D"],
    borderColor: "rgba(244, 196, 78, 0.52)",
    glowColor: "rgba(229, 83, 83, 0.16)",
    corners: ["🏮🌸", "🌼🏮", "🧧✨", "🌸🧧"],
    flakeColorLight: "#d9534f",
    flakeColorDark: "#ffd97d",
  },
  valentine: {
    id: "valentine",
    icon: "💗",
    labelVi: "Valentine 14/2",
    labelEn: "Valentine's Day",
    glyphs: ["💗", "💖", "💕", "✦"],
    lightColors: ["#E58BAF", "#F4A3C4", "#A99BEF", "#E58BAF", "#C5B8FF", "#F4A3C4"],
    borderColor: "rgba(229, 139, 175, 0.42)",
    glowColor: "rgba(229, 139, 175, 0.18)",
    corners: ["💘🌸", "💖✨", "💕🌷", "💌💗"],
    flakeColorLight: "#d65d91",
    flakeColorDark: "#f6a9cc",
  },
  women_day: {
    id: "women_day",
    icon: "🌷",
    labelVi: "8/3 & 20/10",
    labelEn: "Women's Day (8/3 & 20/10)",
    glyphs: ["🌷", "🌹", "🌸", "✨"],
    lightColors: ["#E58BAF", "#A99BEF", "#65B995", "#F4A3C4", "#C5B8FF", "#E6BD70"],
    borderColor: "rgba(229, 139, 175, 0.38)",
    glowColor: "rgba(169, 155, 239, 0.16)",
    corners: ["💐🌷", "🌹✨", "🌸🎀", "🌷💐"],
    flakeColorLight: "#c85b8a",
    flakeColorDark: "#f3b0cf",
  },
  mid_autumn: {
    id: "mid_autumn",
    icon: "🏮",
    labelVi: "Trung thu",
    labelEn: "Mid-Autumn Festival",
    glyphs: ["🏮", "🌕", "⭐", "✨"],
    lightColors: ["#E6BD70", "#F28B50", "#A99BEF", "#F4C44E", "#E58BAF", "#C5B8FF"],
    borderColor: "rgba(230, 189, 112, 0.42)",
    glowColor: "rgba(230, 189, 112, 0.16)",
    corners: ["🏮🌕", "⭐🏮", "🥮✨", "🐇🌕"],
    flakeColorLight: "#c98b2c",
    flakeColorDark: "#f8d486",
  },
  national_day: {
    id: "national_day",
    icon: "⭐",
    labelVi: "30/4 & Quốc khánh 2/9",
    labelEn: "Vietnam Holidays (30/4 & 2/9)",
    glyphs: ["⭐", "✨", "🌟", "✦"],
    lightColors: ["#E04F5F", "#F4C44E", "#E04F5F", "#F4C44E", "#E04F5F", "#F4C44E"],
    borderColor: "rgba(224, 79, 95, 0.36)",
    glowColor: "rgba(244, 196, 78, 0.18)",
    corners: ["🇻🇳⭐", "🌟🇻🇳", "✨🎆", "⭐🎉"],
    flakeColorLight: "#d94b4b",
    flakeColorDark: "#f7d060",
  },
  birthday: {
    id: "birthday",
    icon: "🎂",
    labelVi: "Sinh nhật",
    labelEn: "Birthday",
    glyphs: ["🎉", "🎂", "🎈", "🎊", "✨"],
    lightColors: ["#A99BEF", "#E58BAF", "#65B995", "#E6BD70", "#7DB2FF", "#DF8FB7"],
    borderColor: "rgba(169, 155, 239, 0.42)",
    glowColor: "rgba(229, 139, 175, 0.18)",
    corners: ["🎈🎉", "🎊🎈", "🎁✨", "🎂🎉"],
    flakeColorLight: "#8172d5",
    flakeColorDark: "#f0e8ff",
  },
};

export const FESTIVE_MODE_OPTIONS: Array<{
  value: FestiveMode;
  icon: string;
  labelVi: string;
  labelEn: string;
}> = [
  { value: "auto", icon: "✨", labelVi: "Tự động theo ngày", labelEn: "Auto by date" },
  { value: "off", icon: "🚫", labelVi: "Tắt hiệu ứng", labelEn: "Off" },
  { value: "christmas", icon: "🎄", labelVi: "Giáng sinh", labelEn: "Christmas" },
  { value: "tet", icon: "🧧", labelVi: "Tết Nguyên Đán", labelEn: "Lunar New Year" },
  { value: "valentine", icon: "💗", labelVi: "Valentine 14/2", labelEn: "Valentine's Day" },
  { value: "women_day", icon: "🌷", labelVi: "8/3 & 20/10", labelEn: "8/3 & 20/10" },
  { value: "mid_autumn", icon: "🏮", labelVi: "Trung thu", labelEn: "Mid-Autumn" },
  { value: "national_day", icon: "⭐", labelVi: "30/4 & 2/9", labelEn: "30/4 & 2/9" },
  { value: "birthday", icon: "🎂", labelVi: "Sinh nhật", labelEn: "Birthday" },
];

export const DEFAULT_FESTIVE_SETTINGS: FestiveSettings = {
  mode: "auto",
  birthday: "",
  fallingParticles: true,
};

export function loadFestiveSettings(): FestiveSettings {
  if (typeof window === "undefined") return DEFAULT_FESTIVE_SETTINGS;
  try {
    const raw = window.localStorage.getItem(FESTIVE_STORAGE_KEY);
    if (!raw) return DEFAULT_FESTIVE_SETTINGS;
    const parsed = JSON.parse(raw) as Partial<FestiveSettings>;
    const validModes = new Set<string>(FESTIVE_MODE_OPTIONS.map((o) => o.value));
    return {
      mode: parsed.mode && validModes.has(parsed.mode) ? (parsed.mode as FestiveMode) : "auto",
      birthday: typeof parsed.birthday === "string" ? parsed.birthday : "",
      fallingParticles:
        typeof parsed.fallingParticles === "boolean" ? parsed.fallingParticles : true,
    };
  } catch {
    return DEFAULT_FESTIVE_SETTINGS;
  }
}

export function saveFestiveSettings(next: FestiveSettings): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(FESTIVE_STORAGE_KEY, JSON.stringify(next));
    window.dispatchEvent(new CustomEvent(FESTIVE_EVENT));
  } catch {
    // ignore
  }
}

/**
 * Automatically detect the festival for the current date and user's configured birthday.
 */
export function detectFestivalForDate(now: Date, birthday?: string): FestiveTheme | null {
  const month = now.getMonth() + 1; // 1..12
  const day = now.getDate(); // 1..31

  // 1. Highest priority: matches the user's entered birthday month/day (YYYY-MM-DD)
  if (birthday && /^\d{4}-\d{2}-\d{2}$/.test(birthday)) {
    const bMonth = Number(birthday.slice(5, 7));
    const bDay = Number(birthday.slice(8, 10));
    if (bMonth === month && bDay === day) {
      return "birthday";
    }
  }

  // 2. Fixed holidays & major festive seasons in Vietnam
  if ((month === 1 && day >= 20) || (month === 2 && day <= 12) || (month === 1 && day <= 3)) {
    return "tet";
  }
  if (month === 2 && day >= 13 && day <= 15) {
    return "valentine";
  }
  if ((month === 3 && day >= 7 && day <= 9) || (month === 10 && day >= 19 && day <= 21)) {
    return "women_day";
  }
  if (
    (month === 4 && day >= 29) ||
    (month === 5 && day <= 2) ||
    (month === 9 && day >= 1 && day <= 3)
  ) {
    return "national_day";
  }
  if ((month === 9 && day >= 15) || (month === 10 && day <= 5)) {
    return "mid_autumn";
  }
  if (month === 12 && day >= 1 && day <= 26) {
    return "christmas";
  }
  return null;
}

export function resolveActiveFestival(
  settings: FestiveSettings,
  now: Date = new Date(),
): FestiveTheme | null {
  if (settings.mode === "off") return null;
  if (settings.mode === "auto") return detectFestivalForDate(now, settings.birthday);
  return settings.mode;
}
