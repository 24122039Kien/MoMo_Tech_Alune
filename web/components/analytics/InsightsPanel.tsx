"use client";

import { useMemo } from "react";

import { Badge } from "@/components/ui";
import {
  buildCumulativeChartGeometry,
  categoryDeltaLabel,
  formatForecastBandText,
} from "@/features/analytics/insightsChart";
import type { InsightsResponse } from "@/lib/api";
import { dayLabel, formatVND } from "@/lib/format";
import { t } from "@/lib/i18n";
import { serverText } from "@/lib/serverText";

export function InsightsPanel({ data }: { data: InsightsResponse }) {
  const geo = useMemo(() => buildCumulativeChartGeometry(data.daily), [data.daily]);
  const { forecast, by_category, anomalies, advice_vi } = data;
  const band = forecast.end_of_month;
  const overUsual =
    band != null && forecast.usual_month != null && band.mid > forecast.usual_month * 1.05;

  return (
    <div className="flex flex-col gap-4">
      {/* 1. Đường chi lũy kế so với dự báo cuối tháng (dải 7/10) */}
      <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
        <div className="flex items-start justify-between gap-2">
          <div>
            <h2 className="text-[14px] font-bold text-ink">
              {t("Chi lũy kế & Dự báo cuối tháng", "Cumulative spending & Month-end forecast")}
            </h2>
            <p className="mt-0.5 text-[11px] text-muted">
              {t(
                `Ngày ${forecast.days_passed}/${forecast.days_in_month} · Tháng ${forecast.month}`,
                `Day ${forecast.days_passed}/${forecast.days_in_month} · ${forecast.month}`,
              )}
            </p>
          </div>
          <Badge tone={overUsual ? "warning" : "success"}>
            {overUsual
              ? t("Cao hơn thường lệ", "Above usual")
              : t("Trong nhịp bình thường", "On usual pace")}
          </Badge>
        </div>

        <div className="mt-2.5 grid grid-cols-2 gap-2.5 rounded-[14px] bg-canvas p-3 text-[12px]">
          <div>
            <p className="text-muted">{t("Đã chi tới hôm nay", "Spent so far")}</p>
            <p className="mt-0.5 text-[15px] font-bold text-ink tabular-nums">
              {formatVND(forecast.spent_so_far)}
            </p>
          </div>
          <div>
            <p className="text-muted">{t("Dự kiến cuối tháng", "Month-end midpoint")}</p>
            <p className="mt-0.5 text-[15px] font-bold text-rose-deep tabular-nums">
              {band ? formatVND(band.mid) : "—"}
            </p>
          </div>
        </div>

        <p className="mt-2 text-[12px] font-medium leading-relaxed text-ink">
          {formatForecastBandText(forecast)}
        </p>

        {/* Biểu đồ SVG: đường thực tế (đậm), đường thường lệ (nét đứt), dải dự báo 7/10 */}
        {data.daily.length > 0 ? (
          <div className="mt-3">
            <svg
              viewBox={`0 0 ${geo.width} ${geo.height}`}
              className="h-auto w-full overflow-visible"
              role="img"
              aria-label={t(
                "Biểu đồ đường chi tiêu lũy kế so với dự báo cuối tháng",
                "Cumulative spending vs month-end forecast chart",
              )}
            >
              {geo.yTicks.map((tick, i) => (
                <g key={i}>
                  <line
                    x1={geo.padL}
                    y1={tick.y}
                    x2={geo.width - geo.padR}
                    y2={tick.y}
                    stroke="#f0d9e1"
                    strokeDasharray="3 3"
                    strokeWidth="1"
                  />
                  <text
                    x={geo.padL - 6}
                    y={tick.y + 3.5}
                    textAnchor="end"
                    fontSize="10"
                    fill="#8a6d79"
                  >
                    {tick.label}
                  </text>
                </g>
              ))}

              {/* Dải 7/10 khả năng */}
              {geo.forecastBandPath ? (
                <path d={geo.forecastBandPath} fill="#c93b6b" fillOpacity="0.16" />
              ) : null}

              {/* Đường mức thường lệ */}
              {geo.usualPath ? (
                <path
                  d={geo.usualPath}
                  fill="none"
                  stroke="#9c8791"
                  strokeWidth="1.6"
                  strokeDasharray="4 4"
                />
              ) : null}

              {/* Đường dự báo mức giữa */}
              {geo.forecastMidPath ? (
                <path
                  d={geo.forecastMidPath}
                  fill="none"
                  stroke="#c93b6b"
                  strokeWidth="2"
                  strokeDasharray="2 4"
                />
              ) : null}

              {/* Đường chi thực tế lũy kế */}
              {geo.actualPath ? (
                <path
                  d={geo.actualPath}
                  fill="none"
                  stroke="#c93b6b"
                  strokeWidth="2.6"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              ) : null}

              {geo.lastActualPoint ? (
                <circle
                  cx={geo.lastActualPoint.x}
                  cy={geo.lastActualPoint.y}
                  r="4"
                  fill="#ffffff"
                  stroke="#c93b6b"
                  strokeWidth="2.2"
                />
              ) : null}

              {geo.xTicks.map((tick, i) => (
                <text
                  key={i}
                  x={tick.x}
                  y={geo.height - 6}
                  textAnchor="middle"
                  fontSize="10"
                  fill="#8a6d79"
                >
                  {tick.label}
                </text>
              ))}
            </svg>

            {/* Chú thích màu đường */}
            <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-[10.5px] text-muted">
              <span className="inline-flex items-center gap-1.5">
                <span className="inline-block h-0.5 w-4 rounded bg-rose" />
                {t("Thực tế tháng này", "Actual this month")}
              </span>
              {geo.hasForecastBand ? (
                <span className="inline-flex items-center gap-1.5">
                  <span className="inline-block h-2.5 w-4 rounded-sm bg-rose/25" />
                  {t("Khoảng dự báo (7/10)", "Forecast band (7/10)")}
                </span>
              ) : null}
              <span className="inline-flex items-center gap-1.5">
                <span className="inline-block h-0.5 w-4 border-t-2 border-dashed border-[#9c8791]" />
                {t("Nhịp thường lệ", "Usual pace")}
              </span>
            </div>
          </div>
        ) : null}

        <p className="mt-2.5 text-[12px] leading-relaxed text-body">
          {serverText(forecast.explain_vi)}
        </p>

        {advice_vi.length > 0 ? (
          <ul className="mt-2 flex flex-col gap-1.5">
            {advice_vi.map((tip, i) => (
              <li
                key={i}
                className="rounded-[12px] bg-blush-50/80 px-3 py-2 text-[11.5px] leading-relaxed text-ink"
              >
                💡 {serverText(tip)}
              </li>
            ))}
          </ul>
        ) : null}

        {forecast.method_vi ? (
          <details className="mt-2.5">
            <summary className="cursor-pointer select-none text-[11px] font-semibold text-rose-deep">
              {t("Cách Alune tính khoảng dự báo", "How Alune computes the forecast range")}
            </summary>
            <p className="mt-1.5 rounded-[10px] bg-canvas p-2.5 text-[11px] leading-relaxed text-muted">
              {serverText(forecast.method_vi)}
            </p>
          </details>
        ) : null}
      </section>

      {/* 2. Chi theo danh mục tháng này (so với thường lệ) */}
      {by_category.length > 0 ? (
        <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
          <h2 className="mb-3 text-[14px] font-bold text-ink">
            {t("Chi theo danh mục tháng này", "This month by category")}
          </h2>
          <div className="flex flex-col gap-2.5">
            {by_category.map((cat) => {
              const pct = Math.round(cat.share * 100);
              const delta = categoryDeltaLabel(cat);
              return (
                <div key={cat.category} className="text-[12px]">
                  <div className="mb-1 flex items-center justify-between gap-2">
                    <span className="font-medium text-ink">
                      {serverText(cat.label_vi)}
                      {delta ? (
                        <span
                          className={`ml-1.5 text-[10.5px] font-semibold ${
                            delta.tone === "rose"
                              ? "text-danger"
                              : delta.tone === "success"
                                ? "text-success"
                                : "text-muted"
                          }`}
                        >
                          ({delta.text})
                        </span>
                      ) : null}
                    </span>
                    <span className="font-semibold text-ink tabular-nums">
                      {formatVND(cat.spent)} ({pct}%)
                    </span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-blush-100">
                    <div
                      className="h-full rounded-full bg-rose"
                      style={{ width: `${Math.max(pct, 4)}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      ) : null}

      {/* 3. Khoản chi bất thường (từ backend Insights) */}
      <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="text-[14px] font-bold text-ink">
            {t("Khoản chi bất thường", "Unusual spending")}
          </h2>
          <Badge tone={anomalies.length > 0 ? "warning" : "success"}>
            {anomalies.length > 0
              ? t(`${anomalies.length} điểm lưu ý`, `${anomalies.length} flagged`)
              : t("Ổn định", "Stable")}
          </Badge>
        </div>
        {anomalies.length === 0 ? (
          <p className="text-[12px] text-muted">
            {t(
              "Chưa phát hiện khoản chi hay danh mục nào tăng đột biến so với thói quen của bạn.",
              "No unusual expenses or category spikes compared to your habits.",
            )}
          </p>
        ) : (
          <ul className="flex flex-col gap-2">
            {anomalies.map((item) => (
              <li
                key={item.anomaly_id}
                className="rounded-[12px] border border-warning/30 bg-warning-soft/50 p-3 text-[12px]"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-ink">
                    {serverText(item.label_vi)}
                  </span>
                  <span className="font-bold text-danger tabular-nums">
                    {formatVND(item.amount)}
                  </span>
                </div>
                <p className="mt-1 text-[11.5px] leading-relaxed text-body">
                  {serverText(item.explain_vi)}
                </p>
                <p className="mt-1 text-[10.5px] font-semibold text-warning">
                  {t("Gấp", "")} {item.ratio.toFixed(1)}× {t("mức thường lệ", "usual")} ·{" "}
                  {dayLabel(item.day)}
                </p>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
