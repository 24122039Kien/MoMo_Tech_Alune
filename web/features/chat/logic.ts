/**
 * Hàm thuần cho trang Trò chuyện (W1 — chia_viec_02_12.md).
 * Tách riêng khỏi React để dễ test tự động ở web/tests/chatLogic.test.ts.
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

// Câu hỏi, ý định mua trong tương lai hoặc kiểm tra lừa đảo — KHÔNG được bật thẻ "Ghi nhanh vào sổ giao dịch"
const NON_RECORD_INTENT =
  /\?|tra\s*gop|duoc khong|dc ko|khong\b|nen mua|co nen|co the|muon mua|dinh mua|se mua|du tinh|ke hoach|tich luy|tiet kiem|duyet|phi ho so|stk|lua dao|vay|tin dung|han muc|can bao nhieu|gia bao nhieu|tu van|hoi ve/;

const PAST_OR_SPENT_CUE =
  /\b(vua|moi|da|hom nay|sang nay|trua nay|toi nay|vua roi|ghi chi|ghi so|ghi lai|chi|an|uong|ca phe|cafe|tra sua|do xang|grab|be|xem phim|nhan luong|luong|me gui|bo gui|gia dinh gui|thuong|nhan tien)\b/;

/**
 * Chỉ gợi ý "Ghi nhanh vào sổ giao dịch" khi người dùng mô tả khoản đã thu/chi thật,
 * tuyệt đối không hiện khi người dùng mới hỏi mua (ví dụ "mua laptop 50 triệu").
 */
export function parseQuickTransaction(text: string): QuickExpenseDraft | null {
  const lower = foldVi(text).trim();
  if (!lower || NON_RECORD_INTENT.test(lower)) {
    return null;
  }

  // Nếu câu có từ "mua" mà không kèm dấu hiệu đã chi ("vừa", "mới", "đã", "hôm nay"...),
  // coi như đang cân nhắc/hỏi mua chứ chưa phát sinh giao dịch.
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
 * Tách 1 phương án ưu tiên nhất để hiện ngay, phần còn lại ẩn sau nút "Xem phương án khác".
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
 * Hiển thị áp lực trả góp dễ hiểu cho sinh viên, tránh chuỗi vô nghĩa kiểu "1563% thu nhập min".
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
