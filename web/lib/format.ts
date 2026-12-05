import { t } from "@/lib/i18n";
import { getActiveDisplayPrefs, TIMEZONE_OFFSETS } from "@/lib/settings";

/**
 * Demo "today" date; must match backend's DEMO_TODAY (persona history ends on this date).
 * Set at build time via NEXT_PUBLIC_DEMO_TODAY (web/.env.example); on app load, web compares
 * against /api/health and logs a console warning if mismatched (lib/api.ts checkDemoToday).
 */
export const SIM_TODAY = process.env.NEXT_PUBLIC_DEMO_TODAY || "2026-11-30";

const numberFormat = new Intl.NumberFormat("vi-VN");
const usdFormat = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 2,
});
const eurFormat = new Intl.NumberFormat("de-DE", {
  style: "currency",
  currency: "EUR",
  maximumFractionDigits: 2,
});

const USD_RATE = 25_400;
const EUR_RATE = 27_500;

/** 2350000 -> "2.350.000" */
export function formatNumber(amount: number): string {
  return numberFormat.format(Math.abs(amount));
}

/** 1800000 -> "1.800.000đ" (auto-converts if user selects USD/EUR in General Settings). */
export function formatVND(amount: number): string {
  const { currency } = getActiveDisplayPrefs();
  const abs = Math.abs(amount);
  if (currency === "USD") {
    return usdFormat.format(abs / USD_RATE);
  }
  if (currency === "EUR") {
    return eurFormat.format(abs / EUR_RATE);
  }
  return `${formatNumber(abs)}đ`;
}

/** -45000 -> "−45.000đ", 850000 -> "+850.000đ" */
export function formatSignedVND(amount: number): string {
  const sign = amount < 0 ? "−" : amount > 0 ? "+" : "";
  return `${sign}${formatVND(amount)}`;
}

/** Number of days from `fromIso` to `toIso` (date part YYYY-MM-DD only). */
export function dayDiff(fromIso: string, toIso: string): number {
  const from = Date.parse(`${fromIso.slice(0, 10)}T00:00:00Z`);
  const to = Date.parse(`${toIso.slice(0, 10)}T00:00:00Z`);
  return Math.round((to - from) / 86_400_000);
}

/** "2026-11-29T09:00:00+07:00" -> "29/11" */
export function formatDayMonth(iso: string): string {
  const [, month, day] = iso.slice(0, 10).split("-");
  return `${day}/${month}`;
}

/** Format time as HH:mm in the timezone selected by the user in General Settings. */
export function formatTimeInTimezone(iso: string): string {
  try {
    const ms = Date.parse(iso);
    if (!Number.isFinite(ms)) return "";
    const { timezone } = getActiveDisplayPrefs();
    const offsetHours = TIMEZONE_OFFSETS[timezone] ?? 7;
    const shifted = new Date(ms + offsetHours * 3_600_000);
    return `${String(shifted.getUTCHours()).padStart(2, "0")}:${String(shifted.getUTCMinutes()).padStart(2, "0")} (${timezone})`;
  } catch {
    return "";
  }
}

/** "Today", "Yesterday", or formatted date relative to SIM_TODAY. */
export function dayLabel(iso: string): string {
  const diff = dayDiff(iso, SIM_TODAY);
  if (diff === 0) return t("Hôm nay", "Today");
  if (diff === 1) return t("Hôm qua", "Yesterday");
  return formatDayMonth(iso);
}