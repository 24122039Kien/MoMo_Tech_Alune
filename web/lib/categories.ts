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

export type FilterId = "all" | "income" | "bills" | "spend" | "transfer" | "piggy";

export const TX_FILTERS: {
  id: FilterId;
  label: string;
  /** null nghĩa là không lọc. */
  categories: Category[] | null;
}[] = [
  { id: "all", label: "Tất cả", categories: null },
  { id: "income", label: "Thu nhập", categories: ["income_parttime", "income_family"] },
  { id: "bills", label: "Hóa đơn", categories: ["bill_phone", "bill_utility", "tuition"] },
  {
    id: "spend",
    label: "Chi tiêu",
    categories: ["food", "shopping", "entertainment", "transport", "other"],
  },
  { id: "transfer", label: "Chuyển khoản", categories: ["p2p_in", "p2p_out"] },
  { id: "piggy", label: "Heo đất", categories: ["piggy_in", "piggy_out"] },
];