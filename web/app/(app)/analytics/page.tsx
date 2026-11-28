"use client";

import Link from "next/link";
import { Suspense, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { ErrorNote, SkeletonBlock } from "@/components/ui";
import { TransactionRow } from "@/components/wallet/TransactionRow";
import { loadTransactions } from "@/lib/data";
import { formatDayMonth, formatVND, SIM_TODAY } from "@/lib/format";
import { usePersona } from "@/lib/session";
import type { Transaction } from "@/lib/types";
import { useResource } from "@/lib/useResource";

type ChartTab = "expense" | "income";

interface DailyPoint {
  date: string;
  label: string;
  expense: number;
  income: number;
}

function buildSeries(txs: Transaction[]): DailyPoint[] {
  const map = new Map<string, { expense: number; income: number }>();

  // Lấy 14 ngày gần nhất tính từ SIM_TODAY
  const end = new Date(`${SIM_TODAY}T00:00:00Z`);
  for (let i = 13; i >= 0; i--) {
    const d = new Date(end);
    d.setUTCDate(end.getUTCDate() - i);
    const iso = d.toISOString().slice(0, 10);
    map.set(iso, { expense: 0, income: 0 });
  }

  for (const tx of txs) {
    const iso = tx.ts.slice(0, 10);
    const entry = map.get(iso);
    if (!entry) continue;
    if (tx.amount > 0) entry.income += tx.amount;
    else if (tx.category !== "piggy_in") entry.expense += Math.abs(tx.amount);
  }

  return Array.from(map.entries()).map(([date, vals]) => ({
    date,
    label: formatDayMonth(date),
    expense: vals.expense,
    income: vals.income,
  }));
}

function shortAmount(v: number): string {
  if (v === 0) return "0";
  if (v >= 1_000_000) return `${parseFloat((v / 1_000_000).toFixed(1))}tr`;
  if (v >= 1_000) return `${Math.round(v / 1_000)}k`;
  return String(v);
}

function LineChart({
  points,
  tab,
}: {
  points: DailyPoint[];
  tab: ChartTab;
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
        aria-label={tab === "income" ? "Đồ thị đường thu nhập 14 ngày" : "Đồ thị đường chi tiêu 14 ngày"}
      >
        <defs>
          <linearGradient id={fillId} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={strokeColor} stopOpacity="0.28" />
            <stop offset="100%" stopColor={strokeColor} stopOpacity="0.02" />
          </linearGradient>
        </defs>

        {/* Horizontal grid lines */}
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

        {/* Area & Line */}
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

        {/* Data points & X labels */}
        {coords.map((c, idx) => (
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
            {idx % 3 === 0 || idx === coords.length - 1 ? (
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
        ))}
      </svg>
    </div>
  );
}

function AnalyticsContent() {
  const session = usePersona();
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialTab: ChartTab =
    searchParams.get("tab") === "income" ? "income" : "expense";
  const [tab, setTab] = useState<ChartTab>(initialTab);

  useEffect(() => {
    if (session.status === "none") router.replace("/");
  }, [session.status, router]);

  const userId = session.status === "ready" ? session.persona.user_id : null;
  const txs = useResource(userId, loadTransactions);

  const series = useMemo(
    () => (txs.status === "ready" ? buildSeries(txs.data) : []),
    [txs],
  );

  const filteredTxs = useMemo(() => {
    if (txs.status !== "ready") return [];
    return txs.data.filter((tx) =>
      tab === "income"
        ? tx.amount > 0
        : tx.amount < 0 && tx.category !== "piggy_in",
    );
  }, [txs, tab]);

  const total = useMemo(
    () => filteredTxs.reduce((s, tx) => s + Math.abs(tx.amount), 0),
    [filteredTxs],
  );

  const peakDay = useMemo(() => {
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

  return (
    <div className="flex-1 overflow-y-auto bg-canvas px-4 pb-8 pt-6">
      {/* Header */}
      <div className="mb-4 flex items-center gap-3">
        <Link
          href="/wallet"
          className="inline-flex h-9 items-center rounded-full border border-hairline bg-white px-3.5 text-[13px] font-medium text-ink"
        >
          ← Tổng quan
        </Link>
        <h1 className="font-display text-[22px] font-bold text-ink">
          Quá trình thu chi
        </h1>
      </div>

      {/* Tabs */}
      <div className="mb-4 grid grid-cols-2 gap-2 rounded-full border border-hairline bg-white p-1">
        <button
          type="button"
          onClick={() => setTab("expense")}
          className={`rounded-full py-2 text-[13px] font-semibold transition-colors ${
            tab === "expense"
              ? "bg-rose text-white"
              : "text-muted hover:text-ink"
          }`}
        >
          Chi tiêu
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
          Thu nhập
        </button>
      </div>

      {txs.status === "loading" ? (
        <SkeletonBlock className="h-64" />
      ) : txs.status === "error" ? (
        <ErrorNote />
      ) : (
        <div className="flex flex-col gap-4">
          {/* Line chart card */}
          <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
            <div className="mb-2 flex items-baseline justify-between">
              <div>
                <p className="text-[12px] text-muted">
                  {tab === "income"
                    ? "Tổng thu nhập ghi nhận"
                    : "Tổng chi tiêu ghi nhận"}
                </p>
                <p className="font-display text-[26px] font-bold text-ink">
                  {formatVND(total)}
                </p>
              </div>
              <span className="rounded-full bg-blush-50 px-2.5 py-1 text-[11px] font-medium text-rose-deep">
                14 ngày gần nhất
              </span>
            </div>

            <LineChart points={series} tab={tab} />

            {peakDay ? (
              <p className="mt-2 border-t border-hairline pt-2.5 text-[12px] text-muted">
                Ngày cao nhất:{" "}
                <span className="font-semibold text-ink">{peakDay.label}</span> (
                {formatVND(tab === "income" ? peakDay.income : peakDay.expense)})
              </p>
            ) : null}
          </section>

          {/* Transactions list for selected tab */}
          <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
            <h2 className="mb-2 text-[15px] font-semibold text-ink">
              {tab === "income" ? "Các khoản thu" : "Các khoản chi"} (
              {filteredTxs.length})
            </h2>
            {filteredTxs.length === 0 ? (
              <p className="py-4 text-center text-[13px] text-muted">
                Chưa có giao dịch nào.
              </p>
            ) : (
              <ul>
                {filteredTxs.slice(0, 10).map((tx) => (
                  <TransactionRow key={tx.tx_id} tx={tx} showDate />
                ))}
              </ul>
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
