"use client";

import Link from "next/link";

import { formatVND } from "@/lib/format";
import { t } from "@/lib/i18n";
import { serverText } from "@/lib/serverText";

export interface SpendingSlice {
  key: string;
  label: string;
  amount: number;
  pct: number;
  sublabel?: string;
  sublabelTone?: "rose" | "success" | "muted";
}

const SLICE_COLORS = [
  "#E58BAF", // coral pink (spending)
  "#A99BEF", // lavender (savings)
  "#65B995", // mint green (income)
  "#E6BD70", // soft yellow (warning)
  "#8172D5", // primary purple
  "#C5B8FF", // moon glow
  "#DF8FB7", // dusty pink
  "#929BB8", // muted slate
];

function shortTotal(v: number): string {
  if (v >= 1_000_000) return `${parseFloat((v / 1_000_000).toFixed(1))}tr`;
  if (v >= 1_000) return `${Math.round(v / 1_000)}k`;
  return String(Math.round(v));
}

export function SpendingStructureChart({
  title,
  subtitle,
  slices,
  actionHref,
  actionLabel,
}: {
  title?: string;
  subtitle?: string;
  slices: SpendingSlice[];
  actionHref?: string;
  actionLabel?: string;
}) {
  const total = slices.reduce((sum, s) => sum + Math.max(0, s.amount), 0);
  if (slices.length === 0 || total <= 0) {
    return null;
  }

  // Group smaller categories into "Other" when there are more than 6 slices to keep the donut chart clean
  const displaySlices: SpendingSlice[] =
    slices.length <= 6
      ? slices
      : [
          ...slices.slice(0, 5),
          {
            key: "__other__",
            label: t("Khác", "Other"),
            amount: slices.slice(5).reduce((s, x) => s + x.amount, 0),
            pct: Math.max(
              1,
              100 - slices.slice(0, 5).reduce((s, x) => s + x.pct, 0),
            ),
          },
        ];

  const size = 148;
  const strokeWidth = 22;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;

  const segments = displaySlices.reduce<
    Array<{ slice: SpendingSlice; color: string; dash: number; offset: number }>
  >((acc, slice, idx) => {
    const prevSum = acc.reduce((s, item) => s + item.dash, 0);
    const ratio = slice.amount / total;
    const dash = Math.max(ratio * circumference, 2);
    acc.push({
      slice,
      color: SLICE_COLORS[idx % SLICE_COLORS.length],
      dash,
      offset: prevSum,
    });
    return acc;
  }, []);

  return (
    <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
      <div className="mb-3 flex items-start justify-between gap-2">
        <div>
          <h2 className="text-[14px] font-bold text-ink">
            {title ?? t("Biểu đồ cơ cấu chi tiêu", "Spending structure")}
          </h2>
          {subtitle ? (
            <p className="mt-0.5 text-[11px] text-muted">{subtitle}</p>
          ) : null}
        </div>
        {actionHref && actionLabel ? (
          <Link
            href={actionHref}
            className="shrink-0 text-[12px] font-semibold text-rose-deep"
          >
            {actionLabel}
          </Link>
        ) : null}
      </div>

      <div className="flex flex-col items-center gap-5 sm:flex-row sm:items-center sm:justify-between">
        {/* Donut SVG */}
        <div className="relative h-[144px] w-[144px] shrink-0">
          <svg
            viewBox={`0 0 ${size} ${size}`}
            className="h-full w-full -rotate-90"
            role="img"
            aria-label={title ?? t("Biểu đồ cơ cấu chi tiêu", "Spending structure chart")}
          >
            <circle
              cx={size / 2}
              cy={size / 2}
              r={radius}
              fill="none"
              stroke="var(--color-blush-100)"
              strokeWidth={strokeWidth}
            />
            {segments.map((seg) => (
              <circle
                key={seg.slice.key}
                cx={size / 2}
                cy={size / 2}
                r={radius}
                fill="none"
                stroke={seg.color}
                strokeWidth={strokeWidth}
                strokeDasharray={`${Math.max(seg.dash - 1.5, 1)} ${circumference}`}
                strokeDashoffset={-seg.offset}
              />
            ))}
          </svg>
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
            <span className="text-[10px] font-medium text-muted">
              {t("Tổng chi", "Total")}
            </span>
            <span className="font-display text-[17px] font-bold text-ink tabular-nums">
              {shortTotal(total)}
            </span>
          </div>
        </div>

        {/* Category legend */}
        <ul className="flex w-full min-w-0 flex-1 flex-col gap-2 text-[12px]">
          {segments.map(({ slice, color }) => (
            <li
              key={slice.key}
              className="flex items-center justify-between gap-3 rounded-[10px] bg-canvas/70 px-2.5 py-1.5"
            >
              <div className="flex min-w-0 items-center gap-2">
                <span
                  aria-hidden
                  className="h-2.5 w-2.5 shrink-0 rounded-full"
                  style={{ backgroundColor: color }}
                />
                <div className="min-w-0">
                  <p className="truncate font-medium text-ink">
                    {serverText(slice.label)}
                  </p>
                  {slice.sublabel ? (
                    <p
                      className={`truncate text-[10.5px] font-medium ${
                        slice.sublabelTone === "rose"
                          ? "text-danger"
                          : slice.sublabelTone === "success"
                            ? "text-success"
                            : "text-muted"
                      }`}
                    >
                      {slice.sublabel}
                    </p>
                  ) : null}
                </div>
              </div>
              <div className="shrink-0 text-right tabular-nums">
                <span className="font-semibold text-ink">{formatVND(slice.amount)}</span>
                <span className="ml-1.5 text-[11px] font-medium text-muted">
                  {slice.pct}%
                </span>
              </div>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
