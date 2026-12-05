/**
 * Credit page: pure functions, no React (ARCHITECTURE.md 11.3, step 1). Tested in
 * web/tests/creditLogic.test.ts.
 */

import type { CreditFactor, EvidenceItem } from "@/lib/api";
import { t } from "@/lib/i18n";
import type { Transaction } from "@/lib/types";

// Matches backend tier eligibility rules (alune/ml/scoring/credit.py and alune/ml/toolbox.py).
export const TIER_STEPS = ["T0", "T1", "T2"] as const;
export const t1Rules = () =>
  t(
    "có thu nhập ít nhất 5/6 tháng, tối đa 1 tháng chi nhiều hơn thu, tối đa 1 hóa đơn trễ hạn " +
      "và khả năng trả đúng hạn ước tính từ khoảng 78% trở lên",
    "income in at least 5 of 6 months, at most 1 month spending more than income, at most 1 late " +
      "bill, and an estimated on-time repayment chance of about 78% or more",
  );
export const t2Rule = () =>
  t("trả đúng hạn 3 kỳ trả góp đầu tiên trên Alune", "pay your first 3 installments on Alune on time");

export interface FactorGuidance {
  where: string;
  action: string;
  href: string;
  cta: string;
}

// Factors from the model's bill payment history (n_late_months, recent_late, late_trend, pay_ratio_*,
// n_full_pay, n_no_pay) and the late_bills_6m gate
export const BILL_FEATURE = /bill|late|pay_ratio|full_pay|no_pay/;

