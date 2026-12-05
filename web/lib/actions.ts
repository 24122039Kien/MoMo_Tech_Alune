"use client";

import type { Category, Piggybank, Transaction, Wallet } from "@/lib/types";

import { t } from "@/lib/i18n";
import { serverText } from "@/lib/serverText";
export type BillItem = Wallet["upcoming_bills"][number];

export interface SimulatedInstallment {
  id: string;
  title: string;
  monthlyPayment: number;
  months: number;
  totalCost: number;
  createdAt: string;
}

export interface SimulatedTransfer {
  id: string;
  recipientName: string;
  recipientAccount: string;
  amount: number;
  note: string;
  level: "B" | "C";
  createdAt: string;
}

export interface SimulatedTopupEvent {
  id: string;
  piggyId: string;
  piggyName: string;
  amount: number;
  createdAt: string;
}

export interface TransactionEdit {
  counterparty: string;
  amount: number;
  category: Category;
  note: string;
}

export type ReminderRepeat = "once" | "daily" | "weekly" | "monthly";

export interface ReminderItem {
  id: string;
  title: string;
  schedule: string;
  time?: string; // "HH:mm"
  repeatType?: ReminderRepeat;
  weekdays?: number[]; // 0 = Sun, 1 = Mon ... 6 = Sat
  monthDays?: number[]; // 1..31
  onceDate?: string; // YYYY-MM-DD
  enabled: boolean;
}

export interface AppNotification {
  id: string;
  title: string;
  detail: string;
  tone: "info" | "warning" | "danger" | "success";
  createdAt: string;
  read: boolean;
}

export type SubscriptionCycle = "monthly" | "yearly";
export type SubscriptionStatus = "active" | "paused" | "cancelled";

export type DailySpendMode = "default" | "save_pct" | "daily_cap" | "goal_based";

export interface DailySpendConfig {
  mode: DailySpendMode;
  savePct: number;
  customDailyCap: number;
  horizonDays: number;
  targetPiggyId?: string;
  goalDays: number;
}

export const DEFAULT_DAILY_SPEND_CONFIG: DailySpendConfig = {
  mode: "default",
  savePct: 20,
  customDailyCap: 100_000,
  horizonDays: 14,
  goalDays: 30,
};

export interface SubscriptionItem {
  id: string;
  name: string;
  amount: number;
  cycle: SubscriptionCycle;
  nextBillingDate: string; // YYYY-MM-DD
  category: string;
  status: SubscriptionStatus;
  autoDetected?: boolean;
  note?: string;
}

export interface SessionOverlay {
  extraPiggies: Piggybank[];
  piggyTopups: Record<string, number>;
  piggyWithdrawals: Record<string, number>;
  piggyEdits: Record<string, { goal_name: string; goal_amount: number }>;
  completedPiggies: string[];
  deletedPiggyIds: string[];
  topupEvents: SimulatedTopupEvent[];
  withdrawEvents: SimulatedTopupEvent[];
  installments: SimulatedInstallment[];
  transfers: SimulatedTransfer[];
  manualTransactions: Transaction[];
  txEdits: Record<string, TransactionEdit>;
  deletedTxIds: string[];
  paidBillIds: string[];
  reminders: ReminderItem[];
  notifications: AppNotification[];
  triggeredReminderKeys: string[];
  subscriptions: SubscriptionItem[];
  dismissedSubKeys: string[];
  dailySpendConfig?: DailySpendConfig;
}

const DEFAULT_REMINDERS: ReminderItem[] = [
  {
    id: "rem_piggy_weekly",
    title: "Nạp heo đất hàng tuần",
    schedule: "Chủ nhật · 20:00",
    time: "20:00",
    enabled: true,
  },
  {
    id: "rem_bill_monthly",
    title: "Kiểm tra hóa đơn điện nước & nhà mạng",
    schedule: "Hàng ngày · 09:00",
    time: "09:00",
    enabled: true,
  },
];

