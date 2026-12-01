import type { AppLanguage } from "@/lib/settings";
import type { Category } from "@/lib/types";

export const CATEGORY_LABEL: Record<Category, string> = {
  income_parttime: "Làm thêm",
  income_family: "Gia đình gửi",
  bill_phone: "Cước điện thoại",
  bill_utility: "Điện nước",
  tuition: "Học phí",
  food: "Ăn uống",
  shopping: "Mua sắm",
  entertainment: "Giải trí",
  transport: "Di chuyển",
  p2p_in: "Nhận tiền",
  p2p_out: "Chuyển tiền",
  piggy_in: "Nạp heo đất",
  piggy_out: "Rút heo đất",
  other: "Khác",
};

export const CATEGORY_LABEL_EN: Record<Category, string> = {
  income_parttime: "Part-time income",
  income_family: "Family support",
  bill_phone: "Phone & Data",
  bill_utility: "Utilities",
  tuition: "Tuition",
  food: "Food & Dining",
  shopping: "Shopping",
  entertainment: "Entertainment",
  transport: "Transport",
  p2p_in: "Money received",
  p2p_out: "Transfer out",
  piggy_in: "Piggy deposit",
  piggy_out: "Piggy withdraw",
  other: "Other",
};

export function getCategoryLabel(category: Category, lang: AppLanguage = "vi"): string {
  return lang === "en" ? CATEGORY_LABEL_EN[category] : CATEGORY_LABEL[category];
}

export type FilterId = "all" | "income" | "bills" | "spend" | "transfer" | "piggy";

export const TX_FILTERS: {
  id: FilterId;
  label: string;
  labelEn: string;
  /** null nghĩa là không lọc. */
  categories: Category[] | null;
}[] = [
  { id: "all", label: "Tất cả", labelEn: "All", categories: null },
  { id: "income", label: "Thu nhập", labelEn: "Income", categories: ["income_parttime", "income_family"] },
  { id: "bills", label: "Hóa đơn", labelEn: "Bills", categories: ["bill_phone", "bill_utility", "tuition"] },
  {
    id: "spend",
    label: "Chi tiêu",
    labelEn: "Spending",
    categories: ["food", "shopping", "entertainment", "transport", "other"],
  },
  { id: "transfer", label: "Chuyển khoản", labelEn: "Transfers", categories: ["p2p_in", "p2p_out"] },
  { id: "piggy", label: "Heo đất", labelEn: "Piggy Bank", categories: ["piggy_in", "piggy_out"] },
];