export function guidanceForFactor(f: CreditFactor): FactorGuidance {
  const key = f.feature.toLowerCase();
  const bad = f.direction === "-";
  if (BILL_FEATURE.test(key)) {
    return {
      where: bad
        ? t(
            "Có hóa đơn điện/nước/điện thoại trả trễ hoặc chưa trả đủ trong 6 tháng gần đây.",
            "Some utility or phone bills were paid late or not in full in the last 6 months.",
          )
        : t(
            "Bạn thanh toán các hóa đơn định kỳ đúng hạn và đủ trong 6 tháng qua.",
            "You paid your regular bills on time and in full over the last 6 months.",
          ),
      action: bad
        ? t(
            "Bật lịch nhắc thanh toán hóa đơn trước hạn 2–3 ngày và giữ sẵn khoản dự phòng trong ví.",
            "Set a bill reminder 2–3 days before the due date and keep a buffer in your wallet.",
          )
        : t(
            "Tiếp tục trả hóa đơn đúng hạn để giữ bậc hiện tại.",
            "Keep paying bills on time to keep your current tier.",
          ),
      href: "/goal",
      cta: t("Đặt lịch nhắc hóa đơn", "Set a bill reminder"),
    };
  }
  if (key.includes("negative") || key.includes("cashflow")) {
    return {
      where: bad
        ? t(
            "Có tháng tổng chi tiêu vượt quá tổng thu nhập, khiến dòng tiền bị âm.",
            "In some months you spent more than you earned, so your cash flow went negative.",
          )
        : t(
            "Dòng tiền thu – chi hàng tháng ổn định, luôn có khoản dư cuối tháng.",
            "Your monthly cash flow is stable, with money left at the end of each month.",
          ),
      action: bad
        ? t(
            "Rà soát các khoản chi lớn trong tháng âm tiền và đặt hạn mức chi tiêu theo danh mục.",
            "Review the big expenses of the negative months and set category budgets.",
          )
        : t(
            "Giữ chi tiêu thấp hơn thu nhập mỗi tháng: đây là một điều kiện để giữ bậc.",
            "Keep spending below income every month: it is one of the tier conditions.",
          ),
      href: "/analytics",
      cta: t("Xem biểu đồ thu – chi", "See income & spending charts"),
    };
  }
  if (key.includes("impulse") || key.includes("shopping") || key.includes("spend")) {
    return {
      where: bad
        ? t(
            "Tỷ lệ chi tiêu mua sắm / giải trí không thiết yếu đang vượt ngưỡng an toàn (> 20%).",
            "Non-essential shopping and entertainment is above the safe share (> 20%).",
          )
        : t(
            "Tỷ lệ chi tiêu bốc đồng được kiểm soát tốt dưới ngưỡng an toàn.",
            "Impulse spending is well below the safe share.",
          ),
      action: bad
        ? t(
            "Áp dụng quy tắc chờ 48 giờ trước khi mua sắm và đặt ngân sách cố định cho nhóm Mong muốn.",
            "Wait 48 hours before non-essential purchases and set a fixed budget for wants.",
          )
        : t("Tiếp tục giữ kỷ luật chi tiêu hiện tại.", "Keep up your current spending discipline."),
      href: "/plan?tab=optimize",
      cta: t("Tối ưu ngân sách", "Optimize budget"),
    };
  }
  if (key.includes("piggy") || key.includes("save")) {
    return {
      where: bad
        ? t(
            "Tần suất nạp heo đất tiết kiệm còn thưa, chưa tạo được quỹ dự phòng đều đặn.",
            "Piggy bank deposits are rare, so there is no steady emergency fund yet.",
          )
        : t(
            "Bạn nạp heo đất đều đặn, có quỹ dự phòng khi cần.",
            "You save in your piggy bank regularly and have an emergency fund.",
          ),
      action: bad
        ? t(
            "Nạp heo đất đều 50.000đ – 100.000đ mỗi tuần ngay khi có thu nhập.",
            "Save 50,000đ – 100,000đ in your piggy bank every week as soon as you get paid.",
          )
        : t(
            "Duy trì nạp heo đất hàng tuần để luôn có quỹ dự phòng.",
            "Keep saving weekly so you always have an emergency fund.",
          ),
      href: "/goal",
      cta: t("Mở Heo đất ngay", "Open piggy banks"),
    };
  }
  return {
    where: bad
      ? t(
          "Thu nhập hàng tháng còn biến động hoặc chưa đều trong 6 tháng gần đây.",
          "Your monthly income was irregular in the last 6 months.",
        )
      : t(
          "Nguồn thu nhập đều đặn trong 6 tháng qua là nền tảng tốt cho hạn mức trả góp.",
          "Steady income over the last 6 months is a good base for an installment limit.",
        ),
    action: bad
      ? t(
          "Ghi nhận đầy đủ các khoản thu nhập (làm thêm, gia đình gửi) vào ví và giữ quỹ dự phòng.",
          "Record all your income (part-time work, money from family) and keep an emergency fund.",
        )
      : t(
          "Tiếp tục ghi nhận thu nhập đều qua ví để hệ thống cập nhật điểm chính xác.",
          "Keep recording your income in the wallet so your score stays accurate.",
        ),
    href: "/transactions",
    cta: t("Xem lịch sử giao dịch", "See transaction history"),
  };
}

export function relatedTransactionsForFactor(
  f: CreditFactor,
  ev: EvidenceItem | undefined,
  allTxs: Transaction[],
): Transaction[] {
  if (ev?.tx_ids && ev.tx_ids.length > 0) {
    const exact = allTxs.filter((t) => ev.tx_ids?.includes(t.tx_id));
    if (exact.length > 0) return exact.slice(0, 5);
  }
  const key = f.feature.toLowerCase();
  if (key.includes("bill")) {
    return allTxs.filter((t) => t.category.startsWith("bill")).slice(0, 5);
  }
  if (key.includes("piggy")) {
    return allTxs.filter((t) => t.category === "piggy_in").slice(0, 5);
  }
  if (key.includes("impulse") || key.includes("shopping")) {
    return allTxs
      .filter((t) => t.category === "shopping" || t.category === "entertainment")
      .slice(0, 5);
  }
  if (key.includes("income")) {
    return allTxs.filter((t) => t.amount > 0).slice(0, 5);
  }
  return allTxs.filter((t) => t.amount < 0).slice(0, 4);
}