const DEFAULT_SUBSCRIPTIONS: SubscriptionItem[] = [
  {
    id: "sub_spotify_student",
    name: "Spotify Student",
    amount: 29_500,
    cycle: "monthly",
    nextBillingDate: "2026-12-03",
    category: "Giải trí",
    status: "active",
    note: "Gói sinh viên ưu đãi",
  },
  {
    id: "sub_viettel_4g",
    name: "Gói cước 4G Viettel",
    amount: 90_000,
    cycle: "monthly",
    nextBillingDate: "2026-12-05",
    category: "Viễn thông",
    status: "active",
    note: "Tự động gia hạn mỗi 30 ngày",
  },
  {
    id: "sub_icloud_50gb",
    name: "iCloud+ 50GB",
    amount: 19_000,
    cycle: "monthly",
    nextBillingDate: "2026-12-14",
    category: "Lưu trữ",
    status: "active",
  },
];

const EMPTY_OVERLAY: SessionOverlay = {
  extraPiggies: [],
  piggyTopups: {},
  piggyWithdrawals: {},
  piggyEdits: {},
  completedPiggies: [],
  deletedPiggyIds: [],
  topupEvents: [],
  withdrawEvents: [],
  installments: [],
  transfers: [],
  manualTransactions: [],
  txEdits: {},
  deletedTxIds: [],
  paidBillIds: [],
  reminders: DEFAULT_REMINDERS,
  notifications: [],
  triggeredReminderKeys: [],
  subscriptions: DEFAULT_SUBSCRIPTIONS,
  dismissedSubKeys: [],
};

function keyOf(userId: string): string {
  return `alune.overlay.${userId}`;
}

export function loadOverlay(userId: string): SessionOverlay {
  if (typeof window === "undefined") return EMPTY_OVERLAY;
  try {
    const raw = window.localStorage.getItem(keyOf(userId));
    if (!raw) return EMPTY_OVERLAY;
    const parsed = JSON.parse(raw) as Partial<SessionOverlay>;
    return {
      extraPiggies: parsed.extraPiggies ?? [],
      piggyTopups: parsed.piggyTopups ?? {},
      piggyWithdrawals: parsed.piggyWithdrawals ?? {},
      piggyEdits: parsed.piggyEdits ?? {},
      completedPiggies: parsed.completedPiggies ?? [],
      deletedPiggyIds: parsed.deletedPiggyIds ?? [],
      topupEvents: parsed.topupEvents ?? [],
      withdrawEvents: parsed.withdrawEvents ?? [],
      installments: parsed.installments ?? [],
      transfers: parsed.transfers ?? [],
      manualTransactions: parsed.manualTransactions ?? [],
      txEdits: parsed.txEdits ?? {},
      deletedTxIds: parsed.deletedTxIds ?? [],
      paidBillIds: parsed.paidBillIds ?? [],
      reminders: parsed.reminders ?? DEFAULT_REMINDERS,
      notifications: parsed.notifications ?? [],
      triggeredReminderKeys: parsed.triggeredReminderKeys ?? [],
      subscriptions: parsed.subscriptions ?? DEFAULT_SUBSCRIPTIONS,
      dismissedSubKeys: parsed.dismissedSubKeys ?? [],
      dailySpendConfig: parsed.dailySpendConfig,
    };
  } catch {
    return EMPTY_OVERLAY;
  }
}

export function saveOverlay(userId: string, overlay: SessionOverlay): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(keyOf(userId), JSON.stringify(overlay));
  } catch {
    // ignore storage errors
  }
}

export const NOTIFY_EVENT = "alune:notify";

function emitNotify(latest?: AppNotification): void {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new CustomEvent(NOTIFY_EVENT, { detail: latest ?? null }));
}

export function pushNotification(
  userId: string,
  item: Omit<AppNotification, "id" | "createdAt" | "read">,
): AppNotification {
  const overlay = loadOverlay(userId);
  const created: AppNotification = {
    ...item,
    id: `ntf_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`,
    createdAt: new Date().toISOString(),
    read: false,
  };
  saveOverlay(userId, {
    ...overlay,
    notifications: [created, ...overlay.notifications].slice(0, 40),
  });
  emitNotify(created);
  return created;
}

export function markNotificationRead(userId: string, id: string): void {
  const overlay = loadOverlay(userId);
  saveOverlay(userId, {
    ...overlay,
    notifications: overlay.notifications.map((n) =>
      n.id === id ? { ...n, read: true } : n,
    ),
  });
  emitNotify();
}

