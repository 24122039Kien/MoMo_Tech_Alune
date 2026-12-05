"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import {
  DEFAULT_DAILY_SPEND_CONFIG,
  loadOverlay,
  saveDailySpendConfig,
  type DailySpendConfig,
  type DailySpendMode,
} from "@/lib/actions";
import { formatVND } from "@/lib/format";
import { t, useLanguage } from "@/lib/i18n";
import type { Piggybank, Wallet } from "@/lib/types";

import { serverText } from "@/lib/serverText";
interface DailySpendCardProps {
  userId: string;
  safe: NonNullable<Wallet["safe_to_spend"]>;
  piggybanks: Piggybank[];
  hidden: boolean;
  todaySpent?: number;
}

const MODE_OPTIONS: { id: DailySpendMode; label: string; labelEn: string }[] = [
  { id: "default", label: "Mặc định", labelEn: "Default" },
  { id: "save_pct", label: "% Tiết kiệm", labelEn: "Savings %" },
  { id: "daily_cap", label: "Tự đặt/ngày", labelEn: "Daily Cap" },
  { id: "goal_based", label: "Theo mục tiêu", labelEn: "By Goal" },
];

const SAVE_PCT_PRESETS = [10, 20, 30, 40, 50];
const HORIZON_PRESETS = [7, 14, 30];
const DAILY_CAP_PRESETS = [50_000, 100_000, 150_000, 200_000, 300_000];
const GOAL_DAYS_PRESETS = [14, 30, 60, 90];

interface ComputedDailySpend {
  perDay: number;
  badge: string | null;
  formula: string;
  hiddenFormula: string;
  note?: {
    tone: "ok" | "warn";
    text: string;
  };
}

interface DailySpendSnapshot {
  date: string; // YYYY-MM-DD for the current day
  perDay: number;
  balance: number;
  billsTotal: number;
  daysLeft: number;
}

function todayLocalKey(now: Date = new Date()): string {
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

function isAlertDismissedToday(userId: string): boolean {
  if (typeof window === "undefined") return false;
  try {
    return (
      window.localStorage.getItem(`alune.daily_spend_alert_dismissed.${userId}`) ===
      todayLocalKey()
    );
  } catch {
    return false;
  }
}

function dismissAlertForToday(userId: string): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(
      `alune.daily_spend_alert_dismissed.${userId}`,
      todayLocalKey(),
    );
  } catch {
    // Ignore storage quota errors
  }
}

/** Remaining days from today through the end of the current month (inclusive). */
function remainingDaysInCurrentMonth(now: Date = new Date()): number {
  const lastDay = new Date(now.getFullYear(), now.getMonth() + 1, 0).getDate();
  return Math.max(1, lastDay - now.getDate() + 1);
}

/**
 * Lock the default daily limit once per day per account;
 * only recalculate on a new day based on the current balance.
 */
function getOrCreateDailySnapshot(
  userId: string,
  balance: number,
  billsTotal: number,
  daysLeft: number,
): DailySpendSnapshot {
  const today = todayLocalKey();
  const storageKey = `alune.daily_spend_snapshot.${userId}`;
  if (typeof window !== "undefined") {
    try {
      const raw = window.localStorage.getItem(storageKey);
      if (raw) {
        const parsed = JSON.parse(raw) as Partial<DailySpendSnapshot>;
        if (
          parsed.date === today &&
          typeof parsed.perDay === "number" &&
          typeof parsed.balance === "number" &&
          typeof parsed.billsTotal === "number" &&
          typeof parsed.daysLeft === "number"
        ) {
          return parsed as DailySpendSnapshot;
        }
      }
    } catch {
      // Ignore corrupted stored data
    }
  }
  const net = Math.max(0, balance - billsTotal);
  const perDay = Math.floor((net * 0.8) / Math.max(1, daysLeft) / 1000) * 1000;
  const fresh: DailySpendSnapshot = {
    date: today,
    perDay,
    balance,
    billsTotal,
    daysLeft,
  };
  if (typeof window !== "undefined") {
    try {
      window.localStorage.setItem(storageKey, JSON.stringify(fresh));
    } catch {
      // Ignore storage quota errors
    }
  }
  return fresh;
}

