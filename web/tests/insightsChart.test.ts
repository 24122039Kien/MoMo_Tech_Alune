import { describe, expect, it } from "vitest";

import {
  buildCumulativeChartGeometry,
  categoryDeltaLabel,
  formatForecastBandText,
} from "@/features/analytics/insightsChart";
import type { InsightsResponse } from "@/lib/api";
import anFixture from "./fixtures/insights_p_an_1130.json";
import binhFixture from "./fixtures/insights_p_binh_1112.json";

const anData = anFixture as unknown as InsightsResponse;
const binhData = binhFixture as unknown as InsightsResponse;

describe("insightsChart (W2)", () => {
  it("dựng đủ đường thực tế, thường lệ và dải dự báo 7/10 cho dữ liệu giữa tháng (Bình 12/11)", () => {
    const geo = buildCumulativeChartGeometry(binhData.daily);
    expect(geo.hasForecastBand).toBe(true);
    expect(geo.actualPath).toMatch(/^M /);
    expect(geo.usualPath).toMatch(/^M /);
    expect(geo.forecastMidPath).toMatch(/^M /);
    expect(geo.forecastBandPath).toMatch(/^M .* Z$/);
    expect(geo.lastActualPoint?.day).toBe(12);
  });

  it("hiển thị câu giải thích khoảng '7 trên 10 khả năng' khi cuối tháng còn khoảng dự báo", () => {
    const text = formatForecastBandText(binhData.forecast);
    expect(text).toContain("7 trên 10 khả năng");
  });

  it("xử lý sạch dữ liệu cuối tháng đã hết ngày (An 30/11) không còn dải dự báo", () => {
    const geo = buildCumulativeChartGeometry(anData.daily);
    expect(geo.hasForecastBand).toBe(false);
    expect(geo.forecastBandPath).toBe("");
    expect(geo.lastActualPoint?.day).toBe(30);
    expect(formatForecastBandText(anData.forecast)).toContain("2026-11");
  });

  it("tính đúng chênh lệch phần trăm danh mục so với mức thường lệ", () => {
    const food = anData.by_category[0]; // 1,893,000 vs 1,777,500 (+6%)
    const delta = categoryDeltaLabel(food);
    expect(delta?.tone).toBe("rose");
    expect(delta?.text).toContain("+6%");
  });
});
