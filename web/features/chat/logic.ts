/**
 * Pure functions for the Chat page (W1 — chia_viec_02_12.md).
 * Separated from React for easy automated testing in web/tests/chatLogic.test.ts.
 */

import type { PlanOption } from "@/lib/api";
import type { QuickExpenseDraft } from "@/lib/chatSessions";
import { formatVND } from "@/lib/format";
import { t } from "@/lib/i18n";
import type { Category } from "@/lib/types";

export function foldVi(text: string): string {
  return text
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "d");
}

// Questions, future purchase intent, or scam checks — MUST NOT trigger the "Quick-log to ledger" card
const NON_RECORD_INTENT =
  /\?|tra\s*gop|duoc khong|dc ko|khong\b|nen mua|co nen|co the|muon mua|dinh mua|se mua|du tinh|ke hoach|tich luy|tiet kiem|duyet|phi ho so|stk|lua dao|vay|tin dung|han muc|can bao nhieu|gia bao nhieu|tu van|hoi ve/;

const PAST_OR_SPENT_CUE =
  /\b(vua|moi|da|hom nay|sang nay|trua nay|toi nay|vua roi|ghi chi|ghi so|ghi lai|chi|an|uong|ca phe|cafe|tra sua|do xang|grab|be|xem phim|nhan luong|luong|me gui|bo gui|gia dinh gui|thuong|nhan tien)\b/;

/**
 * Only suggest "Quick-log to ledger" when the user describes an actual completed income/expense,
 * never when the user is only asking about buying (e.g., "buy a 50M laptop").
 */
export function parseQuickTransaction(text: string): QuickExpenseDraft | null {
  const lower = foldVi(text).trim();
  if (!lower || NON_RECORD_INTENT.test(lower)) {
    return null;
  }

  // If the sentence contains "mua" (buy) without a spent cue ("vừa", "mới", "đã", "hôm nay"...),
  // treat it as considering/asking about a purchase rather than a completed transaction.
  const hasExplicitAction = PAST_OR_SPENT_CUE.test(lower);
  if (!hasExplicitAction) {
    return null;
  }

  const match = lower.match(/(\d+(?:[.,]\d+)?)\s*(trieu|tr|cu|k|nghin|ngan|dong|d|vnd)?\b/);
  if (!match) return null;
  const rawNum = Number(match[1].replace(",", "."));
  const unit = match[2] ?? "";
  let amount = rawNum;
  if (unit === "trieu" || unit === "tr" || unit === "cu") amount = rawNum * 1_000_000;
  else if (unit === "k" || unit === "nghin" || unit === "ngan") amount = rawNum * 1_000;
  amount = Math.round(amount);
  if (!Number.isFinite(amount) || amount < 1000 || amount > 50_000_000) return null;

  const isIncome = /(nhan luong|luong|me gui|bo gui|gia dinh gui|thuong|nhan tien)/.test(
    lower,
  );
  let category: Category = isIncome ? "income_parttime" : "other";
  let label = isIncome ? t("Khoản thu mới", "New income") : t("Khoản chi mới", "New expense");

  if (isIncome) {
    if (/me|bo|gia dinh/.test(lower)) {
      category = "income_family";
      label = t("Gia đình gửi", "From family");
    } else {
      category = "income_parttime";
      label = t("Lương làm thêm", "Part-time pay");
    }
  } else if (/an|uong|ca phe|cafe|tra sua|bun|pho|com/.test(lower)) {
    category = "food";
    label = /ca phe|cafe/.test(lower)
      ? t("Cà phê", "Coffee")
      : /tra sua/.test(lower)
        ? t("Trà sữa", "Milk tea")
        : t("Ăn uống", "Food");
  } else if (/grab|be|xang|xe buyt|di lai/.test(lower)) {
    category = "transport";
    label = t("Di chuyển", "Transport");
  } else if (/phim|game|giai tri|du lich/.test(lower)) {
    category = "entertainment";
    label = t("Giải trí", "Entertainment");
  } else if (/mua|sach|ao|quan|giay/.test(lower)) {
    category = "shopping";
    label = t("Mua sắm", "Shopping");
  }

  return { kind: isIncome ? "income" : "expense", amount, counterparty: label, category };
}

/**
 * Split out the single top-priority option to display immediately; hide the rest behind "View other options".
 */
export function splitPlanOptions(options: PlanOption[]): {
  primary: PlanOption | null;
  others: PlanOption[];
} {
  if (options.length === 0) return { primary: null, others: [] };
  const primaryIdx =
    options.findIndex((o) => o.affordable) !== -1
      ? options.findIndex((o) => o.affordable)
      : options.findIndex((o) => o.type === "snpl") !== -1
        ? options.findIndex((o) => o.type === "snpl")
        : 0;
  const primary = options[primaryIdx];
  const others = options.filter((_, idx) => idx !== primaryIdx);
  return { primary, others };
}