export function markAllNotificationsRead(userId: string): void {
  const overlay = loadOverlay(userId);
  saveOverlay(userId, {
    ...overlay,
    notifications: overlay.notifications.map((n) => ({ ...n, read: true })),
  });
  emitNotify();
}

export function clearNotifications(userId: string): void {
  const overlay = loadOverlay(userId);
  saveOverlay(userId, {
    ...overlay,
    notifications: [],
  });
  emitNotify();
}

/** Check if any enabled reminders match the current time (HH:mm). */
export function checkDueReminders(userId: string): AppNotification | null {
  const overlay = loadOverlay(userId);
  const now = new Date();
  const hh = String(now.getHours()).padStart(2, "0");
  const mm = String(now.getMinutes()).padStart(2, "0");
  const hhmm = `${hh}:${mm}`;
  const dayKey = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;

  let fired: AppNotification | null = null;
  let updatedKeys = overlay.triggeredReminderKeys;
  let changed = false;

  for (const rem of overlay.reminders) {
    if (!rem.enabled) continue;
    const matchTime =
      rem.time === hhmm || (!rem.time && rem.schedule.includes(hhmm));
    if (!matchTime) continue;

    // Also check exact date / day of week if detailed schedule is configured
    if (rem.repeatType === "weekly" && rem.weekdays && rem.weekdays.length > 0) {
      if (!rem.weekdays.includes(now.getDay())) continue;
    } else if (
      rem.repeatType === "monthly" &&
      rem.monthDays &&
      rem.monthDays.length > 0
    ) {
      if (!rem.monthDays.includes(now.getDate())) continue;
    } else if (rem.repeatType === "once" && rem.onceDate) {
      if (rem.onceDate !== dayKey) continue;
    }

    const triggerKey = `${rem.id}@${dayKey}_${hhmm}`;
    if (updatedKeys.includes(triggerKey)) continue;

    updatedKeys = [triggerKey, ...updatedKeys].slice(0, 60);
    changed = true;
    fired = {
      id: `ntf_rem_${Date.now().toString(36)}`,
      title: t(`🔔 Đến giờ nhắc: ${rem.title}`, `🔔 Reminder: ${serverText(rem.title)}`),
      detail: t(
        `Lịch nhắc "${rem.title}" (${rem.schedule}) đã đến giờ lúc ${hhmm}. Hãy kiểm tra và thực hiện ngay nhé!`,
        `"${serverText(rem.title)}" (${serverText(rem.schedule)}) is due at ${hhmm}. Take a look now!`,
      ),
      tone: "warning",
      createdAt: now.toISOString(),
      read: false,
    };
  }

  if (changed && fired) {
    saveOverlay(userId, {
      ...overlay,
      triggeredReminderKeys: updatedKeys,
      notifications: [fired, ...overlay.notifications].slice(0, 40),
    });
    emitNotify(fired);
  }
  return fired;
}

export function resetOverlay(userId: string): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(keyOf(userId));
    window.localStorage.removeItem(`alune.daily_spend_snapshot.${userId}`);
    window.localStorage.removeItem(`alune.daily_spend_alert_dismissed.${userId}`);
  } catch {
    // ignore
  }
  emitNotify();
}

export function addSimulatedPiggy(
  userId: string,
  goalName: string,
  goalAmount: number,
  initialSaved = 0,
): Piggybank {
  const overlay = loadOverlay(userId);
  const created: Piggybank = {
    piggy_id: `pg_sim_${Date.now().toString(36)}`,
    goal_name: goalName,
    goal_amount: Math.max(10_000, Math.round(goalAmount)),
    saved_amount: Math.max(0, Math.round(initialSaved)),
  };
  saveOverlay(userId, {
    ...overlay,
    extraPiggies: [created, ...overlay.extraPiggies],
  });
  return created;
}

export function removeSimulatedPiggy(userId: string, piggyId: string): void {
  const overlay = loadOverlay(userId);
  const removedTopup = overlay.piggyTopups[piggyId] ?? 0;
  const nextTopups = { ...overlay.piggyTopups };
  if (removedTopup) delete nextTopups[piggyId];

  saveOverlay(userId, {
    ...overlay,
    extraPiggies: overlay.extraPiggies.filter((p) => p.piggy_id !== piggyId),
    piggyTopups: nextTopups,
    topupEvents: overlay.topupEvents.filter((e) => e.piggyId !== piggyId),
  });
}

