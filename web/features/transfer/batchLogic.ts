/**
 * Pure functions for the multi-recipient transfer flow from a single utterance (T3 ↔ W3, PR #22).
 * Tested in web/tests/batchTransfer.test.ts.
 */

import type { TransferRequest, VoiceDraft } from "@/lib/api";
import { t } from "@/lib/i18n";

export interface EditableBatchItem {
  id: string;
  recipientName: string;
  recipientAccount: string;
  amount: string;
  note: string;
  knownContact: boolean;
  candidates: { name: string; account: string }[];
}

export function draftsToEditableItems(drafts: VoiceDraft[]): EditableBatchItem[] {
  return drafts.map((d, idx) => ({
    id: `batch_item_${idx}`,
    recipientName: d.recipient_name ?? "",
    recipientAccount: d.recipient_account ?? "",
    amount: d.amount && d.amount > 0 ? String(d.amount) : "",
    note: d.note ?? "",
    knownContact: Boolean(d.known_contact),
    candidates: d.candidates ?? [],
  }));
}

export function computeBatchTotal(items: EditableBatchItem[]): number {
  return items.reduce((sum, item) => {
    const n = Number(item.amount);
    return sum + (Number.isFinite(n) && n > 0 ? Math.round(n) : 0);
  }, 0);
}

export function validateBatchItems(
  items: EditableBatchItem[],
  availableBalance: number | null,
): { ok: true; requests: TransferRequest[]; total: number } | { ok: false; error: string } {
  if (items.length < 2 || items.length > 5) {
    return {
      ok: false,
      error: t(
        "Chuyển nhiều người hỗ trợ từ 2 đến 5 người nhận trong một lượt.",
        "Multi-transfer supports 2 to 5 recipients per batch.",
      ),
    };
  }

  const requests: TransferRequest[] = [];
  for (let i = 0; i < items.length; i++) {
    const item = items[i];
    const amt = Math.round(Number(item.amount));
    if (!item.recipientName.trim() || !item.recipientAccount.trim()) {
      return {
        ok: false,
        error: t(
          `Người nhận #${i + 1} còn thiếu tên hoặc số tài khoản.`,
          `Recipient #${i + 1} is missing a name or account number.`,
        ),
      };
    }
    if (!Number.isFinite(amt) || amt <= 0) {
      return {
        ok: false,
        error: t(
          `Số tiền cho ${item.recipientName.trim()} chưa hợp lệ.`,
          `Amount for ${item.recipientName.trim()} is invalid.`,
        ),
      };
    }
    requests.push({
      recipient_name: item.recipientName.trim(),
      recipient_account: item.recipientAccount.trim(),
      amount: amt,
      note: item.note.trim() || null,
    });
  }

  const total = requests.reduce((s, r) => s + r.amount, 0);
  if (availableBalance !== null && total > availableBalance) {
    return {
      ok: false,
      error: t(
        "Tổng số tiền các khoản vượt quá số dư ví khả dụng.",
        "Total amount across recipients exceeds your available wallet balance.",
      ),
    };
  }

  return { ok: true, requests, total };
}