/**
 * Format installment pressure in student-friendly terms, avoiding nonsensical strings like "1563% min income".
 */
export function formatPlanMonthlySummary(opt: PlanOption): string {
  if (opt.monthly_payment <= 0) {
    return t("Không phát sinh khoản trả góp hàng tháng", "No monthly installment payments");
  }
  const ratio = opt.payment_to_min_income;
  if (ratio > 1) {
    return t(
      `${formatVND(opt.monthly_payment)}/tháng · Vượt quá thu nhập hàng tháng`,
      `${formatVND(opt.monthly_payment)}/mo · Exceeds monthly income`,
    );
  }
  return t(
    `${formatVND(opt.monthly_payment)}/tháng · Khoảng ${Math.round(ratio * 100)}% thu nhập tháng thấp nhất`,
    `${formatVND(opt.monthly_payment)}/mo · About ${Math.round(ratio * 100)}% of lowest monthly income`,
  );
}

/**
 * Soften internal jargon ("bậc T0/T1/T2", "(Mức A–D)", "1563% thu nhập min",
 * "642 điểm scorecard") in Chat replies so the AI speaks naturally with students.
 * Original technical details are still preserved in the collapsible "Technical details" section.
 */
export function humanizeChatText(text: string): string {
  if (!text) return text;
  let out = text;

  // 1. Target phrases "lên bậc T1/T2" -> speak naturally about installment limits
  out = out
    .replace(/(?:để\s+)?lên\s+bậc\s+T1\b/gi, (m) =>
      m.toLowerCase().startsWith("để")
        ? "để mở được hạn mức trả góp"
        : "mở được hạn mức trả góp",
    )
    .replace(/(?:để\s+)?lên\s+bậc\s+T2\b/gi, (m) =>
      m.toLowerCase().startsWith("để")
        ? "để nâng lên hạn mức trả góp cao hơn"
        : "nâng lên hạn mức trả góp cao hơn",
    );

  // 2. Status phrases "ở bậc T0/T1/T2" or "bậc T0/T1/T2"
  out = out
    .replace(/đang\s+ở\s+bậc\s+T0\b/gi, "chưa đủ điều kiện mở hạn mức trả góp")
    .replace(/ở\s+bậc\s+T0\b/gi, "chưa đủ điều kiện mở hạn mức trả góp")
    .replace(/bậc\s+T0\b/gi, "mức chưa mở hạn mức")
    .replace(/đang\s+ở\s+bậc\s+T1\b/gi, "đã đủ điều kiện mở hạn mức trả góp cơ bản")
    .replace(/ở\s+bậc\s+T1\b/gi, "đủ điều kiện mở hạn mức trả góp cơ bản")
    .replace(/bậc\s+T1\b/gi, "mức trả góp cơ bản")
    .replace(/đang\s+ở\s+bậc\s+T2\b/gi, "đang có hạn mức trả góp tốt")
    .replace(/ở\s+bậc\s+T2\b/gi, "có hạn mức trả góp tốt")
    .replace(/bậc\s+T2\b/gi, "mức hạn mức cao")
    // Standalone "T0", "T1", "T2" with parentheses or scorecard points
    .replace(/\(\s*bậc\s*T[012][^)]*\)/gi, "")
    .replace(/\b(T0|T1|T2)\s*·\s*\d+\s*điểm\b/gi, "hồ sơ tín dụng hiện tại")
    // English
    .replace(/\bin\s+tier\s+T0\b/gi, "not yet eligible for installments")
    .replace(/\bin\s+tier\s+T1\b/gi, "eligible for a starter installment limit")
    .replace(/\bin\s+tier\s+T2\b/gi, "eligible for a higher installment limit")
    .replace(/\bto\s+tier\s+T1\b/gi, "to unlock installments")
    .replace(/\bto\s+tier\s+T2\b/gi, "to unlock a higher installment limit")
    .replace(/\btier\s+T[012]\b/gi, "your current installment limit");

  // 3. Strip "(Mức A/B/C/D)" labels and nonsensical ratios like "1563% thu nhập min"
  out = out
    .replace(/\s*\(\s*Mức\s+[ABCD]\s*\)/gi, "")
    .replace(/\s*\(\s*Level\s+[ABCD]\s*\)/gi, "")
    .replace(/\s*—\s*Mức\s+[ABCD]\b/gi, "")
    .replace(/\s*—\s*Level\s+[ABCD]\b/gi, "")
    .replace(/\b([1-9]\d{2,})%\s*thu\s*nhập\s*min\b/gi, "vượt quá thu nhập hàng tháng")
    .replace(/\bthu\s*nhập\s*min\b/gi, "thu nhập tháng thấp nhất");

  // 4. Clean up extra whitespace
  return out
    .replace(/[ \t]{2,}/g, " ")
    .replace(/\s+([,.;:!?])/g, "$1")
    .trim();
}

