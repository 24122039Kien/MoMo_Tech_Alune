/**
 * Kiểu dữ liệu giao diện, mô phỏng hợp đồng ở mục 3 của implementation_plan.
 * Khi backend có endpoint thật, thay bằng type sinh tự động từ `types.gen.ts`
 * (`components["schemas"]["..."]`) và xóa file này.
 */

export type Category =
  | "income_parttime"
  | "income_family"
  | "bill_phone"
  | "bill_utility"
  | "tuition"
  | "food"
  | "shopping"
  | "entertainment"
  | "transport"
  | "p2p_in"
  | "p2p_out"
  | "piggy_in"
  | "piggy_out"
  | "other";

export type CounterpartyType =
  | "employer"
  | "family"
  | "merchant"
  | "biller"
  | "p2p"
  | "piggy";

export interface Persona {
  persona_id: string;
  user_id: string;
  display_name: string;
  university: string;
  study_year: number;
  /** Chữ cái hiển thị trong avatar. */
  avatar: string;
  story_vi: string;
  suggested_questions: string[];
}

/** Tiền là số nguyên VND. Dương là tiền vào, âm là tiền ra. */
export interface Transaction {
  tx_id: string;
  /** ISO 8601, múi giờ Asia/Ho_Chi_Minh. */
  ts: string;
  amount: number;
  category: Category;
  counterparty: string;
  counterparty_type: CounterpartyType;
  note: string;
  /** Khoản ghi tay trả bằng tiền mặt: không đổi số dư ví. */
  cash?: boolean;
}

export interface Piggybank {
  piggy_id: string;
  goal_name: string;
  goal_amount: number;
  saved_amount: number;
}

export interface Bill {
  bill_id: string;
  biller: string;
  amount: number;
  /** YYYY-MM-DD */
  due_date: string;
}

export interface SafeToSpend {
  per_day: number;
  days: number;
  /** YYYY-MM-DD */
  until: string;
  balance: number;
  bills_total: number;
}

export interface Wallet {
  safe_to_spend?: SafeToSpend | null;
  balance: number;
  piggybanks: Piggybank[];
  upcoming_bills: Bill[];
}