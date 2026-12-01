"use client";

export type AppLanguage = "vi" | "en";
export type AppTheme = "light" | "dark" | "system";
export type AppCurrency = "VND" | "USD" | "EUR";
export type DateFormatOption = "DD/MM/YYYY" | "MM/DD/YYYY" | "YYYY-MM-DD";
export type TimezoneOption = "GMT+7" | "GMT+0" | "GMT+8" | "GMT+9";
export type ReportFrequency = "off" | "daily" | "weekly" | "monthly";
export type AiStyle = "friendly" | "professional" | "concise";
export type AiProactivity = "reactive" | "proactive";
export type AiAnalysisFrequency = "daily" | "weekly" | "monthly";
export type AiPriorityGoal = "save" | "control" | "debt" | "invest";
export type PrimaryBalanceView = "available" | "total_assets";

export interface DashboardWidgetsConfig {
  totalAssets: boolean;
  dailySpend: boolean;
  summaryCards: boolean;
  upcomingBills: boolean;
  recentTransactions: boolean;
}

export interface AppSettings {
  general: {
    language: AppLanguage;
    theme: AppTheme;
    currency: AppCurrency;
    dateFormat: DateFormatOption;
    timezone: TimezoneOption;
  };
  notifications: {
    budgetExceeded: boolean;
    billDue: boolean;
    goalReminder: boolean;
    newTransaction: boolean;
    reportFrequency: ReportFrequency;
    anomalyAlert: boolean;
    quietStart: string; // "HH:mm"
    quietEnd: string; // "HH:mm"
  };
  security: {
    biometricEnabled: boolean;
    pinLockApp: boolean;
    dataAnalyticsAccess: boolean;
    personalizationAccess: boolean;
  };
  ai: {
    style: AiStyle;
    proactivity: AiProactivity;
    proactiveCategory: string;
    proactiveThresholdPct: number;
    analysisFrequency: AiAnalysisFrequency;
    priorityGoal: AiPriorityGoal;
    allowTransactions: boolean;
    allowBudget: boolean;
    allowGoals: boolean;
    requireActionConfirm: boolean;
  };
  budget: {
    monthlyDefault: number;
    alertThresholds: number[]; // subset of [50, 80, 100]
    autoSetupNextMonth: boolean;
    rolloverUnused: boolean;
    priorityCategories: string[];
  };
  display: {
    hideBalanceByDefault: boolean;
    hideAmountInNotifications: boolean;
    primaryBalanceView: PrimaryBalanceView;
    dashboardWidgets: DashboardWidgetsConfig;
  };
}

export const DEFAULT_APP_SETTINGS: AppSettings = {
  general: {
    language: "vi",
    theme: "light",
    currency: "VND",
    dateFormat: "DD/MM/YYYY",
    timezone: "GMT+7",
  },
  notifications: {
    budgetExceeded: true,
    billDue: true,
    goalReminder: true,
    newTransaction: true,
    reportFrequency: "weekly",
    anomalyAlert: true,
    quietStart: "07:00",
    quietEnd: "21:30",
  },
  security: {
    biometricEnabled: false,
    pinLockApp: false,
    dataAnalyticsAccess: true,
    personalizationAccess: true,
  },
  ai: {
    style: "friendly",
    proactivity: "proactive",
    proactiveCategory: "Ăn uống",
    proactiveThresholdPct: 80,
    analysisFrequency: "weekly",
    priorityGoal: "save",
    allowTransactions: true,
    allowBudget: true,
    allowGoals: true,
    requireActionConfirm: true,
  },
  budget: {
    monthlyDefault: 4_000_000,
    alertThresholds: [80, 100],
    autoSetupNextMonth: true,
    rolloverUnused: false,
    priorityCategories: ["Ăn uống", "Nhà ở", "Học tập"],
  },
  display: {
    hideBalanceByDefault: false,
    hideAmountInNotifications: false,
    primaryBalanceView: "available",
    dashboardWidgets: {
      totalAssets: true,
      dailySpend: true,
      summaryCards: true,
      upcomingBills: true,
      recentTransactions: true,
    },
  },
};

const STORAGE_PREFIX = "alune.settings.";
const ACTIVE_DISPLAY_KEY = "alune.settings.active_display";
export const SETTINGS_EVENT = "alune-settings-changed";
export const APP_LOCK_EVENT = "alune-app-lock";

export interface ActiveDisplayPrefs {
  currency: AppCurrency;
  dateFormat: DateFormatOption;
  language: AppLanguage;
  theme: AppTheme;
}

function writeActiveDisplay(settings: AppSettings): void {
  if (typeof window === "undefined") return;
  try {
    const payload: ActiveDisplayPrefs = {
      currency: settings.general.currency,
      dateFormat: settings.general.dateFormat,
      language: settings.general.language,
      theme: settings.general.theme,
    };
    window.localStorage.setItem(ACTIVE_DISPLAY_KEY, JSON.stringify(payload));
  } catch {
    // Ignore
  }
}

