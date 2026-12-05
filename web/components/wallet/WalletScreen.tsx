"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { SpendingStructureChart } from "@/components/analytics/SpendingStructureChart";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { NotificationBell } from "@/components/NotificationBell";
import { DailySpendCard } from "@/components/wallet/DailySpendCard";
import { RecentTransactions } from "@/components/wallet/RecentTransactions";
import { ErrorNote, SkeletonBlock } from "@/components/ui";
import { createRecord } from "@/lib/api";
import { payBill, type BillItem } from "@/lib/actions";
import { isServerUser, loadTransactions, loadWallet } from "@/lib/data";
import { dayDiff, formatDayMonth, formatVND, SIM_TODAY } from "@/lib/format";
import { computeCategoryBreakdown, isExpense, isIncome } from "@/lib/insights";
import { usePersona } from "@/lib/session";
import {
  DEFAULT_APP_SETTINGS,
  loadAppSettings,
  saveAppSettings,
  SETTINGS_EVENT,
  type AppSettings,
  type PrimaryBalanceView,
} from "@/lib/settings";
import { useResource } from "@/lib/useResource";
import type { Transaction } from "@/lib/types";

import { t } from "@/lib/i18n";
import { serverText } from "@/lib/serverText";
// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function trieuStr(amount: number): string {
  const millions = Math.abs(amount) / 1_000_000;
  const value = Number.isInteger(millions) ? millions : parseFloat(millions.toFixed(1));
  return `${value} ${t("triệu", "M")}`;
}

function getMonth(iso: string) {
  return iso.slice(0, 7); // "2026-11"
}

function computeStats(txs: Transaction[]) {
  const thisMonth = SIM_TODAY.slice(0, 7);
  const lastMonth = (() => {
    const [y, m] = thisMonth.split("-").map(Number);
    const lm = m === 1 ? 12 : m - 1;
    const ly = m === 1 ? y - 1 : y;
    return `${ly}-${String(lm).padStart(2, "0")}`;
  })();

  let income = 0;
  let expense = 0;
  let lastIncome = 0;
  let lastExpense = 0;

  for (const tx of txs) {
    const mo = getMonth(tx.ts);
    if (mo === thisMonth) {
      if (isIncome(tx)) income += tx.amount;
      else if (isExpense(tx)) expense += Math.abs(tx.amount);
    } else if (mo === lastMonth) {
      if (isIncome(tx)) lastIncome += tx.amount;
      else if (isExpense(tx)) lastExpense += Math.abs(tx.amount);
    }
  }

  const thisNet = income - expense;
  const lastNet = lastIncome - lastExpense;
  const momPct = lastNet !== 0 ? ((thisNet - lastNet) / Math.abs(lastNet)) * 100 : 0;

  return { income, expense, momPct, budget: income || 12_000_000 };
}

// Mini inline bar chart — pure SVG, no library
function MiniBarChart({ amounts, color }: { amounts: number[]; color: string }) {
  const max = Math.max(...amounts, 1);
  const w = 56;
  const h = 28;
  const barW = 6;
  const gap = 3;
  const total = amounts.length;
  const startX = w - total * (barW + gap) + gap;

  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} aria-hidden>
      {amounts.map((v, i) => {
        const barH = Math.max(2, (v / max) * (h - 2));
        const x = startX + i * (barW + gap);
        const y = h - barH;
        const isLast = i === amounts.length - 1;
        return (
          <rect
            key={i}
            x={x}
            y={y}
            width={barW}
            height={barH}
            rx={2}
            fill={isLast ? color : `${color}66`}
          />
        );
      })}
    </svg>
  );
}

function weeklyBars(txs: Transaction[], positive: boolean): number[] {
  const bars: number[] = Array(6).fill(0);
  const today = new Date(`${SIM_TODAY}T00:00:00Z`);
  for (const tx of txs) {
    const isMatch = positive ? isIncome(tx) : isExpense(tx);
    if (!isMatch) continue;
    const d = new Date(`${tx.ts.slice(0, 10)}T00:00:00Z`);
    const daysAgo = Math.floor((today.getTime() - d.getTime()) / 86_400_000);
    const weekIdx = Math.floor(daysAgo / 7);
    if (weekIdx >= 0 && weekIdx < 6) {
      bars[5 - weekIdx] += Math.abs(tx.amount);
    }
  }
  return bars;
}

// ---------------------------------------------------------------------------
// Sub-components (light theme)
// ---------------------------------------------------------------------------

