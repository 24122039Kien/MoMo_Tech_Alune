"use client";

import type { Category, Piggybank, Transaction, Wallet } from "@/lib/types";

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

export interface ReminderItem {
  id: string;
  title: string;
  schedule: string;
  enabled: boolean;
}

export interface SessionOverlay {
  extraPiggies: Piggybank[];
  piggyTopups: Record<string, number>;
  piggyEdits: Record<string, { goal_name: string; goal_amount: number }>;
  completedPiggies: string[];
  topupEvents: SimulatedTopupEvent[];
  installments: SimulatedInstallment[];
  transfers: SimulatedTransfer[];
  manualTransactions: Transaction[];
  txEdits: Record<string, TransactionEdit>;
  deletedTxIds: string[];
  paidBillIds: string[];
  reminders: ReminderItem[];
}

const DEFAULT_REMINDERS: ReminderItem[] = [
  {
    id: "rem_piggy_weekly",
    title: "Nạp heo đất hàng tuần",
    schedule: "Chủ nhật · 20:00",
    enabled: true,
  },
  {
    id: "rem_bill_monthly",
    title: "Kiểm tra hóa đơn điện nước & nhà mạng",
    schedule: "Ngày 01 hàng tháng · 09:00",
    enabled: true,
  },
];

const EMPTY_OVERLAY: SessionOverlay = {
  extraPiggies: [],
  piggyTopups: {},
  piggyEdits: {},
  completedPiggies: [],
  topupEvents: [],
  installments: [],
  transfers: [],
  manualTransactions: [],
  txEdits: {},
  deletedTxIds: [],
  paidBillIds: [],
  reminders: DEFAULT_REMINDERS,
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
      piggyEdits: parsed.piggyEdits ?? {},
      completedPiggies: parsed.completedPiggies ?? [],
      topupEvents: parsed.topupEvents ?? [],
      installments: parsed.installments ?? [],
      transfers: parsed.transfers ?? [],
      manualTransactions: parsed.manualTransactions ?? [],
      txEdits: parsed.txEdits ?? {},
      deletedTxIds: parsed.deletedTxIds ?? [],
      paidBillIds: parsed.paidBillIds ?? [],
      reminders: parsed.reminders ?? DEFAULT_REMINDERS,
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

export function resetOverlay(userId: string): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(keyOf(userId));
  } catch {
    // ignore
  }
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
}

// ---------- Nhắc nhở ----------

export function addReminder(
  userId: string,
  title: string,
  schedule: string,
): ReminderItem {
  const overlay = loadOverlay(userId);
  const created: ReminderItem = {
    id: `rem_${Date.now().toString(36)}`,
    title: title.trim(),
    schedule: schedule.trim() || "Hàng ngày · 20:00",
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

/** Áp lớp phủ hành động mô phỏng (nạp heo, chuyển tiền, thu/chi tự ghi) lên số dư & danh sách heo đất. */
export function applyOverlayToWallet(userId: string, base: Wallet): Wallet {
  const overlay = loadOverlay(userId);
  const totalTopups = Object.values(overlay.piggyTopups).reduce(
    (s, v) => s + v,
    0,
  );
  const totalTransfers = overlay.transfers.reduce((s, t) => s + t.amount, 0);
  const manualDelta = overlay.manualTransactions.reduce(
    (s, t) => s + t.amount,
    0,
  );

  const mergedPiggies = [...overlay.extraPiggies, ...base.piggybanks].map((p) => {
    const edited = overlay.piggyEdits[p.piggy_id];
    return {
      ...p,
      goal_name: edited ? edited.goal_name : p.goal_name,
      goal_amount: edited ? edited.goal_amount : p.goal_amount,
      saved_amount: p.saved_amount + (overlay.piggyTopups[p.piggy_id] ?? 0),
    };
  });

  const paidBills = new Set(overlay.paidBillIds);

  return {
    ...base,
    balance: Math.max(0, base.balance + manualDelta - totalTopups - totalTransfers),
    piggybanks: mergedPiggies,
    upcoming_bills: base.upcoming_bills.filter((b) => !paidBills.has(b.bill_id)),
  };
}

/** Chèn giao dịch mới, áp chỉnh sửa và lọc bỏ các giao dịch đã xóa. */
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

  const deleted = new Set(overlay.deletedTxIds);
  return [...extra, ...base]
    .filter((tx) => !deleted.has(tx.tx_id))
    .map((tx) => {
      const patch = overlay.txEdits[tx.tx_id];
      return patch ? { ...tx, ...patch } : tx;
    });
}
