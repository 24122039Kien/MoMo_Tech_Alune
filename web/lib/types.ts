/**
 * Frontend data types mirroring the contract in section 3 of implementation_plan.
 * Once the backend exposes real endpoints, replace with generated types from `types.gen.ts`
 * (`components["schemas"]["..."]`) and remove this file.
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
  /** Initial letter displayed in the avatar. */
  avatar: string;
  story_vi: string;
  suggested_questions: string[];
}

/** Amounts are integer VND. Positive for inflow, negative for outflow. */
export interface Transaction {
  tx_id: string;
  /** ISO 8601, Asia/Ho_Chi_Minh timezone. */
  ts: string;
  amount: number;
  category: Category;
  counterparty: string;
  counterparty_type: CounterpartyType;
  note: string;
  /** Manual cash entry: does not affect wallet balance. */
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