/** "Hôm nay giả lập" của dữ liệu demo (xem implementation_plan 3.1). */
export const SIM_TODAY = "2026-11-30";

const numberFormat = new Intl.NumberFormat("vi-VN");

/** 2350000 -> "2.350.000" */
export function formatNumber(amount: number): string {
  return numberFormat.format(Math.abs(amount));
}

/** 1800000 -> "1.800.000đ" (luôn bỏ dấu âm, dùng formatSignedVND nếu cần dấu). */
export function formatVND(amount: number): string {
  return `${formatNumber(amount)}đ`;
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

/** "2026-11-29T09:00:00+07:00" -> "29/11" */
export function formatDayMonth(iso: string): string {
  const [, month, day] = iso.slice(0, 10).split("-");
  return `${day}/${month}`;
}

/** "Hôm nay", "Hôm qua", hoặc "dd/mm" so với SIM_TODAY. */
export function dayLabel(iso: string): string {
  const diff = dayDiff(iso, SIM_TODAY);
  if (diff === 0) return "Hôm nay";
  if (diff === 1) return "Hôm qua";
  return formatDayMonth(iso);
}