export function topupPiggy(
  userId: string,
  piggyId: string,
  delta: number,
  piggyName = "Heo đất",
): string | null {
  const overlay = loadOverlay(userId);
  const current = overlay.piggyTopups[piggyId] ?? 0;
  let nextEvents = overlay.topupEvents;
  let createdId: string | null = null;

  if (delta > 0) {
    createdId = `top_${Date.now().toString(36)}`;
    nextEvents = [
      {
        id: createdId,
        piggyId,
        piggyName,
        amount: delta,
        createdAt: new Date().toISOString(),
      },
      ...overlay.topupEvents,
    ];
  } else if (delta < 0) {
    const idx = overlay.topupEvents.findIndex(
      (e) => e.piggyId === piggyId && e.amount === Math.abs(delta),
    );
    if (idx !== -1) {
      nextEvents = [
        ...overlay.topupEvents.slice(0, idx),
        ...overlay.topupEvents.slice(idx + 1),
      ];
    }
  }

  saveOverlay(userId, {
    ...overlay,
    piggyTopups: {
      ...overlay.piggyTopups,
      [piggyId]: Math.max(0, current + delta),
    },
    topupEvents: nextEvents,
  });
  if (delta > 0) {
    pushNotification(userId, {
      title: t(`🐷 Nạp heo đất −${delta.toLocaleString("vi-VN")}đ`, `🐷 Piggy bank deposit −${delta.toLocaleString("vi-VN")}đ`),
      detail: t(
        `Bạn vừa nạp ${delta.toLocaleString("vi-VN")}đ vào heo đất "${piggyName}" từ số dư ví.`,
        `You moved ${delta.toLocaleString("vi-VN")}đ from your wallet into "${serverText(piggyName)}".`,
      ),
      tone: "info",
    });
  }
  return createdId;
}

export function updateSimulatedPiggy(
  userId: string,
  piggyId: string,
  goalName: string,
  goalAmount: number,
): void {
  const overlay = loadOverlay(userId);
  const cleanName = goalName.trim();
  const cleanAmount = Math.max(10_000, Math.round(goalAmount));
  if (!cleanName) return;

  const nextExtras = overlay.extraPiggies.map((p) =>
    p.piggy_id === piggyId
      ? { ...p, goal_name: cleanName, goal_amount: cleanAmount }
      : p,
  );
  saveOverlay(userId, {
    ...overlay,
    extraPiggies: nextExtras,
    piggyEdits: {
      ...overlay.piggyEdits,
      [piggyId]: { goal_name: cleanName, goal_amount: cleanAmount },
    },
  });
}

export function completePiggy(userId: string, piggyId: string): void {
  const overlay = loadOverlay(userId);
  if (overlay.completedPiggies.includes(piggyId)) return;
  saveOverlay(userId, {
    ...overlay,
    completedPiggies: [...overlay.completedPiggies, piggyId],
  });
}

export function recordInstallment(
  userId: string,
  item: Omit<SimulatedInstallment, "id" | "createdAt">,
): SimulatedInstallment {
  const overlay = loadOverlay(userId);
  const created: SimulatedInstallment = {
    ...item,
    id: `ins_${Date.now().toString(36)}`,
    createdAt: new Date().toISOString(),
  };
  saveOverlay(userId, {
    ...overlay,
    installments: [created, ...overlay.installments],
  });
  return created;
}

export function recordTransfer(
  userId: string,
  tx: Omit<SimulatedTransfer, "id" | "createdAt">,
): SimulatedTransfer {
  const overlay = loadOverlay(userId);
  const created: SimulatedTransfer = {
    ...tx,
    id: `tr_${Date.now().toString(36)}`,
    createdAt: new Date().toISOString(),
  };
  saveOverlay(userId, {
    ...overlay,
    transfers: [created, ...overlay.transfers],
  });
  pushNotification(userId, {
    title: t(`💸 Biến động số dư −${tx.amount.toLocaleString("vi-VN")}đ`, `💸 Balance change −${tx.amount.toLocaleString("vi-VN")}đ`),
    detail: t(
      `Đã chuyển ${tx.amount.toLocaleString("vi-VN")}đ tới ${tx.recipientName} (STK: ${tx.recipientAccount})${tx.note ? ` · Nội dung: ${tx.note}` : ""}.`,
      `Sent ${tx.amount.toLocaleString("vi-VN")}đ to ${tx.recipientName} (account ${tx.recipientAccount})${tx.note ? ` · Note: ${tx.note}` : ""}.`,
    ),
    tone: "warning",
  });
  return created;
}

