import {
  applyOverlayToTransactions,
  applyOverlayToWallet,
} from "@/lib/actions";
import { SIM_TODAY } from "@/lib/format";
import { getRegisteredUsers, getUserProfile } from "@/lib/profile";
import type {
  Category,
  CounterpartyType,
  Persona,
  Transaction,
  Wallet,
} from "@/lib/types";

/**
 * DỮ LIỆU GIẢ. Khi backend có endpoint thật, thay thân hai hàm `loadWallet` và
 * `loadTransactions` bằng `apiGet<...>("/api/wallet")` và `apiGet<...>("/api/transactions")`
 * (kèm header `Authorization: Bearer <session_token>`). Giữ nguyên chữ ký hàm
 * để các màn hình không phải sửa.
 */

export const PERSONAS: Persona[] = [
  {
    persona_id: "p_an",
    user_id: "u_an",
    display_name: "An",
    university: "Đại học Kinh tế",
    study_year: 3,
    avatar: "A",
    story_vi:
      "Làm thêm đều đặn ở quán cà phê, trả hóa đơn đúng hạn và nạp heo đất mỗi tuần. An đang muốn mua một chiếc tai nghe.",
    suggested_questions: [
      "Mua tai nghe 1,8 triệu trả góp được không?",
      "Mức sẵn sàng tín dụng của mình đang ở bậc nào?",
    ],
  },
  {
    persona_id: "p_binh",
    user_id: "u_binh",
    display_name: "Bình",
    university: "Đại học Kinh tế",
    study_year: 2,
    avatar: "B",
    story_vi:
      "Thu nhập thất thường và hay chi tiêu bốc đồng. Bình đang muốn mua laptop nhưng chưa chắc đủ điều kiện.",
    suggested_questions: [
      "Mình muốn mua laptop 15 triệu",
      "Làm sao để được trả góp?",
    ],
  },
  {
    persona_id: "p_chi",
    user_id: "u_chi",
    display_name: "Chi",
    university: "Đại học Kinh tế",
    study_year: 1,
    avatar: "C",
    story_vi:
      "Thu nhập nhỏ nhưng đều, đang cần tiền gấp và vừa nhận được một tin nhắn mời vay online.",
    suggested_questions: [
      "Kiểm tra giúp mình tin nhắn vay online này",
      "Mình nên làm gì khi cần tiền gấp?",
    ],
  },
];

export function findPersona(personaId: string): Persona | undefined {
  return PERSONAS.find((p) => p.persona_id === personaId);
}

// ---------------------------------------------------------------------------
// Giao dịch mẫu: [số ngày trước hôm nay, số tiền, category, đối tác, loại đối tác, ghi chú]
// ---------------------------------------------------------------------------

type Row = [number, number, Category, string, CounterpartyType, string];

