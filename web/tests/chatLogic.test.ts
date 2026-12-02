import { describe, expect, it } from "vitest";

import {
  formatPlanMonthlySummary,
  humanizeChatText,
  parseQuickTransaction,
  splitPlanOptions,
} from "@/features/chat/logic";
import type { PlanOption } from "@/lib/api";

describe("parseQuickTransaction (W1)", () => {
  it("không tạo thẻ ghi sổ khi người dùng mới hỏi mua laptop 50 triệu", () => {
    expect(parseQuickTransaction("Mình muốn mua laptop 50 triệu")).toBeNull();
    expect(parseQuickTransaction("Mua laptop 50 triệu được không?")).toBeNull();
    expect(parseQuickTransaction("Nên mua iPhone 30tr không")).toBeNull();
    expect(parseQuickTransaction("Định mua tai nghe 1.8 triệu trả góp")).toBeNull();
  });

  it("nhận diện đúng khoản đã chi thật", () => {
    const draft = parseQuickTransaction("Vừa uống trà sữa 45k");
    expect(draft).not.toBeNull();
    expect(draft?.kind).toBe("expense");
    expect(draft?.amount).toBe(45_000);
    expect(draft?.category).toBe("food");
  });

  it("nhận diện đúng khoản thu thật", () => {
    const draft = parseQuickTransaction("Mẹ gửi 2 triệu hôm nay");
    expect(draft).not.toBeNull();
    expect(draft?.kind).toBe("income");
    expect(draft?.amount).toBe(2_000_000);
    expect(draft?.category).toBe("income_family");
  });
});

describe("splitPlanOptions & formatPlanMonthlySummary (W1)", () => {
  const sampleOptions: PlanOption[] = [
    {
      option_id: "inst_3m",
      type: "installment",
      title_vi: "Trả góp 3 kỳ",
      months: 3,
      monthly_payment: 16_667_000,
      fee: 0,
      down_payment: 0,
      total_cost: 50_000_000,
      payment_to_min_income: 15.63,
      affordable: false,
      cashflow: [],
      evidence_ids: [],
    },
    {
      option_id: "snpl",
      type: "snpl",
      title_vi: "Tích lũy trước khi mua",
      months: 0,
      monthly_payment: 0,
      fee: 0,
      down_payment: 0,
      total_cost: 50_000_000,
      payment_to_min_income: 0,
      affordable: true,
      cashflow: [],
      evidence_ids: [],
    },
  ];

  it("tách đúng 1 phương án ưu tiên nhất và đưa phần còn lại vào Xem phương án khác", () => {
    const { primary, others } = splitPlanOptions(sampleOptions);
    expect(primary?.option_id).toBe("snpl");
    expect(others).toHaveLength(1);
    expect(others[0].option_id).toBe("inst_3m");
  });

  it("không in chuỗi kiểu 1563% thu nhập min khi vượt quá thu nhập", () => {
    const summary = formatPlanMonthlySummary(sampleOptions[0]);
    expect(summary).not.toContain("1563%");
    expect(summary).toContain("Vượt quá thu nhập hàng tháng");
  });
});

describe("humanizeChatText (W1)", () => {
  it("thay thuật ngữ 'bậc T0/T1/T2', '(Mức A)' và '1563% thu nhập min' bằng câu nói tự nhiên", () => {
    const t1 = humanizeChatText("Có: bạn đang ở bậc T1, đủ điều kiện dùng trả góp.");
    expect(t1).not.toMatch(/\bT1\b/);
    expect(t1).not.toMatch(/bậc/i);

    const t0 = humanizeChatText("Chưa: bạn đang ở bậc T0. Để lên bậc T1 trong khoảng 4 tuần: trả hóa đơn đúng hạn.");
    expect(t0).not.toMatch(/\bT[01]\b/);
    expect(t0).toContain("mở được hạn mức trả góp");

    const raw = humanizeChatText("Đã tạo heo đất (Mức A). Khoản này chiếm 1563% thu nhập min.");
    expect(raw).not.toContain("Mức A");
    expect(raw).not.toContain("1563%");
    expect(raw).toContain("vượt quá thu nhập hàng tháng");
  });
});
