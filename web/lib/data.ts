import {
  applyLocalPiggies,
  applyOverlayToTransactions,
  applyOverlayToWallet,
} from "@/lib/actions";
import { getTransactionPage, getWallet } from "@/lib/api";
import { SIM_TODAY } from "@/lib/format";
import { getRegisteredUsers, getUserProfile } from "@/lib/profile";
import type {
  Category,
  Persona,
  Transaction,
  Wallet,
} from "@/lib/types";

// Demo personas list, plus loaders for wallet and transaction history.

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

/** Demo personas: wallet and history live on the server. */
const SERVER_USERS = new Set(["u_an", "u_binh", "u_chi"]);

const delay = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

/** Demo personas have server-side data; user-created accounts only exist in the browser. */
export function isServerUser(userId: string): boolean {
  return SERVER_USERS.has(userId);
}

export async function loadWallet(userId: string): Promise<Wallet> {
  if (isServerUser(userId)) {
    const server = await getWallet(userId);
    return applyLocalPiggies(userId, {
      balance: server.balance,
      piggybanks: server.piggybanks ?? [],
      upcoming_bills: server.upcoming_bills ?? [],
      safe_to_spend: server.safe_to_spend,
    });
  }
  await delay(250);
  // User-created account: initialize balance from the monthly income entered during Onboarding (if any)
  const reg = getRegisteredUsers().find((u) => u.user_id === userId);
  const prof = reg ? getUserProfile(reg.persona_id) : null;
  const initBalance =
    prof && prof.monthlyIncome && Number(prof.monthlyIncome) > 0
      ? Math.round(Number(prof.monthlyIncome))
      : 0;
  return applyOverlayToWallet(userId, { balance: initBalance, piggybanks: [], upcoming_bills: [] });
}

/** Sort transactions newest first by timestamp (ISO timestamp). */
export function sortTransactionsNewestFirst(items: Transaction[]): Transaction[] {
  return [...items].sort((a, b) => {
    const tb = Date.parse(b.ts);
    const ta = Date.parse(a.ts);
    if (Number.isFinite(tb) && Number.isFinite(ta) && tb !== ta) {
      return tb - ta;
    }
    return b.ts.localeCompare(a.ts);
  });
}

export async function loadTransactions(userId: string): Promise<Transaction[]> {
  if (!isServerUser(userId)) {
    await delay(250);
    return sortTransactionsNewestFirst(applyOverlayToTransactions(userId, [], SIM_TODAY));
  }
  const all: Transaction[] = [];
  let cursor: string | undefined;
  do {
    const page = await getTransactionPage(userId, cursor);
    for (const t of page.items) {
      all.push({ ...t, category: t.category as Category, note: t.note ?? "" });
    }
    cursor = page.next_cursor ?? undefined;
  } while (cursor);
  return sortTransactionsNewestFirst(all);
}
