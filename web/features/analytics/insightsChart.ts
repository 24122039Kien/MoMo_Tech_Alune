/**
 * Pure functions building coordinates for the cumulative spending chart + 7/10 forecast band from GET /api/insights (W2).
 * Tested in web/tests/insightsChart.test.ts with sample fixtures web/tests/fixtures/insights_*.json.
 */

import type {
  InsightsCategorySpend,
  InsightsDailyPoint,
  InsightsForecast,
} from "@/lib/api";
import { formatVND } from "@/lib/format";
import { t } from "@/lib/i18n";

export interface ChartGeometry {
  width: number;
  height: number;
  padL: number;
  padR: number;
  padT: number;
  padB: number;
  maxY: number;
  actualPath: string;
  usualPath: string;
  forecastMidPath: string;
  forecastBandPath: string;
  lastActualPoint: { x: number; y: number; day: number; value: number } | null;
  yTicks: { y: number; label: string }[];
  xTicks: { x: number; label: string }[];
  hasForecastBand: boolean;
}

export function shortVndTick(v: number): string {
  if (v <= 0) return "0";
  if (v >= 1_000_000) return `${parseFloat((v / 1_000_000).toFixed(1))}tr`;
  if (v >= 1_000) return `${Math.round(v / 1_000)}k`;
  return String(Math.round(v));
}

export function buildCumulativeChartGeometry(
  daily: InsightsDailyPoint[],
  width = 360,
  height = 210,
): ChartGeometry {
  const padL = 44;
  const padR = 16;
  const padT = 18;
  const padB = 28;
  const innerW = width - padL - padR;
  const innerH = height - padT - padB;

  let maxRaw = 100_000;
  for (const pt of daily) {
    if (pt.actual != null && pt.actual > maxRaw) maxRaw = pt.actual;
    if (pt.usual != null && pt.usual > maxRaw) maxRaw = pt.usual;
    if (pt.band) {
      if (pt.band.high > maxRaw) maxRaw = pt.band.high;
      if (pt.band.mid > maxRaw) maxRaw = pt.band.mid;
    }
  }
  // Round up slightly so the highest line does not touch the top edge
  const maxY = Math.ceil((maxRaw * 1.08) / 100_000) * 100_000;

  const totalDays = Math.max(daily.length, 1);
  const xForIndex = (i: number) =>
    padL + (totalDays === 1 ? innerW / 2 : (i / (totalDays - 1)) * innerW);
  const yForValue = (v: number) => padT + innerH - (Math.max(0, v) / maxY) * innerH;

  const actualCoords: { x: number; y: number; day: number; value: number }[] = [];
  const usualCoords: { x: number; y: number }[] = [];
  const bandCoords: { x: number; yLow: number; yMid: number; yHigh: number }[] = [];

  daily.forEach((pt, i) => {
    const x = xForIndex(i);
    if (pt.actual != null) {
      actualCoords.push({ x, y: yForValue(pt.actual), day: pt.day, value: pt.actual });
    }
    if (pt.usual != null) {
      usualCoords.push({ x, y: yForValue(pt.usual) });
    }
    if (pt.actual == null && pt.band) {
      bandCoords.push({
        x,
        yLow: yForValue(pt.band.low),
        yMid: yForValue(pt.band.mid),
        yHigh: yForValue(pt.band.high),
      });
    }
  });

  const toLine = (pts: { x: number; y: number }[]) =>
    pts.map((p, idx) => `${idx === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(" ");

  const lastActualPoint = actualCoords.length > 0 ? actualCoords[actualCoords.length - 1] : null;

  // Connect the last actual point to the forecast line to avoid a visual gap
  const midPoints =
    bandCoords.length > 0
      ? [
          ...(lastActualPoint ? [{ x: lastActualPoint.x, y: lastActualPoint.y }] : []),
          ...bandCoords.map((b) => ({ x: b.x, y: b.yMid })),
        ]
      : [];

  let forecastBandPath = "";
  if (bandCoords.length > 0) {
    const upper = [
      ...(lastActualPoint ? [{ x: lastActualPoint.x, y: lastActualPoint.y }] : []),
      ...bandCoords.map((b) => ({ x: b.x, y: b.yHigh })),
    ];
    const lower = [
      ...bandCoords.map((b) => ({ x: b.x, y: b.yLow })).reverse(),
      ...(lastActualPoint ? [{ x: lastActualPoint.x, y: lastActualPoint.y }] : []),
    ];
    forecastBandPath =
      upper.map((p, i) => `${i === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(" ") +
      " " +
      lower.map((p) => `L ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(" ") +
      " Z";
  }

  const yTicks = [0, 0.5, 1].map((r) => ({
    y: padT + innerH - r * innerH,
    label: shortVndTick(Math.round(maxY * r)),
  }));

  const tickIndices =
    daily.length <= 6
      ? daily.map((_, i) => i)
      : [0, Math.floor((daily.length - 1) * 0.33), Math.floor((daily.length - 1) * 0.66), daily.length - 1];
  const xTicks = Array.from(new Set(tickIndices)).map((i) => ({
    x: xForIndex(i),
    label: `N${daily[i].day}`,
  }));

  return {
    width,
    height,
    padL,
    padR,
    padT,
    padB,
    maxY,
    actualPath: toLine(actualCoords),
    usualPath: toLine(usualCoords),
    forecastMidPath: toLine(midPoints),
    forecastBandPath,
    lastActualPoint,
    yTicks,
    xTicks,
    hasForecastBand: bandCoords.length > 0,
  };
}

/**
 * Student-friendly forecast range description: "7 in 10 chance it lands between X and Y".
 */
export function formatForecastBandText(forecast: InsightsForecast): string {
  const band = forecast.end_of_month;
  if (!band) {
    return t("Chưa đủ lịch sử để dự báo khoảng cuối tháng.", "Not enough history for a month-end range yet.");
  }
  if (band.low === band.high) {
    return t(
      `Tổng chi tháng ${forecast.month}: ${formatVND(band.mid)}.`,
      `Total spending for ${forecast.month}: ${formatVND(band.mid)}.`,
    );
  }
  return t(
    `7 trên 10 khả năng cuối tháng nằm giữa ${formatVND(band.low)} và ${formatVND(band.high)} (mức giữa ~${formatVND(band.mid)}).`,
    `7 in 10 chance month-end total lands between ${formatVND(band.low)} and ${formatVND(band.high)} (midpoint ~${formatVND(band.mid)}).`,
  );
}

/**
 * Compare current spending in a category against its usual level at the same point in the month.
 */
export function categoryDeltaLabel(cat: InsightsCategorySpend): {
  tone: "rose" | "success" | "muted";
  text: string;
} | null {
  if (cat.usual_by_now == null || cat.usual_by_now <= 0) return null;
  const pct = Math.round(((cat.spent - cat.usual_by_now) / cat.usual_by_now) * 100);
  if (Math.abs(pct) < 5) {
    return { tone: "muted", text: t("Gần mức thường lệ", "Near usual") };
  }
  if (pct > 0) {
    return { tone: "rose", text: t(`+${pct}% so với thường lệ`, `+${pct}% vs usual`) };
  }
  return { tone: "success", text: t(`${pct}% so với thường lệ`, `${pct}% vs usual`) };
}
