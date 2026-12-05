"use client";

import { addManualTransaction, deleteTransaction, editTransaction, pushNotification, type TransactionEdit } from "@/lib/actions";
import { createRecord, deleteRecord, updateRecord, type RecordCreate } from "@/lib/api";
import { isServerUser } from "@/lib/data";
import { SIM_TODAY } from "@/lib/format";
import type { Category, CounterpartyType, Transaction } from "@/lib/types";

import { t } from "@/lib/i18n";
// Income/expense recording. Demo personas persist on the server (shared by wallet, chat, and list);
// self-registered accounts do not exist on the server yet, so they stay in browser storage.

export interface NewRecord {
  /** Positive for income, negative for expense. */
  amount: number;
  category: Category;
  counterparty: string;
  note?: string;
  /** "cash": record only; "wallet": deduct from or add to wallet balance. */
  source?: "cash" | "wallet";
  /** YYYY-MM-DD, empty = now. */
  date?: string | null;
}

function counterpartyType(amount: number, category: Category): CounterpartyType {
  if (amount > 0) return category === "income_family" ? "family" : "employer";
  return category.startsWith("bill") ? "biller" : "merchant";
}

function toBody(record: TransactionEdit | NewRecord): Omit<RecordCreate, "source"> {
  return {
    kind: record.amount > 0 ? "income" : "expense",
    amount: Math.abs(record.amount),
    category: record.category as RecordCreate["category"],
    counterparty: record.counterparty,
    note: record.note || null,
  };
}

/** Returns the tx_id of the newly recorded transaction (for undo). */
export async function saveRecord(userId: string, record: NewRecord): Promise<string> {
  if (!isServerUser(userId)) {
    const tx: Omit<Transaction, "tx_id"> = {
      ts: `${record.date ?? SIM_TODAY}T12:00:00+07:00`,
      amount: record.amount,
      category: record.category,
      counterparty: record.counterparty,
      counterparty_type: counterpartyType(record.amount, record.category),
      note: record.note ?? "",
    };
    return addManualTransaction(userId, tx).tx_id;
  }
  const saved = await createRecord(userId, {
    ...toBody(record),
    source: record.source ?? "cash",
    date: record.date ?? null,
  });
  const amount = Math.abs(record.amount).toLocaleString("vi-VN");
  pushNotification(userId, {
    title:
      record.amount < 0
        ? t(`💳 Đã ghi khoản chi −${amount}đ`, `💳 Expense recorded −${amount}đ`)
        : t(`💰 Đã ghi khoản thu +${amount}đ`, `💰 Income recorded +${amount}đ`),
    detail: `${record.counterparty} · ${record.source === "wallet" ? t("tính vào số dư ví", "counts toward the wallet") : t("tiền mặt, không đổi số dư ví", "cash, wallet unchanged")}.`,
    tone: record.amount < 0 ? "warning" : "success",
  });
  return saved.tx_id;
}

export async function changeRecord(userId: string, txId: string, patch: TransactionEdit): Promise<void> {
  if (!isServerUser(userId)) {
    editTransaction(userId, txId, patch);
    return;
  }
  await updateRecord(userId, txId, toBody(patch));
}

export async function removeRecord(userId: string, txId: string): Promise<void> {
  if (!isServerUser(userId)) {
    deleteTransaction(userId, txId);
    return;
  }
  await deleteRecord(userId, txId);
}