function addDays(iso: string, delta: number): string {
  const date = new Date(`${iso}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + delta);
  return date.toISOString().slice(0, 10);
}

function buildTransactions(userId: string, rows: Row[]): Transaction[] {
  return rows.map(([daysAgo, amount, category, counterparty, type, note], index) => ({
    tx_id: `tx_${userId}_${String(index + 1).padStart(3, "0")}`,
    ts: `${addDays(SIM_TODAY, -daysAgo)}T09:00:00+07:00`,
    amount,
    category,
    counterparty,
    counterparty_type: type,
    note,
  }));
}

const TRANSACTIONS: Record<string, Transaction[]> = {
  u_an: buildTransactions("an", [
    [1, 850_000, "income_parttime", "Quán cà phê Mộc", "employer", "Lương ca cuối tuần"],
    [2, -45_000, "food", "Quán cơm bình dân", "merchant", "Cơm trưa"],
    [3, -120_000, "transport", "Xe công nghệ", "merchant", "Đi học thêm"],
    [4, -200_000, "piggy_in", "Heo đất Tai nghe", "piggy", "Nạp hằng tuần"],
    [6, -89_000, "bill_phone", "Nhà mạng", "biller", "Cước tháng 11"],
    [8, 850_000, "income_parttime", "Quán cà phê Mộc", "employer", "Lương ca cuối tuần"],
    [9, -230_000, "entertainment", "Rạp chiếu phim", "merchant", "Xem phim cùng bạn"],
    [12, -65_000, "food", "Quán cơm bình dân", "merchant", "Cơm trưa"],
    [15, 1_000_000, "income_family", "Mẹ", "family", "Gia đình gửi"],
    [16, -320_000, "shopping", "Sàn thương mại", "merchant", "Sách và văn phòng phẩm"],
    [22, 850_000, "income_parttime", "Quán cà phê Mộc", "employer", "Lương ca cuối tuần"],
    [24, -200_000, "piggy_in", "Heo đất Tai nghe", "piggy", "Nạp hằng tuần"],
  ]),
  u_binh: buildTransactions("binh", [
    [1, -420_000, "shopping", "Cửa hàng thời trang", "merchant", "Mua sắm bốc đồng"],
    [3, 600_000, "income_parttime", "Học sinh nhà thầy", "employer", "Dạy kèm"],
    [4, -250_000, "entertainment", "Quán game", "merchant", "Chơi cùng nhóm bạn"],
    [6, -180_000, "food", "Trà sữa và đồ ăn vặt", "merchant", "Ăn uống"],
    [8, -95_000, "bill_phone", "Nhà mạng", "biller", "Cước tháng 11"],
    [10, -899_000, "shopping", "Sàn thương mại", "merchant", "Giày mới"],
    [13, 1_200_000, "income_parttime", "Học sinh nhà thầy", "employer", "Dạy kèm"],
    [15, -300_000, "p2p_out", "Bạn cùng phòng", "p2p", "Chia tiền ăn"],
    [19, -150_000, "transport", "Xe công nghệ", "merchant", "Đi chơi cuối tuần"],
    [24, 500_000, "income_family", "Bố", "family", "Gia đình gửi"],
  ]),
  u_chi: buildTransactions("chi", [
    [2, 500_000, "income_family", "Bố mẹ", "family", "Gia đình gửi"],
    [3, -35_000, "food", "Căn tin trường", "merchant", "Cơm trưa"],
    [5, -70_000, "bill_phone", "Nhà mạng", "biller", "Cước tháng 11"],
    [7, 400_000, "income_parttime", "Cửa hàng tiện lợi", "employer", "Lương ca tối"],
    [9, -60_000, "transport", "Xe buýt", "merchant", "Vé tháng"],
    [12, -120_000, "food", "Quán ăn gần trường", "merchant", "Ăn uống"],
    [14, 400_000, "income_parttime", "Cửa hàng tiện lợi", "employer", "Lương ca tối"],
    [18, -85_000, "shopping", "Cửa hàng văn phòng phẩm", "merchant", "Vở và bút"],
    [21, -50_000, "piggy_in", "Heo đất Quỹ dự phòng", "piggy", "Nạp tiết kiệm"],
  ]),
};

const WALLETS: Record<string, Wallet> = {
  u_an: {
    balance: 2_350_000,
    piggybanks: [
      { piggy_id: "pg_an_1", goal_name: "Tai nghe", goal_amount: 1_800_000, saved_amount: 600_000 },
    ],
    upcoming_bills: [
      { bill_id: "b_an_1", biller: "Nhà mạng", amount: 89_000, due_date: "2026-12-05" },
      { bill_id: "b_an_2", biller: "Điện nước ký túc xá", amount: 150_000, due_date: "2026-12-10" },
    ],
  },
  u_binh: {
    balance: 180_000,
    piggybanks: [
      { piggy_id: "pg_binh_1", goal_name: "Laptop", goal_amount: 15_000_000, saved_amount: 300_000 },
    ],
    upcoming_bills: [
      { bill_id: "b_binh_1", biller: "Điện nước", amount: 210_000, due_date: "2026-12-02" },
      { bill_id: "b_binh_2", biller: "Nhà mạng", amount: 99_000, due_date: "2026-12-08" },
    ],
  },
  u_chi: {
    balance: 640_000,
    piggybanks: [
      { piggy_id: "pg_chi_1", goal_name: "Quỹ dự phòng", goal_amount: 2_000_000, saved_amount: 150_000 },
    ],
    upcoming_bills: [
      { bill_id: "b_chi_1", biller: "Nhà mạng", amount: 70_000, due_date: "2026-12-04" },
    ],
  },
};

const delay = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

/** TODO: thay bằng apiGet<Wallet>("/api/wallet") khi backend có endpoint. */
export async function loadWallet(userId: string): Promise<Wallet> {
  await delay(250);
  let base: Wallet | undefined = WALLETS[userId];
  if (!base) {
    // Tài khoản tự tạo: khởi tạo số dư từ thu nhập tháng đã khai báo ở Onboarding (nếu có)
    const reg = getRegisteredUsers().find((u) => u.user_id === userId);
    const prof = reg ? getUserProfile(reg.persona_id) : null;
    const initBalance =
      prof && prof.monthlyIncome && Number(prof.monthlyIncome) > 0
        ? Math.round(Number(prof.monthlyIncome))
        : 0;
    base = {
      balance: initBalance,
      piggybanks: [],
      upcoming_bills: [],
    };
  }
  return applyOverlayToWallet(userId, base);
}

/** TODO: thay bằng apiGet<{ items: Transaction[] }>("/api/transactions") khi backend có endpoint. */
export async function loadTransactions(userId: string): Promise<Transaction[]> {
  await delay(250);
  const base = TRANSACTIONS[userId] ?? [];
  return applyOverlayToTransactions(userId, base, SIM_TODAY);
}