function TotalAssetsCard({
  balance,
  piggyTotal,
  momPct,
  hidden,
  primaryView,
  en,
  onToggleHidden,
}: {
  balance: number;
  piggyTotal: number;
  momPct: number;
  hidden: boolean;
  primaryView: PrimaryBalanceView;
  en: boolean;
  onToggleHidden: () => void;
}) {
  const total = balance + piggyTotal;
  const sign = momPct >= 0 ? "+" : "";
  const showAvailableFirst = primaryView === "available";
  return (
    <div className="hero-card-rose relative overflow-hidden rounded-[22px] border border-rose/25 px-5 py-5">
      <div
        aria-hidden
        className="pointer-events-none absolute -right-8 -top-8 h-28 w-28 rounded-full bg-rose/10 blur-2xl"
      />
      <div className="relative flex items-center justify-between gap-2">
        <p className="text-[13px] text-muted">
          {showAvailableFirst
            ? en
              ? "Available Wallet Balance 💗"
              : "Số dư ví khả dụng 💗"
            : en
              ? "Your Total Assets 💗"
              : "Tổng tài sản của bạn 💗"}
        </p>
        <button
          type="button"
          onClick={onToggleHidden}
          aria-label={hidden ? (en ? "Show balance" : "Hiện số dư") : en ? "Hide balance" : "Ẩn số dư"}
          className="inline-flex h-8 items-center gap-1 rounded-full border border-hairline bg-canvas px-2.5 text-[11px] font-semibold text-muted"
        >
          <span>{hidden ? "🙈" : "👁️"}</span>
          <span>{hidden ? (en ? "Show" : "Hiện") : en ? "Hide" : "Ẩn"}</span>
        </button>
      </div>
      <p className="mt-1 font-display text-[32px] font-bold leading-tight tabular-nums text-ink">
        {hidden ? "••••••••" : formatVND(showAvailableFirst ? balance : total)}
      </p>
      <div className="mt-2.5 grid grid-cols-2 gap-2 rounded-[14px] bg-canvas px-3 py-2 text-[12px]">
        <div>
          <p className="text-[11px] text-muted">
            {showAvailableFirst
              ? en
                ? "Total Assets"
                : "Tổng tài sản"
              : en
                ? "Available Balance"
                : "Số dư ví khả dụng"}
          </p>
          <p className="font-bold tabular-nums text-rose-deep">
            {hidden ? "••••••" : formatVND(showAvailableFirst ? total : balance)}
          </p>
        </div>
        <div className="border-l border-hairline pl-2.5">
          <p className="text-[11px] text-muted">
            {en ? "In Piggy Bank" : "Đang trong heo đất"}
          </p>
          <p className="font-bold tabular-nums text-ink">
            {hidden ? "••••••" : formatVND(piggyTotal)}
          </p>
        </div>
      </div>
      <span className="mt-2.5 inline-flex items-center gap-1.5 rounded-full bg-success-soft px-3 py-0.5 text-[12px] font-medium text-success">
        {sign}{parseFloat(momPct.toFixed(1))}%
        <span className="font-normal text-muted">
          {en ? "vs last month" : "So với tháng trước"}
        </span>
      </span>
    </div>
  );
}

function SummaryCards({
  income,
  expense,
  txs,
  hidden,
  en,
}: {
  income: number;
  expense: number;
  txs: Transaction[];
  hidden: boolean;
  en: boolean;
}) {
  const incBars = useMemo(() => weeklyBars(txs, true), [txs]);
  const expBars = useMemo(() => weeklyBars(txs, false), [txs]);

  return (
    <div className="grid grid-cols-2 gap-3">
      {/* Income */}
      <Link
        href="/analytics?tab=income"
        className="block rounded-[16px] border border-hairline bg-white px-4 py-4 shadow-sm transition-transform active:scale-[0.98]"
      >
        <div className="mb-1 flex items-center justify-between gap-1">
          <span className="flex items-center gap-1">
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden>
              <path d="M3 11L8 5l5 6" stroke="#65B995" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            <span className="text-[12px] text-muted">{en ? "Income" : "Thu nhập"}</span>
          </span>
          <span className="text-[11px] font-medium text-rose-deep">
            {en ? "Details ›" : "Chi tiết ›"}
          </span>
        </div>
        <p className="text-[16px] font-bold text-ink">
          {hidden ? "••••••" : en ? formatVND(income) : trieuStr(income)}
        </p>
        <div className="mt-2 flex justify-end">
          <MiniBarChart amounts={incBars} color="#65B995" />
        </div>
      </Link>

      {/* Expenses */}
      <Link
        href="/analytics?tab=expense"
        className="block rounded-[16px] border border-hairline bg-white px-4 py-4 shadow-sm transition-transform active:scale-[0.98]"
      >
        <div className="mb-1 flex items-center justify-between gap-1">
          <span className="flex items-center gap-1">
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden>
              <path d="M3 5l5 6 5-6" stroke="#E58BAF" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            <span className="text-[12px] text-muted">{en ? "Expenses" : "Chi tiêu"}</span>
          </span>
          <span className="text-[11px] font-medium text-rose-deep">
            {en ? "Details ›" : "Chi tiết ›"}
          </span>
        </div>
        <p className="text-[16px] font-bold text-ink">
          {hidden ? "••••••" : en ? formatVND(expense) : trieuStr(expense)}
        </p>
        <div className="mt-2 flex justify-end">
          <MiniBarChart amounts={expBars} color="#E58BAF" />
        </div>
      </Link>
    </div>
  );
}