function computeDailySpend(
  config: DailySpendConfig,
  safe: NonNullable<Wallet["safe_to_spend"]>,
  piggybanks: Piggybank[],
  en: boolean,
  dailySnapshot: DailySpendSnapshot,
): ComputedDailySpend {
  const net = Math.max(0, safe.balance - safe.bills_total);
  const defaultDays = dailySnapshot.daysLeft;
  const defaultPerDay = dailySnapshot.perDay;

  if (config.mode === "save_pct") {
    const keepPct = Math.min(80, Math.max(0, Math.round(config.savePct)));
    const spendPct = 100 - keepPct;
    const days = Math.max(1, Math.round(config.horizonDays || 14));
    const spendable = Math.floor((net * spendPct) / 100);
    const perDay = Math.floor(spendable / days / 1000) * 1000;
    const savedTarget = Math.max(0, net - spendable);

    return {
      perDay,
      badge: en ? `Save ${keepPct}%` : `Giữ lại ${keepPct}%`,
      formula: en
        ? `${spendPct}% × (Available ${formatVND(safe.balance)} − bills ${formatVND(safe.bills_total)}) ÷ ${days} days.`
        : `${spendPct}% × (Ví khả dụng ${formatVND(safe.balance)} − hóa đơn ${formatVND(safe.bills_total)}) ÷ ${days} ngày.`,
      hiddenFormula: en
        ? `Spend ${spendPct}% of available balance over ${days} days (keep ${keepPct}%).`
        : `Chi ${spendPct}% số dư khả dụng trong ${days} ngày (giữ lại ${keepPct}%).`,
      note:
        keepPct > 0
          ? {
              tone: "ok",
              text: en
                ? `Goal: keep ${keepPct}% (~${formatVND(savedTarget)}) over ${days} days.`
                : `Mục tiêu giữ lại ${keepPct}% (~${formatVND(savedTarget)}) sau ${days} ngày.`,
            }
          : {
              tone: "warn",
              text: en
                ? "0% buffer set — keeping at least 10–20% is safer for unexpected expenses."
                : "Bạn đang đặt 0% dự phòng — nên giữ ít nhất 10–20% để tránh hụt ví khi có việc đột xuất.",
            },
    };
  }

  if (config.mode === "daily_cap") {
    const perDay = Math.max(0, Math.round(config.customDailyCap || 0));
    const days = Math.max(1, Math.round(config.horizonDays || defaultDays));
    const projectedSpend = perDay * days;
    const projectedLeft = net - projectedSpend;
    const daysLast = perDay > 0 ? Math.floor(net / perDay) : days;

    return {
      perDay,
      badge: en ? "Custom cap" : "Tự đặt mức tiêu",
      formula: en
        ? `Custom cap: ${formatVND(perDay)}/day × ${days} days = ${formatVND(projectedSpend)} (available after bills: ${formatVND(net)}).`
        : `Mức bạn tự đặt: ${formatVND(perDay)}/ngày × ${days} ngày = ${formatVND(projectedSpend)} (số dư sau hóa đơn: ${formatVND(net)}).`,
      hiddenFormula: en
        ? `Custom daily spend limit for the next ${days} days.`
        : `Mức tiêu bạn tự thiết lập cho ${days} ngày tới.`,
      note:
        perDay === 0
          ? {
              tone: "ok",
              text: en
                ? "No-spend mode — keeping 100% of your current balance."
                : "Chế độ không chi tiêu — giữ nguyên toàn bộ số dư hiện có.",
            }
          : projectedLeft >= 0
            ? {
                tone: "ok",
                text: en
                  ? `Safe! After ${days} days you will still have ~${formatVND(projectedLeft)} left.`
                  : `An toàn! Nếu giữ mức này trong ${days} ngày, bạn vẫn còn dư khoảng ${formatVND(projectedLeft)}.`,
              }
            : {
                tone: "warn",
                text: en
                  ? `Exceeds wallet capacity — current balance lasts ~${daysLast} days (short by ${formatVND(Math.abs(projectedLeft))}).`
                  : `Vượt khả năng ví — với số dư hiện tại, mức này chỉ đủ tiêu khoảng ${daysLast} ngày (thiếu ${formatVND(Math.abs(projectedLeft))} cho ${days} ngày).`,
              },
    };
  }

  if (config.mode === "goal_based") {
    const activePiggies = piggybanks.filter((p) => p.saved_amount < p.goal_amount);
    const chosen =
      activePiggies.find((p) => p.piggy_id === config.targetPiggyId) ??
      activePiggies[0];

    if (!chosen) {
      return {
        perDay: defaultPerDay,
        badge: en ? "By Goal" : "Theo mục tiêu",
        formula: en
          ? `80% × (Available ${formatVND(safe.balance)} − bills ${formatVND(safe.bills_total)}) ÷ ${defaultDays} days left this month (20% buffer).`
          : `80% × (Ví khả dụng ${formatVND(safe.balance)} − hóa đơn ${formatVND(safe.bills_total)}) ÷ ${defaultDays} ngày còn lại trong tháng (giữ lại 20% dự phòng).`,
        hiddenFormula: en
          ? `Over the ${defaultDays} days left this month (20% buffer).`
          : `Trong ${defaultDays} ngày còn lại của tháng này (giữ lại 20% dự phòng).`,
        note: {
          tone: "ok",
          text: en
            ? "No active piggy bank goals — using default formula."
            : "Chưa có mục tiêu heo đất nào đang cần tích lũy — đang dùng công thức mặc định.",
        },
      };
    }

    const goalDays = Math.max(1, Math.round(config.goalDays || 30));
    const remaining = Math.max(0, chosen.goal_amount - chosen.saved_amount);
    const needSavePerDay = Math.ceil(remaining / goalDays / 1000) * 1000;
    const basePerDay = Math.floor(net / defaultDays / 1000) * 1000;
    const perDay = Math.max(0, basePerDay - needSavePerDay);

    return {
      perDay,
      badge: `${en ? "Goal" : "Mục tiêu"}: ${chosen.goal_name}`,
      formula: en
        ? `Wallet/day (${formatVND(basePerDay)}) − save for "${chosen.goal_name}" (${formatVND(needSavePerDay)}/day = ${formatVND(remaining)} ÷ ${goalDays} days).`
        : `Ví/ngày (${formatVND(basePerDay)}) − để dành cho "${chosen.goal_name}" (${formatVND(needSavePerDay)}/ngày = ${formatVND(remaining)} ÷ ${goalDays} ngày).`,
      hiddenFormula: en
        ? `Automatically reserves daily savings for "${chosen.goal_name}" over ${goalDays} days.`
        : `Tự động trừ khoản cần để dành mỗi ngày cho "${chosen.goal_name}" trong ${goalDays} ngày.`,
      note:
        needSavePerDay >= basePerDay
          ? {
              tone: "warn",
              text: en
                ? `Saving ${formatVND(needSavePerDay)}/day is steep vs your current wallet (${formatVND(basePerDay)}/day). Try extending to ${Math.max(goalDays * 2, 60)} days.`
                : `Cần để dành ${formatVND(needSavePerDay)}/ngày hơi cao so với ví hiện tại (${formatVND(basePerDay)}/ngày). Hãy thử kéo dài thời hạn mục tiêu lên ${Math.max(goalDays * 2, 60)} ngày.`,
            }
          : {
              tone: "ok",
              text: en
                ? `Save ${formatVND(needSavePerDay)}/day to finish "${chosen.goal_name}" in ${goalDays} days safely.`
                : `Để dành ${formatVND(needSavePerDay)}/ngày, bạn sẽ hoàn thành "${chosen.goal_name}" sau ${goalDays} ngày mà vẫn chi tiêu an toàn.`,
            },
    };
  }

  return {
    perDay: defaultPerDay,
    badge: null,
    formula: en
      ? `80% × (Available ${formatVND(dailySnapshot.balance)} − bills ${formatVND(dailySnapshot.billsTotal)}) ÷ ${defaultDays} days left this month (locked for today, refreshes tomorrow).`
      : `80% × (Ví đầu ngày ${formatVND(dailySnapshot.balance)} − hóa đơn ${formatVND(dailySnapshot.billsTotal)}) ÷ ${defaultDays} ngày còn lại trong tháng (cố định trong ngày hôm nay, tự cập nhật vào ngày mai).`,
    hiddenFormula: en
      ? `Locked for today across ${defaultDays} days left this month (20% safety buffer).`
      : `Cố định cho hôm nay trong ${defaultDays} ngày còn lại của tháng (giữ lại 20% dự phòng).`,
  };
}