export function addManualTransaction(
  userId: string,
  tx: Omit<Transaction, "tx_id">,
): Transaction {
  const overlay = loadOverlay(userId);
  const created: Transaction = {
    ...tx,
    tx_id: `tx_manual_${Date.now().toString(36)}`,
  };
  saveOverlay(userId, {
    ...overlay,
    manualTransactions: [created, ...overlay.manualTransactions],
  });
  const abs = Math.abs(tx.amount).toLocaleString("vi-VN");
  if (tx.amount < 0) {
    pushNotification(userId, {
      title: t(`💳 Chi tiêu mới −${abs}đ`, `💳 New expense −${abs}đ`),
      detail: t(
        `Khoản chi "${tx.counterparty}" trị giá ${abs}đ đã được trừ vào số dư ví${tx.note ? ` (${tx.note})` : ""}.`,
        `"${tx.counterparty}" ${abs}đ was taken from your wallet${tx.note ? ` (${tx.note})` : ""}.`,
      ),
      tone: "warning",
    });
  } else {
    pushNotification(userId, {
      title: t(`💰 Tiền vào ví +${abs}đ`, `💰 Money in +${abs}đ`),
      detail: t(`Đã ghi nhận khoản thu "${tx.counterparty}" trị giá ${abs}đ vào số dư ví.`, `Income "${tx.counterparty}" ${abs}đ added to your wallet.`),
      tone: "success",
    });
  }
  return created;
}

export function editTransaction(
  userId: string,
  txId: string,
  patch: TransactionEdit,
): void {
  const overlay = loadOverlay(userId);
  const nextManual = overlay.manualTransactions.map((t) =>
    t.tx_id === txId ? { ...t, ...patch } : t,
  );
  saveOverlay(userId, {
    ...overlay,
    manualTransactions: nextManual,
    txEdits: {
      ...overlay.txEdits,
      [txId]: patch,
    },
  });
}

export function deleteTransaction(userId: string, txId: string): void {
  const overlay = loadOverlay(userId);
  const nextEdits = { ...overlay.txEdits };
  delete nextEdits[txId];

  const isManual = overlay.manualTransactions.some((t) => t.tx_id === txId);
  if (isManual) {
    saveOverlay(userId, {
      ...overlay,
      txEdits: nextEdits,
      manualTransactions: overlay.manualTransactions.filter(
        (t) => t.tx_id !== txId,
      ),
    });
    return;
  }
  if (!overlay.deletedTxIds.includes(txId)) {
    saveOverlay(userId, {
      ...overlay,
      txEdits: nextEdits,
      deletedTxIds: [...overlay.deletedTxIds, txId],
    });
  }
}

export function payBill(
  userId: string,
  bill: BillItem,
  todayIso: string,
): void {
  const overlay = loadOverlay(userId);
  if (overlay.paidBillIds.includes(bill.bill_id)) return;
  const cat: Category = bill.biller.toLowerCase().includes("mạng")
    ? "bill_phone"
    : "bill_utility";
  const tx: Transaction = {
    tx_id: `tx_bill_${bill.bill_id}_${Date.now().toString(36)}`,
    ts: `${todayIso}T11:00:00+07:00`,
    amount: -Math.abs(bill.amount),
    category: cat,
    counterparty: bill.biller,
    counterparty_type: "biller",
    note: "Thanh toán hóa đơn đúng hạn (mô phỏng)",
  };
  saveOverlay(userId, {
    ...overlay,
    paidBillIds: [...overlay.paidBillIds, bill.bill_id],
    manualTransactions: [tx, ...overlay.manualTransactions],
  });
  pushNotification(userId, {
    title: t(`🧾 Đã trả hóa đơn −${Math.abs(bill.amount).toLocaleString("vi-VN")}đ`, `🧾 Bill paid −${Math.abs(bill.amount).toLocaleString("vi-VN")}đ`),
    detail: t(
      `Hóa đơn "${bill.biller}" (${Math.abs(bill.amount).toLocaleString("vi-VN")}đ) đã được thanh toán đúng hạn từ ví.`,
      `"${serverText(bill.biller)}" (${Math.abs(bill.amount).toLocaleString("vi-VN")}đ) was paid on time from your wallet.`,
    ),
    tone: "success",
  });
}

