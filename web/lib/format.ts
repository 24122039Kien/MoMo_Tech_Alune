import { getActiveDisplayPrefs } from "@/lib/settings";

/** "Hôm nay giả lập" của dữ liệu demo (xem implementation_plan 3.1). */
export const SIM_TODAY = "2026-11-30";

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

/** 1800000 -> "1.800.000đ" (tự quy đổi nếu người dùng chọn USD/EUR trong Cài đặt chung). */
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

/** Số ngày từ `fromIso` đến `toIso` (chỉ tính phần ngày YYYY-MM-DD). */
export function dayDiff(fromIso: string, toIso: string): number {
  const from = Date.parse(`${fromIso.slice(0, 10)}T00:00:00Z`);
  const to = Date.parse(`${toIso.slice(0, 10)}T00:00:00Z`);
  return Math.round((to - from) / 86_400_000);
}

/** "2026-11-29T09:00:00+07:00" -> định dạng theo Cài đặt chung (DD/MM, MM/DD, hoặc YYYY-MM-DD). */
export function formatDayMonth(iso: string): string {
  const [year, month, day] = iso.slice(0, 10).split("-");
  const { dateFormat } = getActiveDisplayPrefs();
  if (dateFormat === "MM/DD/YYYY") return `${month}/${day}`;
  if (dateFormat === "YYYY-MM-DD") return `${year}-${month}-${day}`;
  return `${day}/${month}`;
}

/** "Hôm nay", "Hôm qua", hoặc ngày theo định dạng đã chọn so với SIM_TODAY. */
export function dayLabel(iso: string): string {
  const diff = dayDiff(iso, SIM_TODAY);
  const { language } = getActiveDisplayPrefs();
  if (diff === 0) return language === "en" ? "Today" : "Hôm nay";
  if (diff === 1) return language === "en" ? "Yesterday" : "Hôm qua";
  return formatDayMonth(iso);
}