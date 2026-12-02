import { describe, expect, it } from "vitest";

import {
  computeBatchTotal,
  draftsToEditableItems,
  validateBatchItems,
} from "@/features/transfer/batchLogic";
import type { VoiceDraft } from "@/lib/api";

const sampleDrafts: VoiceDraft[] = [
  {
    transcript: "chuyển cho Khoa 100 nghìn",
    amount: 100_000,
    recipient_name: "Khoa",
    recipient_account: "111222333",
    note: "tiền cơm",
    known_contact: true,
    candidates: [],
    missing: [],
    readback_vi: "",
    spoken_vi: "",
  },
  {
    transcript: "và Lan 200 nghìn",
    amount: 200_000,
    recipient_name: "Lan",
    recipient_account: "444555666",
    note: "tiền sách",
    known_contact: true,
    candidates: [],
    missing: [],
    readback_vi: "",
    spoken_vi: "",
  },
];

describe("batchTransfer logic (W3)", () => {
  it("chuyển đổi bản nháp giọng nói thành danh sách chỉnh sửa và tính đúng tổng", () => {
    const items = draftsToEditableItems(sampleDrafts);
    expect(items).toHaveLength(2);
    expect(computeBatchTotal(items)).toBe(300_000);
  });

  it("cho qua khi đủ 2 người hợp lệ và không vượt số dư", () => {
    const items = draftsToEditableItems(sampleDrafts);
    const res = validateBatchItems(items, 500_000);
    expect(res.ok).toBe(true);
    if (res.ok) {
      expect(res.total).toBe(300_000);
      expect(res.requests).toHaveLength(2);
    }
  });

  it("chặn khi tổng vượt số dư khả dụng", () => {
    const items = draftsToEditableItems(sampleDrafts);
    const res = validateBatchItems(items, 250_000);
    expect(res.ok).toBe(false);
  });

  it("chặn khi thiếu số tài khoản ở một người nhận", () => {
    const items = draftsToEditableItems(sampleDrafts);
    items[1].recipientAccount = "";
    const res = validateBatchItems(items, 1_000_000);
    expect(res.ok).toBe(false);
  });
});