// ---------- Reminders ----------

export function addReminder(
  userId: string,
  title: string,
  schedule: string,
  opts?: {
    time?: string;
    repeatType?: ReminderRepeat;
    weekdays?: number[];
    monthDays?: number[];
    onceDate?: string;
  },
): ReminderItem {
  const overlay = loadOverlay(userId);
  const cleanTime = opts?.time?.trim() || undefined;
  const created: ReminderItem = {
    id: `rem_${Date.now().toString(36)}`,
    title: title.trim(),
    schedule:
      schedule.trim() ||
      (cleanTime ? `Hàng ngày · ${cleanTime}` : "Hàng ngày · 20:00"),
    time: cleanTime,
    repeatType: opts?.repeatType ?? "daily",
    weekdays: opts?.weekdays,
    monthDays: opts?.monthDays,
    onceDate: opts?.onceDate,
    enabled: true,
  };
  saveOverlay(userId, {
    ...overlay,
    reminders: [created, ...overlay.reminders],
  });
  return created;
}

export function toggleReminder(userId: string, id: string): void {
  const overlay = loadOverlay(userId);
  saveOverlay(userId, {
    ...overlay,
    reminders: overlay.reminders.map((r) =>
      r.id === id ? { ...r, enabled: !r.enabled } : r,
    ),
  });
}

export function deleteReminder(userId: string, id: string): void {
  const overlay = loadOverlay(userId);
  saveOverlay(userId, {
    ...overlay,
    reminders: overlay.reminders.filter((r) => r.id !== id),
  });
}

/** Apply simulated action overlay (piggy top-ups, transfers, manual income/expenses) to wallet balance & piggy banks. */
export function applyOverlayToWallet(userId: string, base: Wallet): Wallet {
  const overlay = loadOverlay(userId);
  const totalTopups = Object.values(overlay.piggyTopups).reduce(
    (s, v) => s + v,
    0,
  );
  const totalWithdrawals = Object.values(overlay.piggyWithdrawals).reduce(
    (s, v) => s + v,
    0,
  );
  const totalTransfers = overlay.transfers.reduce((s, t) => s + t.amount, 0);
  const manualDelta = overlay.manualTransactions.reduce(
    (s, t) => s + t.amount,
    0,
  );

  const deletedPiggies = new Set(overlay.deletedPiggyIds);
  const mergedPiggies = [...overlay.extraPiggies, ...base.piggybanks]
    .map((p) => {
      const edited = overlay.piggyEdits[p.piggy_id];
      const withdrawn = overlay.piggyWithdrawals[p.piggy_id] ?? 0;
      return {
        ...p,
        goal_name: edited ? edited.goal_name : p.goal_name,
        goal_amount: edited ? edited.goal_amount : p.goal_amount,
        saved_amount: Math.max(
          0,
          p.saved_amount + (overlay.piggyTopups[p.piggy_id] ?? 0) - withdrawn,
        ),
      };
    })
    .filter((p) => !deletedPiggies.has(p.piggy_id) || p.saved_amount > 0);

  const paidBills = new Set(overlay.paidBillIds);

  return {
    ...base,
    balance: Math.max(
      0,
      base.balance + manualDelta + totalWithdrawals - totalTopups - totalTransfers,
    ),
    piggybanks: mergedPiggies,
    upcoming_bills: base.upcoming_bills.filter((b) => !paidBills.has(b.bill_id)),
  };
}

/**
 * The server wallet already includes all transfers, records, and piggy deposits/withdrawals. All real
 * piggy money lives in the server's piggy bank; browser-created piggies only partition that amount by goal.
 */