export function getActiveDisplayPrefs(): ActiveDisplayPrefs {
  if (typeof window === "undefined") {
    return {
      currency: DEFAULT_APP_SETTINGS.general.currency,
      dateFormat: DEFAULT_APP_SETTINGS.general.dateFormat,
      language: DEFAULT_APP_SETTINGS.general.language,
      theme: DEFAULT_APP_SETTINGS.general.theme,
    };
  }
  try {
    const raw = window.localStorage.getItem(ACTIVE_DISPLAY_KEY);
    if (!raw) {
      return {
        currency: DEFAULT_APP_SETTINGS.general.currency,
        dateFormat: DEFAULT_APP_SETTINGS.general.dateFormat,
        language: DEFAULT_APP_SETTINGS.general.language,
        theme: DEFAULT_APP_SETTINGS.general.theme,
      };
    }
    const parsed = JSON.parse(raw) as Partial<ActiveDisplayPrefs>;
    return {
      currency: parsed.currency ?? DEFAULT_APP_SETTINGS.general.currency,
      dateFormat: parsed.dateFormat ?? DEFAULT_APP_SETTINGS.general.dateFormat,
      language: parsed.language ?? DEFAULT_APP_SETTINGS.general.language,
      theme: parsed.theme ?? DEFAULT_APP_SETTINGS.general.theme,
    };
  } catch {
    return {
      currency: DEFAULT_APP_SETTINGS.general.currency,
      dateFormat: DEFAULT_APP_SETTINGS.general.dateFormat,
      language: DEFAULT_APP_SETTINGS.general.language,
      theme: DEFAULT_APP_SETTINGS.general.theme,
    };
  }
}

export function applyThemeAndLang(settings: AppSettings): void {
  if (typeof document === "undefined" || typeof window === "undefined") return;
  document.documentElement.lang = settings.general.language;
  const prefersDark =
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-color-scheme: dark)").matches;
  const isDark =
    settings.general.theme === "dark" ||
    (settings.general.theme === "system" && prefersDark);
  document.documentElement.classList.toggle("dark", isDark);
}

export function triggerAppLock(): void {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new Event(APP_LOCK_EVENT));
}

export function loadAppSettings(userId: string): AppSettings {
  if (typeof window === "undefined") return DEFAULT_APP_SETTINGS;
  try {
    const raw = window.localStorage.getItem(`${STORAGE_PREFIX}${userId}`);
    if (!raw) return DEFAULT_APP_SETTINGS;
    const parsed = JSON.parse(raw) as Partial<AppSettings>;
    return {
      general: { ...DEFAULT_APP_SETTINGS.general, ...(parsed.general ?? {}) },
      notifications: {
        ...DEFAULT_APP_SETTINGS.notifications,
        ...(parsed.notifications ?? {}),
      },
      security: { ...DEFAULT_APP_SETTINGS.security, ...(parsed.security ?? {}) },
      ai: { ...DEFAULT_APP_SETTINGS.ai, ...(parsed.ai ?? {}) },
      budget: {
        ...DEFAULT_APP_SETTINGS.budget,
        ...(parsed.budget ?? {}),
        alertThresholds: Array.isArray(parsed.budget?.alertThresholds)
          ? parsed.budget.alertThresholds
          : DEFAULT_APP_SETTINGS.budget.alertThresholds,
        priorityCategories: Array.isArray(parsed.budget?.priorityCategories)
          ? parsed.budget.priorityCategories
          : DEFAULT_APP_SETTINGS.budget.priorityCategories,
      },
      display: {
        ...DEFAULT_APP_SETTINGS.display,
        ...(parsed.display ?? {}),
        dashboardWidgets: {
          ...DEFAULT_APP_SETTINGS.display.dashboardWidgets,
          ...(parsed.display?.dashboardWidgets ?? {}),
        },
      },
    };
  } catch {
    return DEFAULT_APP_SETTINGS;
  }
}

export function saveAppSettings(userId: string, next: AppSettings): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(`${STORAGE_PREFIX}${userId}`, JSON.stringify(next));
    writeActiveDisplay(next);
    applyThemeAndLang(next);
    window.dispatchEvent(new Event(SETTINGS_EVENT));
  } catch {
    // Ignore storage quota errors
  }
}

export function resetAppSettings(userId: string): AppSettings {
  if (typeof window !== "undefined") {
    try {
      window.localStorage.removeItem(`${STORAGE_PREFIX}${userId}`);
      writeActiveDisplay(DEFAULT_APP_SETTINGS);
      applyThemeAndLang(DEFAULT_APP_SETTINGS);
      window.dispatchEvent(new Event(SETTINGS_EVENT));
    } catch {
      // Ignore
    }
  }
  return DEFAULT_APP_SETTINGS;
}
