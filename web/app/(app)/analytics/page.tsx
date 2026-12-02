"use client";

import Link from "next/link";
import { Suspense, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { InsightsPanel } from "@/components/analytics/InsightsPanel";
import { HomeBackButton } from "@/components/HomeBackButton";
import { Badge, ErrorNote, SkeletonBlock } from "@/components/ui";
import { TransactionRow } from "@/components/wallet/TransactionRow";
import { getInsights } from "@/lib/api";
import { loadTransactions } from "@/lib/data";
import { dayLabel, formatVND } from "@/lib/format";
import { t, useLanguage } from "@/lib/i18n";
import {
  buildMonthComparisons,
  buildPeriodSeries,
  computeCategoryBreakdown,
  computeHealthScore,
  detectAnomalies,
  isExpense,
  isIncome,
  predictMonthEndSpending,
  type Granularity,
  type SeriesPoint,
} from "@/lib/insights";
import { usePersona } from "@/lib/session";
import { useResource } from "@/lib/useResource";

import { serverText } from "@/lib/serverText";
type ChartTab = "expense" | "income";

function shortAmount(v: number): string {
  if (v === 0) return "0";
  if (v >= 1_000_000) return `${parseFloat((v / 1_000_000).toFixed(1))}tr`;
  if (v >= 1_000) return `${Math.round(v / 1_000)}k`;
  return String(v);
}

function LineChart({
  points,
  tab,
  granularity,
}: {
  points: SeriesPoint[];
  tab: ChartTab;
  granularity: Granularity;
}) {
  const values = points.map((p) => (tab === "income" ? p.income : p.expense));
  const maxVal = Math.max(...values, 100_000);
  const strokeColor = tab === "income" ? "#22a65a" : "#c93b6b";
  const fillId = tab === "income" ? "gradIncome" : "gradExpense";

  const width = 360;
  const height = 200;
  const padL = 42;
  const padR = 18;
  const padT = 26;
  const padB = 28;
  const innerW = width - padL - padR;
  const innerH = height - padT - padB;

  const coords = values.map((val, idx) => {
    const x = padL + (idx / Math.max(points.length - 1, 1)) * innerW;
    const y = padT + innerH - (val / maxVal) * innerH;
    return { x, y, val, label: points[idx].label };
  });

  const linePath = coords
    .map((c, i) => `${i === 0 ? "M" : "L"} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`)
    .join(" ");

  const areaPath =
    coords.length > 0
      ? `${linePath} L ${coords[coords.length - 1].x.toFixed(1)} ${(padT + innerH).toFixed(1)} L ${coords[0].x.toFixed(1)} ${(padT + innerH).toFixed(1)} Z`
      : "";

  const yTicks = [0, 0.5, 1].map((ratio) => ({
    y: padT + innerH - ratio * innerH,
    label: shortAmount(Math.round(maxVal * ratio)),
  }));

  return (
    <div className="w-full">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="h-auto w-full overflow-visible"
        role="img"
        aria-label={
          tab === "income"
            ? t("Đồ thị đường thu nhập", "Income line chart")
            : t("Đồ thị đường chi tiêu", "Spending line chart")
        }
      >
        <defs>
          <linearGradient id={fillId} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={strokeColor} stopOpacity="0.28" />
            <stop offset="100%" stopColor={strokeColor} stopOpacity="0.02" />
          </linearGradient>
        </defs>

        {yTicks.map((t, i) => (
          <g key={i}>
            <line
              x1={padL}
              y1={t.y}
              x2={width - padR}
              y2={t.y}
              stroke="#f0d9e1"
              strokeDasharray="3 3"
              strokeWidth="1"
            />
            <text
              x={padL - 6}
              y={t.y + 4}
              textAnchor="end"
              fontSize="10"
              fill="#8a6d79"
            >
              {t.label}
            </text>
          </g>
        ))}

        {areaPath ? <path d={areaPath} fill={`url(#${fillId})`} /> : null}
        {linePath ? (
          <path
            d={linePath}
            fill="none"
            stroke={strokeColor}
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        ) : null}

        {coords.map((c, idx) => {
          const showX =
            granularity !== "day" || idx % 3 === 0 || idx === coords.length - 1;
          return (
            <g key={idx}>
              <circle
                cx={c.x}
                cy={c.y}
                r={c.val > 0 ? 3.8 : 2}
                fill={c.val > 0 ? "#ffffff" : strokeColor}
                stroke={strokeColor}
                strokeWidth="2"
              />
              {c.val > 0 ? (
                <text
                  x={c.x}
                  y={c.y - 8}
                  textAnchor="middle"
                  fontSize="9.5"
                  fontWeight="600"
                  fill={strokeColor}
                  stroke="#ffffff"
                  strokeWidth="3"
                  paintOrder="stroke"
                >
                  {shortAmount(c.val)}
                </text>
              ) : null}
              {showX ? (
                <text
                  x={c.x}
                  y={height - 6}
                  textAnchor="middle"
                  fontSize="10"
                  fill="#8a6d79"
                >
                  {c.label}
                </text>
              ) : null}
            </g>
          );
        })}
      </svg>
    </div>
  );
}

const GRANULARITY_LABEL: Record<Granularity, () => string> = {
  day: () => t("14 ngày gần nhất", "Last 14 days"),
  month: () => t("6 tháng gần nhất", "Last 6 months"),
  year: () => t("3 năm gần nhất", "Last 3 years"),
};

function AnalyticsContent() {
  const en = useLanguage() === "en";
  const session = usePersona();
  const router = useRouter();
  const searchParams = useSearchParams();
  const tabParam = searchParams.get("tab");
  const resolvedTab: ChartTab = tabParam === "income" ? "income" : "expense";

  const [tab, setTab] = useState<ChartTab>(resolvedTab);
  const [showAllTxs, setShowAllTxs] = useState(false);
  const [prevTabParam, setPrevTabParam] = useState(tabParam);
  if (tabParam !== prevTabParam) {
    setPrevTabParam(tabParam);
    setTab(resolvedTab);
  }
  const [granularity, setGranularity] = useState<Granularity>("day");

  useEffect(() => {
    if (session.status === "none") router.replace("/");
  }, [session.status, router]);

  const userId = session.status === "ready" ? session.persona.user_id : null;
  const txs = useResource(userId, loadTransactions);
  const insights = useResource(userId, getInsights);

  const series = useMemo(
    () => (txs.status === "ready" ? buildPeriodSeries(txs.data, granularity) : []),
    [txs, granularity],
  );

  // Lịch sử từ server dài nhiều tháng: tổng, danh mục và bất thường chỉ tính trong
  // đúng khoảng đang chọn trên biểu đồ
  const periodTxs = useMemo(() => {
    if (txs.status !== "ready") return [];
    return txs.data.filter((tx) => series.some((p) => tx.ts.startsWith(p.key)));
  }, [txs, series]);

  const categories = useMemo(() => computeCategoryBreakdown(periodTxs), [periodTxs]);

  const anomalies = useMemo(() => detectAnomalies(periodTxs), [periodTxs]);

  const prediction = useMemo(
    () => (txs.status === "ready" ? predictMonthEndSpending(txs.data) : null),
    [txs],
  );

  const monthCompare = useMemo(
    () => (txs.status === "ready" ? buildMonthComparisons(txs.data) : []),
    [txs],
  );

  const health = useMemo(
    () => (txs.status === "ready" ? computeHealthScore(txs.data) : null),
    [txs],
  );

  const filteredTxs = useMemo(() => {
    return periodTxs.filter((tx) =>
      tab === "income" ? isIncome(tx) : isExpense(tx),
    );
  }, [periodTxs, tab]);

  const total = useMemo(
    () => filteredTxs.reduce((s, tx) => s + Math.abs(tx.amount), 0),
    [filteredTxs],
  );

  const peakPoint = useMemo(() => {
    if (series.length === 0) return null;
    return series.reduce((best, cur) => {
      const bestVal = tab === "income" ? best.income : best.expense;
      const curVal = tab === "income" ? cur.income : cur.expense;
      return curVal > bestVal ? cur : best;
    });
  }, [series, tab]);

  if (session.status !== "ready") {
    return (
      <div className="flex flex-col gap-4 px-5 pt-6" aria-busy="true">
        <SkeletonBlock className="h-12" />
        <SkeletonBlock className="h-56" />
        <SkeletonBlock className="h-32" />
      </div>
    );
  }

  const maxMonthExpense = Math.max(...monthCompare.map((m) => m.expense), 1);

  function handleExportCsv() {
    if (txs.status !== "ready") return;
    const rows: string[][] = [
      [t("Báo cáo tài chính Alune", "Alune financial report"), session.status === "ready" ? session.persona.display_name : ""],
      [t("Tổng thu nhập", "Total income"), String(txs.data.filter(isIncome).reduce((s, t) => s + t.amount, 0))],
      [t("Tổng chi tiêu", "Total spending"), String(txs.data.filter(isExpense).reduce((s, t) => s + Math.abs(t.amount), 0))],
      [],
      [t("Ngày", "Date"), t("Đối tác", "Counterparty"), t("Danh mục", "Category"), t("Số tiền (VND)", "Amount (VND)"), t("Ghi chú", "Note")],
      ...txs.data.map((t) => [
        t.ts.slice(0, 10),
        t.counterparty,
        t.category,
        String(t.amount),
        t.note ?? "",
      ]),
    ];
    const csv =
      "\uFEFF" +
      rows
        .map((r) =>
          r.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(","),
        )
        .join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `alune-bao-cao-${userId ?? "user"}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="print-full-page flex-1 overflow-y-auto bg-canvas px-4 pb-8 pt-6">
      {/* Header */}
      <div className="mb-3 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <HomeBackButton className="no-print" />
          <h1 className="font-display text-[20px] font-bold text-ink">
            {en ? "Analytics & Trends" : "Thống kê & Xu hướng"}
          </h1>
        </div>
        <Link
          href="/plan?tab=optimize"
          className="no-print text-[12px] font-semibold text-rose-deep"
        >
          {en ? "Optimize ›" : "Tối ưu ›"}
        </Link>
      </div>

      {/* Xuất báo cáo tài chính */}
      <div className="no-print mb-3 flex items-center gap-2">
        <button
          type="button"
          onClick={handleExportCsv}
          disabled={txs.status !== "ready"}
          className="flex-1 rounded-full border border-hairline-strong bg-white py-2 text-[12px] font-semibold text-ink disabled:opacity-50"
        >
          📥 {en ? "Export CSV" : "Xuất báo cáo CSV"}
        </button>
        <button
          type="button"
          onClick={() => window.print()}
          className="flex-1 rounded-full border border-hairline-strong bg-white py-2 text-[12px] font-semibold text-rose-deep"
        >
          🖨️ {en ? "Print / Save PDF" : "In / Lưu PDF"}
        </button>
      </div>

      {/* Chi tiêu / Thu nhập tabs */}
      <div className="mb-3 grid grid-cols-2 gap-2 rounded-full border border-hairline bg-white p-1">
        <button
          type="button"
          onClick={() => setTab("expense")}
          className={`rounded-full py-2 text-[13px] font-semibold transition-colors ${
            tab === "expense" ? "bg-rose text-white" : "text-muted hover:text-ink"
          }`}
        >
          {en ? "Expenses" : "Chi tiêu"}
        </button>
        <button
          type="button"
          onClick={() => setTab("income")}
          className={`rounded-full py-2 text-[13px] font-semibold transition-colors ${
            tab === "income"
              ? "bg-[#22a65a] text-white"
              : "text-muted hover:text-ink"
          }`}
        >
          {t("Thu nhập", "Income")}
        </button>
      </div>

      {/* Bộ lọc Ngày / Tháng / Năm */}
      <div className="mb-4 grid grid-cols-3 gap-1.5 rounded-[14px] border border-hairline bg-white p-1">
        {(
          [
            ["day", t("Theo ngày", "By day")],
            ["month", t("Theo tháng", "By month")],
            ["year", t("Theo năm", "By year")],
          ] as const
        ).map(([g, label]) => (
          <button
            key={g}
            type="button"
            onClick={() => setGranularity(g)}
            className={`rounded-[10px] py-1.5 text-[12px] font-semibold transition-colors ${
              granularity === g ? "bg-blush-50 text-rose-deep" : "text-muted"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {txs.status === "loading" ? (
        <SkeletonBlock className="h-64" />
      ) : txs.status === "error" ? (
        <ErrorNote />
      ) : (
        <div className="flex flex-col gap-4">
          {/* 0. Điểm sức khỏe tài chính (0-100) */}
          {health ? (
            <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <p className="text-[12px] text-muted">{t("Điểm sức khỏe tài chính", "Financial health score")}</p>
                  <p className="font-display text-[28px] font-bold leading-tight text-ink">
                    {health.score}
                    <span className="text-[14px] font-normal text-muted">/100</span>
                  </p>
                </div>
                <Badge
                  tone={
                    health.grade === "Rất khỏe"
                      ? "success"
                      : health.grade === "Khá ổn"
                        ? "warning"
                        : "rose"
                  }
                >
                  {serverText(health.grade)}
                </Badge>
              </div>
              <div className="mt-2.5 h-2 w-full overflow-hidden rounded-full bg-blush-100">
                <div
                  className={`h-full rounded-full ${
                    health.score >= 80
                      ? "bg-success"
                      : health.score >= 60
                        ? "bg-warning"
                        : "bg-rose"
                  }`}
                  style={{ width: `${health.score}%` }}
                />
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2 text-[11px]">
                {health.pillars.map((p) => (
                  <div
                    key={p.label}
                    className="flex items-center justify-between rounded-[10px] bg-canvas px-2.5 py-1.5"
                  >
                    <span className="text-muted">{serverText(p.label)}</span>
                    <strong className="text-ink">
                      {p.score}/{p.max}
                    </strong>
                  </div>
                ))}
              </div>
            </section>
          ) : null}

          {/* 1. Line chart */}
          <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
            <div className="mb-2 flex items-baseline justify-between">
              <div>
                <p className="text-[12px] text-muted">
                  {tab === "income"
                    ? t("Tổng thu nhập ghi nhận", "Total income recorded")
                    : t("Tổng chi tiêu ghi nhận", "Total spending recorded")}
                </p>
                <p className="font-display text-[26px] font-bold text-ink">
                  {formatVND(total)}
                </p>
              </div>
              <span className="rounded-full bg-blush-50 px-2.5 py-1 text-[11px] font-medium text-rose-deep">
                {GRANULARITY_LABEL[granularity]()}
              </span>
            </div>

            <LineChart points={series} tab={tab} granularity={granularity} />

            {peakPoint ? (
              <p className="mt-2 border-t border-hairline pt-2.5 text-[12px] text-muted">
                {t("Mốc cao nhất:", "Peak:")}{" "}
                <span className="font-semibold text-ink">{peakPoint.label}</span> (
                {formatVND(
                  tab === "income" ? peakPoint.income : peakPoint.expense,
                )}
                )
              </p>
            ) : null}
          </section>

          {/* 2. Phân tích & Dự báo từ backend (/api/insights): lũy kế vs dự báo 7/10, danh mục, bất thường */}
          {tab === "expense" && insights.status === "ready" ? (
            <InsightsPanel data={insights.data} />
          ) : null}

          {/* Fallback cục bộ khi backend /api/insights chưa tải được hoặc đang xem tab Thu nhập */}
          {!(tab === "expense" && insights.status === "ready") && prediction ? (
            <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-[14px] font-bold text-ink">
                  {t("Dự đoán chi tiêu cuối tháng", "Month-end spending forecast")}
                </h2>
                <Badge tone={prediction.overBudget ? "rose" : "success"}>
                  {prediction.overBudget ? t("Nguy cơ vượt", "May go over") : t("Trong tầm kiểm soát", "Under control")}
                </Badge>
              </div>
              <div className="mt-2.5 grid grid-cols-2 gap-2.5 rounded-[14px] bg-canvas p-3 text-[12px]">
                <div>
                  <p className="text-muted">{t("Tốc độ chi / ngày", "Spending per day")}</p>
                  <p className="mt-0.5 text-[14px] font-bold text-ink">
                    {formatVND(prediction.dailyBurn)}
                  </p>
                </div>
                <div>
                  <p className="text-muted">{t("Dự kiến cuối tháng", "Projected month end")}</p>
                  <p
                    className={`mt-0.5 text-[14px] font-bold ${
                      prediction.overBudget ? "text-danger" : "text-success"
                    }`}
                  >
                    {formatVND(prediction.projectedTotal)}
                  </p>
                </div>
              </div>
              <p className="mt-2 text-[12px] text-muted">
                {prediction.overBudget
                  ? t(
                      `Nếu giữ tốc độ hiện tại, cuối tháng có thể vượt ngân sách khoảng ${formatVND(prediction.diffFromBudget)}.`,
                      `At this pace you may go over budget by about ${formatVND(prediction.diffFromBudget)} by month end.`,
                    )
                  : t(
                      `Ước tính cuối tháng vẫn còn dư khoảng ${formatVND(Math.abs(prediction.diffFromBudget))} so với ngân sách.`,
                      `You should end the month about ${formatVND(Math.abs(prediction.diffFromBudget))} under budget.`,
                    )}
              </p>
            </section>
          ) : null}

          {/* 3. So sánh chi tiêu giữa các tháng */}
          {monthCompare.length > 0 ? (
            <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
              <h2 className="mb-3 text-[14px] font-bold text-ink">
                {t("So sánh chi tiêu giữa các tháng", "Spending by month")}
              </h2>
              <div className="flex flex-col gap-2.5">
                {monthCompare.map((m) => {
                  const pct = Math.round((m.expense / maxMonthExpense) * 100);
                  return (
                    <div key={m.month} className="text-[12px]">
                      <div className="mb-1 flex items-center justify-between">
                        <span className="font-semibold text-ink">
                          {t(`Tháng ${m.label.replace("T", "")}`, m.label)}
                        </span>
                        <span className="tabular-nums text-muted">
                          {t("Chi", "Spent")} <strong className="text-ink">{formatVND(m.expense)}</strong>
                          {m.income > 0 ? ` · ${t("Thu", "Income")} ${shortAmount(m.income)}` : ""}
                        </span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-blush-100">
                        <div
                          className="h-full rounded-full bg-rose"
                          style={{ width: `${Math.max(pct, m.expense > 0 ? 6 : 0)}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>
          ) : null}

          {/* 4. Tỷ trọng chi theo danh mục (chỉ hiện fallback nếu /api/insights chưa có) */}
          {!(tab === "expense" && insights.status === "ready") && categories.length > 0 ? (
            <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
              <h2 className="mb-3 text-[14px] font-bold text-ink">
                {t("Phân tích chi tiêu theo danh mục", "Spending by category")}
              </h2>
              <div className="flex flex-col gap-2.5">
                {categories.map((cat) => (
                  <div key={cat.category} className="text-[12px]">
                    <div className="mb-1 flex items-center justify-between">
                      <span className="font-medium text-ink">
                        {serverText(cat.label)}{" "}
                        <span className="text-muted">({cat.count} {t("lần", "times")})</span>
                      </span>
                      <span className="font-semibold text-ink tabular-nums">
                        {formatVND(cat.total)} ({cat.pct}%)
                      </span>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-blush-100">
                      <div
                        className="h-full rounded-full bg-rose"
                        style={{ width: `${Math.max(cat.pct, 4)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </section>
          ) : null}

          {/* 5. Phát hiện khoản chi bất thường (chỉ hiện fallback nếu /api/insights chưa có) */}
          {!(tab === "expense" && insights.status === "ready") ? (
          <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
            <div className="mb-2 flex items-center justify-between">
              <h2 className="text-[14px] font-bold text-ink">
                {t("Phát hiện khoản chi bất thường", "Unusual expenses")}
              </h2>
              <Badge tone={anomalies.length > 0 ? "warning" : "success"}>
                {anomalies.length > 0 ? t(`${anomalies.length} khoản`, `${anomalies.length} item(s)`) : t("Ổn định", "Stable")}
              </Badge>
            </div>
            {anomalies.length === 0 ? (
              <p className="text-[12px] text-muted">
                {t("Chưa phát hiện khoản chi nào cao bất thường so với thói quen của bạn.", "No unusually high expenses compared to your habits.")}
              </p>
            ) : (
              <ul className="flex flex-col gap-2">
                {anomalies.map(({ tx, ratioToAvg }) => (
                  <li
                    key={tx.tx_id}
                    className="rounded-[12px] border border-warning/30 bg-warning-soft/50 p-3 text-[12px]"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-ink">
                        {serverText(tx.counterparty)}
                      </span>
                      <span className="font-bold text-danger tabular-nums">
                        {formatVND(Math.abs(tx.amount))}
                      </span>
                    </div>
                    <p className="mt-0.5 text-warning">
                      {t("Cao gấp", "")} <strong>{ratioToAvg}×</strong> {t("mức chi trung bình", "your average spend")} ({dayLabel(tx.ts)})
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </section>
          ) : null}

          {/* 6. Danh sách giao dịch thuộc tab đang chọn */}
          <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
            <h2 className="mb-2 text-[15px] font-semibold text-ink">
              {tab === "income" ? t("Các khoản thu", "Income items") : t("Các khoản chi", "Expenses")} (
              {filteredTxs.length})
            </h2>
            {filteredTxs.length === 0 ? (
              <p className="py-4 text-center text-[13px] text-muted">
                {t("Chưa có giao dịch nào.", "No transactions yet.")}
              </p>
            ) : (
              <>
                <ul>
                  {(showAllTxs ? filteredTxs : filteredTxs.slice(0, 20)).map((tx) => (
                    <TransactionRow key={tx.tx_id} tx={tx} showDate />
                  ))}
                </ul>
                {filteredTxs.length > 20 ? (
                  <button
                    type="button"
                    onClick={() => setShowAllTxs((v) => !v)}
                    className="mt-3 h-9 w-full rounded-full border border-hairline-strong bg-canvas text-[12px] font-semibold text-rose-deep"
                  >
                    {showAllTxs
                      ? t("Thu gọn danh sách", "Show less")
                      : t(
                          `Xem tất cả (${filteredTxs.length} giao dịch)`,
                          `Show all (${filteredTxs.length} transactions)`,
                        )}
                  </button>
                ) : null}
              </>
            )}
          </section>
        </div>
      )}
    </div>
  );
}

export default function AnalyticsPage() {
  return (
    <Suspense
      fallback={
        <div className="flex flex-col gap-4 px-5 pt-6">
          <SkeletonBlock className="h-12" />
          <SkeletonBlock className="h-56" />
        </div>
      }
    >
      <AnalyticsContent />
    </Suspense>
  );
}