export function applyLocalPiggies(userId: string, server: Wallet): Wallet {
  const overlay = loadOverlay(userId);
  const extraSaved = (id: string) =>
    Math.max(0, (overlay.piggyTopups[id] ?? 0) - (overlay.piggyWithdrawals[id] ?? 0));
  const movedOut = overlay.extraPiggies.reduce((s, p) => s + extraSaved(p.piggy_id), 0);
  const deletedPiggies = new Set(overlay.deletedPiggyIds);
  const piggybanks = [
    ...overlay.extraPiggies.map((p) => ({
      ...p,
      saved_amount: p.saved_amount + extraSaved(p.piggy_id),
    })),
    ...server.piggybanks.map((p) => ({
      ...p,
      saved_amount: Math.max(0, p.saved_amount - movedOut),
    })),
  ]
    // Re-show a deleted piggy if it received funds again (e.g., deposited via AI Chat) so money isn't hidden
    .filter((p) => !deletedPiggies.has(p.piggy_id) || p.saved_amount > 0)
    .map((p) => ({ ...p, ...overlay.piggyEdits[p.piggy_id] }));

  return { ...server, balance: Math.max(0, server.balance), piggybanks };
}

export function withdrawPiggy(
  userId: string,
  piggyId: string,
  amount: number,
  piggyName: string,
): void {
  const clean = Math.round(amount);
  if (!Number.isFinite(clean) || clean <= 0) return;
  const overlay = loadOverlay(userId);
  const prev = overlay.piggyWithdrawals[piggyId] ?? 0;
  overlay.piggyWithdrawals = {
    ...overlay.piggyWithdrawals,
    [piggyId]: prev + clean,
  };
  overlay.withdrawEvents = [
    {
      id: `wd_${Date.now().toString(36)}`,
      piggyId,
      piggyName,
      amount: clean,
      createdAt: new Date().toISOString(),
    },
    ...overlay.withdrawEvents,
  ];
  saveOverlay(userId, overlay);
  pushNotification(userId, {
    title: t(`🐷 Đã rút +${clean.toLocaleString("vi-VN")}đ từ heo đất`, `🐷 Piggy bank withdrawal +${clean.toLocaleString("vi-VN")}đ`),
    detail: t(`Đã chuyển ${clean.toLocaleString("vi-VN")}đ từ heo đất "${piggyName}" về số dư ví khả dụng.`, `Moved ${clean.toLocaleString("vi-VN")}đ from "${serverText(piggyName)}" to your wallet.`),
    tone: "info",
  });
}

export function deletePiggyGoal(userId: string, piggyId: string): void {
  const overlay = loadOverlay(userId);
  const deleted = new Set(overlay.deletedPiggyIds);
  deleted.add(piggyId);
  saveOverlay(userId, {
    ...overlay,
    extraPiggies: overlay.extraPiggies.filter((p) => p.piggy_id !== piggyId),
    deletedPiggyIds: Array.from(deleted),
  });
}

export function saveDailySpendConfig(
  userId: string,
  config: DailySpendConfig,
): void {
  const overlay = loadOverlay(userId);
  saveOverlay(userId, {
    ...overlay,
    dailySpendConfig: config,
  });
}

/** Insert new transactions, apply edits, and filter out deleted transactions. */
export function applyOverlayToTransactions(
  userId: string,
  base: Transaction[],
  todayIso: string,
): Transaction[] {
  const overlay = loadOverlay(userId);
  const extra: Transaction[] = [...overlay.manualTransactions];

  for (const tr of overlay.transfers) {
    extra.push({
      tx_id: tr.id,
      ts: `${todayIso}T10:00:00+07:00`,
      amount: -tr.amount,
      category: "p2p_out",
      counterparty: tr.recipientName,
      counterparty_type: "p2p",
      note: tr.note || `Chuyển khoản (Mức ${tr.level} · mô phỏng)`,
    });
  }

  for (const ev of overlay.topupEvents) {
    extra.push({
      tx_id: ev.id,
      ts: `${todayIso}T09:30:00+07:00`,
      amount: -ev.amount,
      category: "piggy_in",
      counterparty: `Heo đất ${ev.piggyName}`,
      counterparty_type: "piggy",
      note: "Nạp tiết kiệm (Mức A · mô phỏng)",
    });
  }

  for (const ev of overlay.withdrawEvents) {
    extra.push({
      tx_id: ev.id,
      ts: `${todayIso}T09:45:00+07:00`,
      amount: ev.amount,
      category: "piggy_out",
      counterparty: `Heo đất ${ev.piggyName}`,
      counterparty_type: "piggy",
      note: "Rút tiền heo đất về ví (mô phỏng)",
    });
  }

  const deleted = new Set(overlay.deletedTxIds);
  return [...extra, ...base]
    .filter((tx) => !deleted.has(tx.tx_id))
    .map((tx) => {
      const patch = overlay.txEdits[tx.tx_id];
      return patch ? { ...tx, ...patch } : tx;
    })
    .sort((a, b) => {
      const tb = Date.parse(b.ts);
      const ta = Date.parse(a.ts);
      if (Number.isFinite(tb) && Number.isFinite(ta) && tb !== ta) {
        return tb - ta;
      }
      return b.ts.localeCompare(a.ts);
    });
}