function SpendingProgress({
  spent,
  budget,
  thresholds,
  en,
}: {
  spent: number;
  budget: number;
  thresholds: number[];
  en: boolean;
}) {
  const rawPct = budget > 0 ? (spent / budget) * 100 : 0;
  const pct = Math.min(rawPct, 100);
  const isOver = rawPct >= 100 && (thresholds.includes(100) || thresholds.length === 0);
  const crossedWarn = thresholds
    .filter((t) => t < 100 && rawPct >= t)
    .sort((a, b) => b - a)[0];
  const isNear = !isOver && crossedWarn !== undefined;

  return (
    <div className="rounded-[16px] border border-hairline bg-white px-5 py-5 shadow-sm">
      <div className="flex items-center justify-between gap-2">
        <p className="text-[15px] font-semibold text-ink">
          {en ? "This month's spending" : "Chi tiêu tháng này"}
        </p>
        <Link
          href="/plan?tab=optimize"
          className="text-[12px] font-semibold text-rose-deep"
        >
          {en ? "Optimize ›" : "Tối ưu ›"}
        </Link>
      </div>
      <div className="mt-3 flex items-center justify-between text-[12px]">
        <span className="text-muted">
          {en ? `Used ${formatVND(spent)}` : `Đã sử dụng ${trieuStr(spent)}`}
        </span>
        <span
          className={`font-semibold ${
            isOver ? "text-danger" : isNear ? "text-warning" : "text-rose-deep"
          }`}
        >
          {parseFloat(rawPct.toFixed(1))}%
        </span>
      </div>
      <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-blush-100">
        <div
          className={`h-full rounded-full transition-all ${
            isOver ? "bg-danger" : isNear ? "bg-warning" : "bg-rose"
          }`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <p className="mt-1.5 text-[11px] text-muted">
        {en ? `Budget ${formatVND(budget)}` : `Ngân sách ${trieuStr(budget)} (${formatVND(budget)})`}
      </p>

      {isOver ? (
        <div
          role="alert"
          className="mt-3 flex items-center justify-between gap-2 rounded-[12px] border border-danger/30 bg-danger-bg px-3 py-2 text-[12px] text-danger"
        >
          <span>
            {en
              ? "🚨 Monthly budget exceeded! Cut non-essential spending."
              : "🚨 Đã vượt ngân sách tháng! Hãy cắt giảm chi không thiết yếu."}
          </span>
          <Link href="/plan?tab=optimize" className="shrink-0 font-bold underline">
            {en ? "Tips" : "Xem gợi ý"}
          </Link>
        </div>
      ) : isNear ? (
        <div
          role="status"
          className="mt-3 flex items-center justify-between gap-2 rounded-[12px] border border-warning/30 bg-warning-soft px-3 py-2 text-[12px] text-warning"
        >
          <span>
            {en
              ? `⚠️ Reached ${crossedWarn}% alert threshold (${Math.round(rawPct)}%).`
              : `⚠️ Đã chạm ngưỡng cảnh báo ${crossedWarn}% (${Math.round(rawPct)}%). Cân nhắc chi tiêu cuối tháng.`}
          </span>
          <Link href="/plan?tab=optimize" className="shrink-0 font-bold underline">
            {en ? "Adjust" : "Điều chỉnh"}
          </Link>
        </div>
      ) : null}
    </div>
  );
}

/** Message computed from actual income and expenses this month, not a hardcoded string. */
function nudgeText(name: string, income: number, expense: number, en: boolean): string {
  if (income <= 0) {
    if (expense <= 0) {
      return en
        ? `No income or spending recorded for ${name} this month yet.`
        : `Tháng này ${name} chưa có khoản thu chi nào được ghi nhận.`;
    }
    return en
      ? `${name} has no income recorded this month but has spent ${formatVND(expense)}. Remember to log your income.`
      : `Tháng này ${name} chưa có khoản thu nào nhưng đã chi ${formatVND(expense)}. Nhớ ghi lại các khoản thu nhé.`;
  }
  const net = income - expense;
  const ratePct = Math.round((net / income) * 100);
  if (net < 0) {
    return en
      ? `${name} has spent ${formatVND(-net)} more than earned this month. See the budget tips to rebalance.`
      : `Tháng này ${name} đã chi nhiều hơn thu ${formatVND(-net)}. Xem gợi ý tối ưu ngân sách để cân lại nhé.`;
  }
  if (ratePct >= 20) {
    return en
      ? `${name} is saving ${ratePct}% of income this month. Keep it up! 🎀`
      : `Tháng này ${name} đang để dành được ${ratePct}% thu nhập. Cố gắng duy trì nhé 🎀`;
  }
  return en
    ? `${name} has saved only ${ratePct}% of income this month. Try to keep at least 20%.`
    : `Tháng này ${name} mới để dành được ${ratePct}% thu nhập. Thử giữ lại ít nhất 20% nhé.`;
}

function AIBubble({
  name,
  income,
  ai,
  spent,
  budget,
  en,
}: {
  name: string;
  income: number;
  ai: AppSettings["ai"];
  spent: number;
  budget: number;
  en: boolean;
}) {
  const spentPct = budget > 0 ? Math.round((spent / budget) * 100) : 0;
  const triggerProactive =
    ai.proactivity === "proactive" && spentPct >= ai.proactiveThresholdPct;

  const message = triggerProactive
    ? en
      ? `⚠️ Proactive alert: Monthly spending reached ${spentPct}% of budget (above your ${ai.proactiveThresholdPct}% threshold). Tap Ask Alune to optimize!`
      : `⚠️ Cảnh báo chủ động: Chi tiêu tháng này đã đạt ${spentPct}% ngân sách (vượt ngưỡng ${ai.proactiveThresholdPct}% bạn đặt theo dõi cho mục ${ai.proactiveCategory}). Bấm hỏi Alune để tối ưu ngay nhé!`
    : ai.style === "concise"
      ? en
        ? `Monthly progress: ${spentPct}% of budget used.`
        : `Tiến độ tháng: đã dùng ${spentPct}% ngân sách.`
      : nudgeText(name, income, spent, en);

  return (
    <div
      className={`rounded-[16px] border px-5 py-4 ${
        triggerProactive
          ? "border-warning/40 bg-warning-soft/70"
          : "border-rose/20 bg-blush-50"
      }`}
    >
      <div className="mb-1 flex items-center justify-between gap-2">
        <p className="flex items-center gap-1.5 text-[13px] font-semibold text-rose-deep">
          <span>{triggerProactive ? "🔔" : "✨"}</span>{" "}
          {triggerProactive
            ? en
              ? "Alune Proactive Alert"
              : "Alune cảnh báo chủ động"
            : en
              ? "Alune says"
              : "Alune nhắn bạn"}
        </p>
        <div className="flex items-center gap-3">
          <Link
            href="/chat"
            className="text-[12px] font-semibold text-rose-deep"
          >
            {en ? "Ask Alune ›" : "Hỏi Alune ›"}
          </Link>
          <Link
            href="/credit"
            className="text-[12px] font-semibold text-rose-deep"
          >
            {en ? "Credit ›" : "Tín dụng ›"}
          </Link>
        </div>
      </div>
      <p className="text-[13px] leading-relaxed text-ink">{message}</p>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main screen
// ---------------------------------------------------------------------------

export function WalletScreen() {
  const session = usePersona();
  const router = useRouter();
  const [hideBalanceOverride, setHideBalanceOverride] = useState<boolean | null>(null);
  const [refreshTick, setRefreshTick] = useState(0);
  const [pendingBill, setPendingBill] = useState<BillItem | null>(null);
  const [billNotice, setBillNotice] = useState<string | null>(null);
  const [realToday, setRealToday] = useState<string | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      const now = new Date();
      setRealToday(
        `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`,
      );
    }, 0);
    return () => clearTimeout(timer);
  }, []);

  useEffect(() => {
    if (session.status === "none") router.replace("/");
  }, [session.status, router]);

  const userId = session.status === "ready" ? session.persona.user_id : null;
  const [settingsTick, setSettingsTick] = useState(0);

  useEffect(() => {
    const onSettings = () => setSettingsTick((t) => t + 1);
    window.addEventListener(SETTINGS_EVENT, onSettings);
    window.addEventListener("storage", onSettings);
    return () => {
      window.removeEventListener(SETTINGS_EVENT, onSettings);
      window.removeEventListener("storage", onSettings);
    };
  }, []);

  const appSettings = useMemo(() => {
    void settingsTick;
    return userId ? loadAppSettings(userId) : DEFAULT_APP_SETTINGS;
  }, [userId, settingsTick]);
  const hideBalance =
    hideBalanceOverride ?? appSettings.display.hideBalanceByDefault;
  const widgets = appSettings.display.dashboardWidgets;
  const en = appSettings.general.language === "en";
  const wallet = useResource(
    userId ? `${userId}:${refreshTick}` : null,
    () => loadWallet(userId!),
  );
  const txs = useResource(
    userId ? `${userId}:${refreshTick}` : null,
    () => loadTransactions(userId!),
  );

  const stats = useMemo(
    () => (txs.status === "ready" ? computeStats(txs.data) : null),
    [txs],
  );

  const todaySpent = useMemo(() => {
    if (txs.status !== "ready") return 0;
    let total = 0;
    for (const tx of txs.data) {
      if (!isExpense(tx)) continue;
      if (tx.ts.slice(0, 10) === SIM_TODAY) {
        total += Math.abs(tx.amount);
        continue;
      }
      if (!realToday) continue;
      const dt = new Date(tx.ts);
      if (!Number.isNaN(dt.getTime())) {
        const key = `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
        if (key === realToday) {
          total += Math.abs(tx.amount);
        }
      }
    }
    return total;
  }, [txs, realToday]);

  const monthCategorySlices = useMemo(() => {
    if (txs.status !== "ready") return [];
    const curMonth = SIM_TODAY.slice(0, 7);
    const monthTxs = txs.data.filter((tx) => tx.ts.startsWith(curMonth));
    return computeCategoryBreakdown(monthTxs).map((c) => ({
      key: c.category,
      label: c.label,
      amount: c.total,
      pct: c.pct,
    }));
  }, [txs]);

  const piggyTotal = useMemo(
    () =>
      wallet.status === "ready"
        ? wallet.data.piggybanks.reduce((s, p) => s + p.saved_amount, 0)
        : 0,
    [wallet],
  );
  // Piggy banks can only be withdrawn once the goal is met ("Break piggy" on the Goals page)
  const readyPiggyTotal = useMemo(
    () =>
      wallet.status === "ready"
        ? wallet.data.piggybanks
            .filter((p) => p.saved_amount > 0 && p.saved_amount >= p.goal_amount)
            .reduce((s, p) => s + p.saved_amount, 0)
        : 0,
    [wallet],
  );

  if (session.status !== "ready") {
    return (
      <div className="flex flex-col gap-4 px-5 pt-6" aria-busy="true">
        <SkeletonBlock className="h-14" />
        <SkeletonBlock className="h-48" />
        <SkeletonBlock className="h-32" />
      </div>
    );
  }

  const { persona } = session;

  return (
    <div className="flex-1 overflow-y-auto bg-canvas pb-6">
      {/* Header */}
      <header className="flex items-center justify-between gap-3 px-5 pb-4 pt-6">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <p className="truncate text-[12px] text-muted">
              {persona.study_year > 0
                ? t(
                    `${persona.university}, năm ${persona.study_year}`,
                    `${serverText(persona.university)}, year ${persona.study_year}`,
                  )
                : serverText(persona.university)}
            </p>
            <span className="shrink-0 rounded-full bg-blush-50 px-2 py-0.5 text-[10px] font-semibold text-rose-deep border border-hairline">
              {en ? "Simulated" : "Mô phỏng"}
            </span>
          </div>
          <h1 className="truncate font-display text-[24px] font-bold leading-tight text-ink">
            {en ? `Hi ${persona.display_name} 👋` : `Chào ${persona.display_name} 👋`}
          </h1>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          <button
            type="button"
            onClick={() => {
              if (!userId) return;
              const nextTheme = appSettings.general.theme === "dark" ? "light" : "dark";
              saveAppSettings(userId, {
                ...appSettings,
                general: { ...appSettings.general, theme: nextTheme },
              });
            }}
            aria-label={
              appSettings.general.theme === "dark"
                ? en
                  ? "Switch to Light Mode"
                  : "Chuyển sang giao diện Sáng"
                : en
                  ? "Switch to Dark Mode"
                  : "Chuyển sang giao diện Tối"
            }
            className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-hairline bg-white text-[16px] shadow-sm transition-transform active:scale-95"
          >
            {appSettings.general.theme === "dark" ? "☀️" : "🌙"}
          </button>
          <NotificationBell />
          <Link
            href="/profile"
            aria-label={en ? "Account & Settings" : "Tài khoản cá nhân"}
            className="flex min-h-[44px] shrink-0 items-center gap-2 rounded-full border border-hairline bg-white p-1 shadow-sm sm:pr-3"
          >
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-blush-100 font-bold text-[18px] text-rose-deep">
              {persona.avatar}
            </span>
            {/* Narrow mobile screens: show avatar only so the greeting line does not wrap */}
            <span className="hidden text-[12px] font-semibold text-ink sm:inline">
              {en ? "Account" : "Cá nhân"}
            </span>
          </Link>
        </div>
      </header>

      {/* Body */}
      <div className="flex flex-col gap-3 px-4">
        {/* Loading */}
        {(wallet.status === "loading" || txs.status === "loading") && (
          <div className="flex flex-col gap-3" aria-busy="true">
            <SkeletonBlock className="h-28 rounded-[20px]" />
            <SkeletonBlock className="h-24" />
            <SkeletonBlock className="h-20" />
          </div>
        )}

        {/* Error */}
        {wallet.status === "error" && <ErrorNote />}

        {/* Content */}
        {billNotice ? (
          <p className="rounded-[14px] bg-success-soft px-4 py-2 text-[12px] font-medium text-success">
            ✓ {billNotice}
          </p>
        ) : null}

        {wallet.status === "ready" && stats && (
          // Desktop: 2 columns (balance + actions | stats + bills). Mobile: `contents`
          // so cards remain stacked in a single column in the original order.
          <div className="contents lg:grid lg:grid-cols-2 lg:items-start lg:gap-4">
            <div className="contents lg:flex lg:flex-col lg:gap-3">
              {widgets.totalAssets ? (
                <TotalAssetsCard
                  balance={wallet.data.balance}
                  piggyTotal={piggyTotal}
                  momPct={stats.momPct}
                  hidden={hideBalance}
                  primaryView={appSettings.display.primaryBalanceView}
                  en={en}
                  onToggleHidden={() => setHideBalanceOverride(!hideBalance)}
                />
              ) : null}

              {/* Warning when available wallet balance is empty or low (< 200,000 VND) */}
              {wallet.data.balance <= 0 ? (
                <div
                  role="alert"
                  className="rounded-[16px] border border-danger/40 bg-danger-bg px-4 py-3 text-[12px] text-danger"
                >
                  <p className="font-bold">
                    {t("🚨 Số dư ví khả dụng đã hết (0đ)", "🚨 Your wallet balance is empty (0đ)")}
                  </p>
                  <p className="mt-0.5 text-ink">
                    {readyPiggyTotal > 0
                      ? t(`Bạn có heo đất đã đủ mục tiêu (${formatVND(readyPiggyTotal)}). Có thể đập heo để chuyển tiền về ví, hoặc ghi khoản thu mới.`, `You have piggy banks that reached their goal (${formatVND(readyPiggyTotal)}). Break one to move the money to your wallet, or record new income.`)
                      : t("Hãy ghi nhận khoản thu mới hoặc tạm hoãn các khoản chi chưa cấp thiết.", "Record new income or put off non-urgent spending.")}
                  </p>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {readyPiggyTotal > 0 ? (
                      <Link
                        href="/goal"
                        className="rounded-full bg-rose px-3 py-1 text-[11px] font-semibold text-white"
                      >
                        {t("🐷 Đập heo đã đủ mục tiêu", "🐷 Break a full piggy bank")}
                      </Link>
                    ) : null}
                    <Link
                      href="/transactions"
                      className="rounded-full border border-hairline-strong bg-white px-3 py-1 text-[11px] font-semibold text-ink"
                    >
                      {t("+ Ghi khoản thu", "+ Record income")}
                    </Link>
                  </div>
                </div>
              ) : wallet.data.balance < 200_000 ? (
                <div
                  role="status"
                  className="rounded-[16px] border border-warning/40 bg-warning-soft/80 px-4 py-3 text-[12px] text-warning"
                >
                  <p className="font-bold">
                    {t("⚠️ Số dư ví khả dụng đang thấp", "⚠️ Your wallet balance is low")} ({formatVND(wallet.data.balance)})
                  </p>
                  <p className="mt-0.5 text-ink">
                    {t("Ưu tiên các hóa đơn sắp đến hạn và tạm hoãn khoản chi chưa cấp thiết.", "Put upcoming bills first and postpone non-urgent spending.")}
                  </p>
                  {readyPiggyTotal > 0 ? (
                    <Link
                      href="/goal"
                      className="mt-1.5 inline-block text-[11px] font-bold text-rose-deep underline"
                    >
                      {t("Có heo đất đã đủ mục tiêu, mở để đập heo ›", "A piggy bank reached its goal — open it to break ›")}
                    </Link>
                  ) : null}
                </div>
              ) : null}

              {/* Highlighted quick-action bar */}
              <div className="grid grid-cols-2 gap-2.5">
                <Link
                  href="/transfer"
                  className="group flex items-center gap-2.5 rounded-[18px] bg-gradient-to-r from-[#7B6BD4] via-[#8F7EE8] to-[#A99BEF] px-3.5 py-3 text-[13px] font-bold text-white shadow-md shadow-[#8172D5]/25 transition-all hover:-translate-y-0.5 hover:brightness-105 active:scale-[0.98]"
                >
                  <span
                    aria-hidden
                    className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white/20 text-[16px]"
                  >
                    💸
                  </span>
                  <span className="truncate">{en ? "Transfer" : "Chuyển tiền"}</span>
                </Link>
                <Link
                  href="/subscriptions"
                  className="group flex items-center gap-2.5 rounded-[18px] border border-hairline-strong bg-white px-3.5 py-3 text-[12.5px] font-semibold text-ink shadow-sm transition-all hover:-translate-y-0.5 hover:border-rose/60 hover:shadow-md active:scale-[0.98]"
                >
                  <span
                    aria-hidden
                    className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#65B995]/18 text-[15px]"
                  >
                    🔄
                  </span>
                  <span className="truncate">{en ? "Subscriptions" : "Đăng ký định kỳ"}</span>
                </Link>
                <Link
                  href="/goal"
                  className="group flex items-center gap-2.5 rounded-[18px] border border-hairline-strong bg-white px-3.5 py-3 text-[12.5px] font-semibold text-ink shadow-sm transition-all hover:-translate-y-0.5 hover:border-rose/60 hover:shadow-md active:scale-[0.98]"
                >
                  <span
                    aria-hidden
                    className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#A99BEF]/22 text-[15px]"
                  >
                    🐷
                  </span>
                  <span className="truncate">{en ? "Piggy Bank" : "Heo đất"}</span>
                </Link>
                <Link
                  href="/plan?tab=scam"
                  className="group flex items-center gap-2.5 rounded-[18px] border border-hairline-strong bg-white px-3.5 py-3 text-[12.5px] font-semibold text-ink shadow-sm transition-all hover:-translate-y-0.5 hover:border-rose/60 hover:shadow-md active:scale-[0.98]"
                >
                  <span
                    aria-hidden
                    className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#E58BAF]/20 text-[15px]"
                  >
                    🛡️
                  </span>
                  <span className="truncate">{en ? "Scam Guard" : "Quét lừa đảo"}</span>
                </Link>
              </div>

              {widgets.dailySpend && wallet.data.safe_to_spend ? (
                <DailySpendCard
                  key={persona.user_id}
                  userId={persona.user_id}
                  safe={wallet.data.safe_to_spend}
                  piggybanks={wallet.data.piggybanks}
                  hidden={hideBalance}
                  todaySpent={todaySpent}
                />
              ) : null}

              {/* Monthly spending structure chart — placed in the left column on desktop to balance both columns */}
              {monthCategorySlices.length > 0 ? (
                <SpendingStructureChart
                  title={en ? "Spending Structure" : "Cơ cấu chi tiêu tháng này"}
                  subtitle={
                    en
                      ? `Month ${SIM_TODAY.slice(0, 7)}`
                      : `Tháng ${SIM_TODAY.slice(5, 7)}/${SIM_TODAY.slice(0, 4)}`
                  }
                  slices={monthCategorySlices}
                  actionHref="/analytics"
                  actionLabel={en ? "Details ›" : "Phân tích ›"}
                />
              ) : null}
            </div>

            <div className="contents lg:flex lg:flex-col lg:gap-3">
              {widgets.summaryCards ? (
                <>
                  <SummaryCards
                    income={stats.income}
                    expense={stats.expense}
                    txs={txs.status === "ready" ? txs.data : []}
                    hidden={hideBalance}
                    en={en}
                  />
                  <SpendingProgress
                    spent={stats.expense}
                    budget={
                      appSettings.budget.monthlyDefault > 0
                        ? appSettings.budget.monthlyDefault
                        : stats.budget
                    }
                    thresholds={appSettings.budget.alertThresholds}
                    en={en}
                  />
                </>
              ) : null}

              {/* Upcoming bills */}
              {widgets.upcomingBills && wallet.data.upcoming_bills.length > 0 ? (
                <section className="rounded-[16px] border border-hairline bg-white px-4 py-4 shadow-sm">
                  <p className="mb-2.5 text-[14px] font-bold text-ink">
                    🧾 {en ? "Upcoming bills" : "Hóa đơn sắp đến hạn"} ({wallet.data.upcoming_bills.length})
                  </p>
                  <ul className="flex flex-col gap-2">
                    {wallet.data.upcoming_bills.map((bill) => {
                      const daysLeft = dayDiff(SIM_TODAY, bill.due_date);
                      return (
                        <li
                          key={bill.bill_id}
                          className="flex items-center justify-between gap-2 rounded-[12px] bg-canvas px-3 py-2.5 text-[12px]"
                        >
                          <div className="min-w-0">
                            <p className="truncate font-semibold text-ink">
                              {serverText(bill.biller)}
                            </p>
                            <p className="text-[11px] text-muted">
                              {en ? "Due" : "Hạn"} {formatDayMonth(bill.due_date)}
                              {daysLeft >= 0
                                ? en
                                  ? ` (${daysLeft}d left)`
                                  : ` (còn ${daysLeft} ngày)`
                                : en
                                  ? " (overdue)"
                                  : " (quá hạn)"}
                            </p>
                          </div>
                          <div className="flex shrink-0 items-center gap-2">
                            <span className="font-bold text-ink tabular-nums">
                              {formatVND(bill.amount)}
                            </span>
                            <button
                              type="button"
                              onClick={() => setPendingBill(bill)}
                              className="rounded-full bg-rose px-3 py-1 text-[11px] font-semibold text-white"
                            >
                              {en ? "Pay now" : "Trả ngay"}
                            </button>
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                </section>
              ) : null}

              <AIBubble
                name={persona.display_name}
                ai={appSettings.ai}
                income={stats.income}
                spent={stats.expense}
                budget={
                  appSettings.budget.monthlyDefault > 0
                    ? appSettings.budget.monthlyDefault
                    : stats.budget
                }
                en={en}
              />
            </div>
          </div>
        )}

        {/* Recent transactions */}
        {widgets.recentTransactions ? <RecentTransactions state={txs} /> : null}
      </div>

      <ConfirmDialog
        open={pendingBill !== null}
        title={t("Xác nhận thanh toán hóa đơn?", "Pay this bill?")}
        description={
          pendingBill
            ? t(`Thanh toán hóa đơn "${pendingBill.biller}" số tiền ${formatVND(pendingBill.amount)} từ số dư ví?`, `Pay "${serverText(pendingBill.biller)}" ${formatVND(pendingBill.amount)} from your wallet?`)
            : ""
        }
        confirmLabel={t("Thanh toán", "Pay")}
        onConfirm={async () => {
          if (!pendingBill || !userId) return;
          if (wallet.status === "ready" && pendingBill.amount > wallet.data.balance) {
            setPendingBill(null);
            setBillNotice(
              t(`Số dư ví không đủ để trả hóa đơn ${pendingBill.biller}.`, `Not enough balance to pay ${serverText(pendingBill.biller)}.`),
            );
            setTimeout(() => setBillNotice(null), 3500);
            return;
          }
          if (isServerUser(userId)) {
            const bill = pendingBill;
            setPendingBill(null); // close immediately to prevent double-clicking pay
            try {
              await createRecord(userId, {
                kind: "expense",
                amount: bill.amount,
                category: bill.biller.toLowerCase().includes("mạng") ? "bill_phone" : "bill_utility",
                counterparty: bill.biller,
                note: "Thanh toán hóa đơn (mô phỏng)",
                source: "wallet",
                bill_id: bill.bill_id,
              });
            } catch (err) {
              setBillNotice(err instanceof Error ? err.message : "Không trả được hóa đơn.");
              setTimeout(() => setBillNotice(null), 3500);
              return;
            }
          }
          payBill(userId, pendingBill, SIM_TODAY);
          setBillNotice(
            t(`Đã thanh toán hóa đơn "${pendingBill.biller}" (${formatVND(pendingBill.amount)}).`, `Bill "${serverText(pendingBill.biller)}" paid (${formatVND(pendingBill.amount)}).`),
          );
          setPendingBill(null);
          setRefreshTick((t) => t + 1);
          setTimeout(() => setBillNotice(null), 3500);
        }}
        onCancel={() => setPendingBill(null)}
      />
    </div>
  );
}