export function DailySpendCard({
  userId,
  safe,
  piggybanks,
  hidden,
  todaySpent = 0,
}: DailySpendCardProps) {
  const lang = useLanguage();
  const en = lang === "en";
  const [savedConfig, setSavedConfig] = useState<DailySpendConfig>(
    () => loadOverlay(userId).dailySpendConfig ?? DEFAULT_DAILY_SPEND_CONFIG,
  );
  const [draft, setDraft] = useState<DailySpendConfig>(savedConfig);
  const [open, setOpen] = useState(false);

  const [daysLeftInMonth, setDaysLeftInMonth] = useState<number>(() =>
    Math.max(safe.days, 14),
  );
  const [dailySnapshot, setDailySnapshot] = useState<DailySpendSnapshot>(() => ({
    date: "",
    perDay: safe.per_day,
    balance: safe.balance,
    billsTotal: safe.bills_total,
    daysLeft: Math.max(safe.days, 14),
  }));
  const [dismissedToday, setDismissedToday] = useState<boolean>(false);

  useEffect(() => {
    const timer = setTimeout(() => {
      const daysLeft = remainingDaysInCurrentMonth();
      setDaysLeftInMonth(daysLeft);
      setDailySnapshot(
        getOrCreateDailySnapshot(userId, safe.balance, safe.bills_total, daysLeft),
      );
      setDismissedToday(isAlertDismissedToday(userId));
    }, 0);
    return () => clearTimeout(timer);
  }, [userId, safe.balance, safe.bills_total]);
  const activeConfig = open ? draft : savedConfig;
  const activePiggies = useMemo(
    () => piggybanks.filter((p) => p.saved_amount < p.goal_amount),
    [piggybanks],
  );

  const computed = useMemo(
    () => computeDailySpend(activeConfig, safe, piggybanks, en, dailySnapshot),
    [activeConfig, safe, piggybanks, en, dailySnapshot],
  );

  function handleToggle() {
    if (!open) {
      setDraft(savedConfig);
      setOpen(true);
    } else {
      setDraft(savedConfig);
      setOpen(false);
    }
  }

  function handleSave() {
    const cleaned: DailySpendConfig = {
      ...draft,
      savePct: Math.min(80, Math.max(0, Math.round(draft.savePct || 0))),
      customDailyCap: Math.max(0, Math.round(draft.customDailyCap || 0)),
      horizonDays: Math.min(90, Math.max(1, Math.round(draft.horizonDays || 14))),
      goalDays: Math.min(365, Math.max(1, Math.round(draft.goalDays || 30))),
    };
    saveDailySpendConfig(userId, cleaned);
    setSavedConfig(cleaned);
    setDraft(cleaned);
    setOpen(false);
  }

  function handleResetDefault() {
    saveDailySpendConfig(userId, DEFAULT_DAILY_SPEND_CONFIG);
    setSavedConfig(DEFAULT_DAILY_SPEND_CONFIG);
    setDraft(DEFAULT_DAILY_SPEND_CONFIG);
    setOpen(false);
  }

  return (
    <section className="rounded-[16px] border border-hairline bg-white px-4 py-4 shadow-sm">
      <div className="flex items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <p className="text-[12px] text-muted">
            {en ? "Recommended daily spend limit" : "Nên tiêu tối đa mỗi ngày"}
          </p>
          {computed.badge ? (
            <span className="rounded-full bg-rose-tint px-2 py-0.5 text-[10px] font-semibold text-rose-deep">
              {computed.badge}
            </span>
          ) : null}
        </div>
        <button
          type="button"
          onClick={handleToggle}
          className="shrink-0 rounded-full border border-hairline bg-canvas px-2.5 py-1 text-[11px] font-semibold text-ink transition-colors hover:border-rose/40 hover:text-rose-deep"
        >
          {open ? (en ? "Close" : "Đóng") : en ? "⚙️ Customize" : "⚙️ Tùy chỉnh"}
        </button>
      </div>

      {hidden ? (
        <p className="mt-0.5 font-display text-[24px] font-bold text-ink tabular-nums">
          ••••••
        </p>
      ) : (
        <p className="mt-0.5 flex flex-wrap items-baseline gap-1 font-display tabular-nums">
          <span
            className={`text-[24px] font-bold ${
              todaySpent > 0 && todaySpent > computed.perDay
                ? "text-danger"
                : "text-ink"
            }`}
          >
            {formatVND(todaySpent)}
          </span>
          <span className="text-[14px] font-semibold text-muted">
            / {formatVND(computed.perDay)}
          </span>
        </p>
      )}

      {/* Warning when today's spending exceeds the daily limit (with a dismiss button for today only) */}
      {todaySpent > 0 && todaySpent > computed.perDay && !dismissedToday && !hidden ? (
        <div
          role="alert"
          className="mt-2 flex flex-col gap-1.5 rounded-[10px] border border-danger/35 bg-danger-bg px-2.5 py-2 text-[11px] leading-snug text-danger"
        >
          <p className="font-medium">
            🚨{" "}
            {en
              ? `You've spent ${formatVND(todaySpent)} today, exceeding today's limit of ${formatVND(computed.perDay)} (over by ${formatVND(todaySpent - computed.perDay)}).`
              : `Hôm nay bạn đã chi ${formatVND(todaySpent)}, vượt quá số tiền nên tiêu của ngày hôm nay (${formatVND(computed.perDay)}, vượt ${formatVND(todaySpent - computed.perDay)}).`}
          </p>
          <button
            type="button"
            onClick={() => {
              dismissAlertForToday(userId);
              setDismissedToday(true);
            }}
            className="self-end rounded-full border border-danger/35 bg-white px-2.5 py-0.5 text-[10.5px] font-semibold text-danger transition-opacity hover:opacity-85"
          >
            {en ? "Dismiss for today" : "Tắt cảnh báo hôm nay"}
          </button>
        </div>
      ) : null}

      {/* Only show notice when there is a risk warning; keep the UI clean when on track */}
      {computed.note?.tone === "warn" && !hidden ? (
        <p className="mt-2 rounded-[10px] border border-warning/40 bg-warning-soft px-2.5 py-1.5 text-[11px] leading-snug text-warning">
          ⚠️ {computed.note.text}
        </p>
      ) : null}

      {open ? (
        <div className="mt-3 border-t border-hairline pt-3">
          {/* Calculation formula is shown only when Customize is clicked */}
          <p className="mb-2.5 rounded-[10px] bg-canvas px-3 py-2 text-[11px] leading-relaxed text-muted">
            <span className="font-semibold text-ink">
              {en ? "Formula: " : "Công thức: "}
            </span>
            {hidden ? computed.hiddenFormula : computed.formula}
          </p>

          <p className="mb-2 text-[11px] font-semibold text-ink">
            {en ? "Choose daily limit formula" : "Chọn cách tính hạn mức mỗi ngày"}
          </p>
          <div className="grid grid-cols-2 gap-1.5">
            {MODE_OPTIONS.map((opt) => {
              const selected = draft.mode === opt.id;
              return (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() =>
                    setDraft((prev) => ({
                      ...prev,
                      mode: opt.id,
                      targetPiggyId:
                        opt.id === "goal_based" && !prev.targetPiggyId
                          ? activePiggies[0]?.piggy_id
                          : prev.targetPiggyId,
                    }))
                  }
                  className={
                    selected
                      ? "rounded-[10px] border border-rose bg-rose-tint px-2.5 py-2 text-left text-[11px] font-bold text-rose-deep"
                      : "rounded-[10px] border border-hairline bg-canvas px-2.5 py-2 text-left text-[11px] font-medium text-ink hover:border-rose/40"
                  }
                >
                  {en ? opt.labelEn : opt.label}
                </button>
              );
            })}
          </div>

          {/* Mode-specific controls */}
          {draft.mode === "default" ? (
            <p className="mt-2.5 rounded-[10px] bg-canvas px-3 py-2 text-[11px] leading-relaxed text-muted">
              {t("Công thức mặc định giữ lại", "The default formula keeps")} <strong>20%</strong>{" "}
              {t(
                `số dư khả dụng (sau khi trừ hóa đơn sắp đến hạn) làm quỹ dự phòng và chia đều 80% còn lại cho ${daysLeftInMonth} ngày còn lại từ hôm nay đến hết tháng này.`,
                `of your available balance (after upcoming bills) as a buffer and spreads the other 80% over the ${daysLeftInMonth} days left until the end of this month.`,
              )}
            </p>
          ) : null}

          {draft.mode === "save_pct" ? (
            <div className="mt-2.5 flex flex-col gap-2.5 rounded-[10px] bg-canvas p-3">
              <div>
                <div className="flex items-center justify-between text-[11px]">
                  <span className="font-semibold text-ink">
                    {t("Tỷ lệ muốn giữ lại (tiết kiệm)", "Share to keep (savings)")}
                  </span>
                  <span className="font-bold text-rose-deep tabular-nums">
                    {draft.savePct}%
                  </span>
                </div>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {SAVE_PCT_PRESETS.map((pct) => (
                    <button
                      key={pct}
                      type="button"
                      onClick={() => setDraft((prev) => ({ ...prev, savePct: pct }))}
                      className={
                        draft.savePct === pct
                          ? "rounded-full bg-rose px-2.5 py-1 text-[11px] font-bold text-white"
                          : "rounded-full border border-hairline bg-white px-2.5 py-1 text-[11px] font-medium text-ink"
                      }
                    >
                      {pct}%
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <p className="text-[11px] font-semibold text-ink">
                  {t("Chia đều cho số ngày", "Spread over days")}
                </p>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {HORIZON_PRESETS.map((d) => (
                    <button
                      key={d}
                      type="button"
                      onClick={() => setDraft((prev) => ({ ...prev, horizonDays: d }))}
                      className={
                        draft.horizonDays === d
                          ? "rounded-full bg-rose px-2.5 py-1 text-[11px] font-bold text-white"
                          : "rounded-full border border-hairline bg-white px-2.5 py-1 text-[11px] font-medium text-ink"
                      }
                    >
                      {d} ngày
                    </button>
                  ))}
                </div>
              </div>
            </div>
          ) : null}

          {draft.mode === "daily_cap" ? (
            <div className="mt-2.5 flex flex-col gap-2.5 rounded-[10px] bg-canvas p-3">
              <div>
                <label className="block text-[11px] font-semibold text-ink">
                  {t("Mức bạn muốn tiêu mỗi ngày (đ)", "Your daily spending cap (đ)")}
                </label>
                <input
                  type="number"
                  min={0}
                  step={10000}
                  value={draft.customDailyCap}
                  onChange={(e) =>
                    setDraft((prev) => ({
                      ...prev,
                      customDailyCap: Math.max(0, Number(e.target.value) || 0),
                    }))
                  }
                  className="mt-1 w-full rounded-[10px] border border-hairline bg-white px-3 py-2 text-[13px] font-semibold text-ink tabular-nums outline-none focus:border-rose"
                />
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {DAILY_CAP_PRESETS.map((amt) => (
                    <button
                      key={amt}
                      type="button"
                      onClick={() =>
                        setDraft((prev) => ({ ...prev, customDailyCap: amt }))
                      }
                      className={
                        draft.customDailyCap === amt
                          ? "rounded-full bg-rose px-2.5 py-1 text-[11px] font-bold text-white"
                          : "rounded-full border border-hairline bg-white px-2.5 py-1 text-[11px] font-medium text-ink"
                      }
                    >
                      {amt / 1000}k
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <p className="text-[11px] font-semibold text-ink">
                  {t("Kiểm tra an toàn trong", "Safety check over")}
                </p>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {HORIZON_PRESETS.map((d) => (
                    <button
                      key={d}
                      type="button"
                      onClick={() => setDraft((prev) => ({ ...prev, horizonDays: d }))}
                      className={
                        draft.horizonDays === d
                          ? "rounded-full bg-rose px-2.5 py-1 text-[11px] font-bold text-white"
                          : "rounded-full border border-hairline bg-white px-2.5 py-1 text-[11px] font-medium text-ink"
                      }
                    >
                      {d} ngày
                    </button>
                  ))}
                </div>
              </div>
            </div>
          ) : null}

          {draft.mode === "goal_based" ? (
            <div className="mt-2.5 flex flex-col gap-2.5 rounded-[10px] bg-canvas p-3">
              {activePiggies.length === 0 ? (
                <div className="text-[11px] text-muted">
                  <p>{t("Bạn chưa có mục tiêu heo đất nào đang tích lũy.", "You have no piggy bank goal in progress.")}</p>
                  <Link
                    href="/goal"
                    className="mt-1 inline-block font-semibold text-rose-deep underline"
                  >
                    {t("Tạo mục tiêu heo đất ngay →", "Create a piggy bank goal →")}
                  </Link>
                </div>
              ) : (
                <>
                  <div>
                    <label className="block text-[11px] font-semibold text-ink">
                      {t("Ưu tiên mục tiêu heo đất", "Prioritize a piggy bank goal")}
                    </label>
                    <select
                      value={draft.targetPiggyId ?? activePiggies[0]?.piggy_id ?? ""}
                      onChange={(e) =>
                        setDraft((prev) => ({
                          ...prev,
                          targetPiggyId: e.target.value,
                        }))
                      }
                      className="mt-1 w-full rounded-[10px] border border-hairline bg-white px-3 py-2 text-[12px] font-semibold text-ink outline-none focus:border-rose"
                    >
                      {activePiggies.map((p) => {
                        const remain = Math.max(0, p.goal_amount - p.saved_amount);
                        return (
                          <option key={p.piggy_id} value={p.piggy_id}>
                            {serverText(p.goal_name)} ({t("còn thiếu", "missing")} {formatVND(remain)})
                          </option>
                        );
                      })}
                    </select>
                  </div>

                  <div>
                    <p className="text-[11px] font-semibold text-ink">
                      {t("Muốn hoàn thành trong", "Finish within")}
                    </p>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {GOAL_DAYS_PRESETS.map((d) => (
                        <button
                          key={d}
                          type="button"
                          onClick={() =>
                            setDraft((prev) => ({ ...prev, goalDays: d }))
                          }
                          className={
                            draft.goalDays === d
                              ? "rounded-full bg-rose px-2.5 py-1 text-[11px] font-bold text-white"
                              : "rounded-full border border-hairline bg-white px-2.5 py-1 text-[11px] font-medium text-ink"
                          }
                        >
                          {d} ngày
                        </button>
                      ))}
                    </div>
                  </div>
                </>
              )}
            </div>
          ) : null}

          <div className="mt-3 flex items-center justify-between gap-2">
            <button
              type="button"
              onClick={handleResetDefault}
              className="rounded-[10px] px-2.5 py-2 text-[11px] font-semibold text-muted hover:text-ink"
            >
              {en ? "Reset default" : "Về mặc định"}
            </button>
            <button
              type="button"
              onClick={handleSave}
              className="rounded-[12px] bg-rose px-4 py-2 text-[12px] font-bold text-white shadow-sm transition-transform active:scale-[0.98]"
            >
              {en ? "Save" : "Lưu cài đặt"}
            </button>
          </div>
        </div>
      ) : null}
    </section>
  );
}