// ---------- Subscription Tracker ----------

export function addSubscription(
  userId: string,
  input: Omit<SubscriptionItem, "id">,
): SubscriptionItem {
  const overlay = loadOverlay(userId);
  const item: SubscriptionItem = {
    ...input,
    id: `sub_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
  };
  overlay.subscriptions = [item, ...overlay.subscriptions];
  saveOverlay(userId, overlay);
  return item;
}

export function updateSubscriptionStatus(
  userId: string,
  subId: string,
  status: SubscriptionStatus,
): void {
  const overlay = loadOverlay(userId);
  overlay.subscriptions = overlay.subscriptions.map((s) =>
    s.id === subId ? { ...s, status } : s,
  );
  saveOverlay(userId, overlay);
}

export function deleteSubscription(userId: string, subId: string): void {
  const overlay = loadOverlay(userId);
  overlay.subscriptions = overlay.subscriptions.filter((s) => s.id !== subId);
  saveOverlay(userId, overlay);
}

export function dismissDetectedSubscription(userId: string, key: string): void {
  const overlay = loadOverlay(userId);
  if (!overlay.dismissedSubKeys.includes(key)) {
    overlay.dismissedSubKeys.push(key);
    saveOverlay(userId, overlay);
  }
}

function advanceBillingDate(isoDate: string, cycle: SubscriptionCycle): string {
  const d = new Date(`${isoDate}T00:00:00Z`);
  if (Number.isNaN(d.getTime())) return isoDate;
  if (cycle === "yearly") d.setUTCFullYear(d.getUTCFullYear() + 1);
  else d.setUTCMonth(d.getUTCMonth() + 1);
  return d.toISOString().slice(0, 10);
}

export function paySubscription(
  userId: string,
  sub: SubscriptionItem,
  todayIso: string,
): void {
  const overlay = loadOverlay(userId);
  const cat: Category =
    sub.category === "Viễn thông"
      ? "bill_phone"
      : sub.category === "Học tập"
        ? "tuition"
        : sub.category === "Giải trí"
          ? "entertainment"
          : "bill_utility";
  overlay.manualTransactions = [
    {
      tx_id: `tx_sub_${Date.now()}`,
      ts: `${todayIso}T09:15:00+07:00`,
      amount: -sub.amount,
      category: cat,
      counterparty: sub.name,
      counterparty_type: "biller",
      note: `Gia hạn gói định kỳ (${sub.cycle === "yearly" ? "Hàng năm" : "Hàng tháng"})`,
    },
    ...overlay.manualTransactions,
  ];
  overlay.subscriptions = overlay.subscriptions.map((s) =>
    s.id === sub.id
      ? { ...s, nextBillingDate: advanceBillingDate(s.nextBillingDate, s.cycle) }
      : s,
  );
  saveOverlay(userId, overlay);
  pushNotification(userId, {
    title: t(`🔄 Đã gia hạn ${sub.name}`, `🔄 Renewed ${serverText(sub.name)}`),
    detail: t(`Đã ghi nhận thanh toán −${sub.amount.toLocaleString("vi-VN")}đ cho gói định kỳ "${sub.name}".`, `Recorded a −${sub.amount.toLocaleString("vi-VN")}đ payment for "${serverText(sub.name)}".`),
    tone: "info",
  });
}
