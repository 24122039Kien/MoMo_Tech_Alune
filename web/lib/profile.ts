import type { Persona } from "@/lib/types";

export const OCCUPATION_OPTIONS = [
  "Sinh viên",
  "Nhân viên văn phòng",
  "Freelancer",
  "Kinh doanh tự do",
  "Khác",
] as const;

export const CURRENCY_OPTIONS = ["VND", "USD", "EUR"] as const;

export const INCOME_SOURCE_OPTIONS = [
  "Lương",
  "Làm thêm",
  "Kinh doanh",
  "Trợ cấp gia đình",
  "Đầu tư",
  "Khác",
] as const;

export const INCOME_CYCLE_OPTIONS = [
  "Hàng tuần",
  "Hàng tháng",
  "Không cố định",
] as const;

export const EXPENSE_CATEGORY_OPTIONS = [
  "Ăn uống",
  "Mua sắm",
  "Di chuyển",
  "Nhà ở",
  "Học tập",
  "Giải trí",
  "Sức khỏe",
  "Hóa đơn",
  "Khác",
] as const;

export const GOAL_OPTIONS = [
  "Tiết kiệm tiền",
  "Kiểm soát chi tiêu",
  "Trả nợ",
  "Mua điện thoại/laptop",
  "Du lịch",
  "Xây dựng quỹ khẩn cấp",
] as const;

export interface RegisteredUser {
  persona_id: string;
  user_id: string;
  username: string;
  password: string;
  created_at: string;
}

export interface UserProfile {
  onboarded: boolean;
  // Bước 1: Thông tin cơ bản
  nickname: string;
  age: string;
  occupation: string;
  occupationCustom: string;
  currency: string;
  // Bước 2: Thu nhập
  monthlyIncome: string;
  incomeSources: string[];
  incomeCycle: string;
  // Bước 3: Chi tiêu
  expenseCategories: string[];
  categoryBudgets: Record<string, string>;
  // Bước 4: Mục tiêu tài chính
  goals: string[];
  goalAmount: string;
  goalDeadline: string;
}

const USERS_KEY = "alune.users";
const PROFILES_KEY = "alune.profiles";
const PASSWORDS_KEY = "alune.passwords";
const PINS_KEY = "alune.pins";

export const DEFAULT_PIN = "123456";

export function getUserPin(personaId: string): string {
  const pins = readJson<Record<string, string>>(PINS_KEY, {});
  return pins[personaId] ?? DEFAULT_PIN;
}

export function verifyUserPin(personaId: string, pin: string): boolean {
  return pin.trim() === getUserPin(personaId);
}

export function changeUserPin(
  personaId: string,
  currentPin: string,
  newPin: string,
): { ok: true } | { ok: false; error: string } {
  if (!verifyUserPin(personaId, currentPin)) {
    return { ok: false, error: "Mã PIN hiện tại không đúng." };
  }
  if (!/^\d{6}$/.test(newPin.trim())) {
    return { ok: false, error: "Mã PIN mới phải gồm đúng 6 chữ số." };
  }
  const pins = readJson<Record<string, string>>(PINS_KEY, {});
  pins[personaId] = newPin.trim();
  writeJson(PINS_KEY, pins);
  return { ok: true };
}

const DEMO_ACCOUNT_MAP: Record<string, string> = {
  an: "p_an",
  p_an: "p_an",
  "an@alune.vn": "p_an",
  binh: "p_binh",
  "bình": "p_binh",
  p_binh: "p_binh",
  "binh@alune.vn": "p_binh",
  chi: "p_chi",
  p_chi: "p_chi",
  "chi@alune.vn": "p_chi",
};

const DEMO_PROFILES: Record<string, UserProfile> = {
  p_an: {
    onboarded: true,
    nickname: "An",
    age: "21",
    occupation: "Sinh viên",
    occupationCustom: "",
    currency: "VND",
    monthlyIncome: "4500000",
    incomeSources: ["Làm thêm", "Trợ cấp gia đình"],
    incomeCycle: "Hàng tháng",
    expenseCategories: ["Ăn uống", "Di chuyển", "Học tập", "Hóa đơn"],
    categoryBudgets: {
      "Ăn uống": "1500000",
      "Di chuyển": "300000",
      "Học tập": "500000",
      "Hóa đơn": "300000",
    },
    goals: ["Mua điện thoại/laptop", "Tiết kiệm tiền"],
    goalAmount: "1800000",
    goalDeadline: "2026-12-31",
  },
  p_binh: {
    onboarded: true,
    nickname: "Bình",
    age: "20",
    occupation: "Sinh viên",
    occupationCustom: "",
    currency: "VND",
    monthlyIncome: "3200000",
    incomeSources: ["Làm thêm", "Trợ cấp gia đình"],
    incomeCycle: "Không cố định",
    expenseCategories: ["Ăn uống", "Mua sắm", "Giải trí", "Hóa đơn"],
    categoryBudgets: {
      "Ăn uống": "1200000",
      "Mua sắm": "800000",
      "Giải trí": "500000",
      "Hóa đơn": "350000",
    },
    goals: ["Mua điện thoại/laptop", "Kiểm soát chi tiêu"],
    goalAmount: "15000000",
    goalDeadline: "2027-06-30",
  },
  p_chi: {
    onboarded: true,
    nickname: "Chi",
    age: "19",
    occupation: "Sinh viên",
    occupationCustom: "",
    currency: "VND",
    monthlyIncome: "2500000",
    incomeSources: ["Làm thêm", "Trợ cấp gia đình"],
    incomeCycle: "Hàng tuần",
    expenseCategories: ["Ăn uống", "Di chuyển", "Học tập"],
    categoryBudgets: {
      "Ăn uống": "1000000",
      "Di chuyển": "200000",
      "Học tập": "400000",
    },
    goals: ["Xây dựng quỹ khẩn cấp", "Tiết kiệm tiền"],
    goalAmount: "2000000",
    goalDeadline: "2027-03-31",
  },
};

export function createEmptyProfile(nickname = ""): UserProfile {
  return {
    onboarded: false,
    nickname,
    age: "",
    occupation: "Sinh viên",
    occupationCustom: "",
    currency: "VND",
    monthlyIncome: "",
    incomeSources: [],
    incomeCycle: "Hàng tháng",
    expenseCategories: [],
    categoryBudgets: {},
    goals: [],
    goalAmount: "",
    goalDeadline: "",
  };
}

function readJson<T>(key: string, fallback: T): T {
  if (typeof window === "undefined") return fallback;
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

function writeJson(key: string, value: unknown): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Trình duyệt chặn storage: bỏ qua.
  }
}

export function getRegisteredUsers(): RegisteredUser[] {
  return readJson<RegisteredUser[]>(USERS_KEY, []);
}

export function getDemoPasswords(): Record<string, string> {
  return readJson<Record<string, string>>(PASSWORDS_KEY, {});
}

export function registerAccount(
  usernameInput: string,
  password: string,
): { ok: true; user: RegisteredUser } | { ok: false; error: string } {
  const username = usernameInput.trim();
  const normalized = username.toLowerCase();

  if (normalized.length < 3) {
    return { ok: false, error: "Tên tài khoản cần ít nhất 3 ký tự." };
  }
  if (password.length < 4) {
    return { ok: false, error: "Mật khẩu cần ít nhất 4 ký tự." };
  }

  if (DEMO_ACCOUNT_MAP[normalized]) {
    return { ok: false, error: "Tài khoản này đã tồn tại." };
  }

  const users = getRegisteredUsers();
  if (users.some((u) => u.username.toLowerCase() === normalized)) {
    return { ok: false, error: "Tài khoản này đã được đăng ký trước đó." };
  }

  const slug = `${Date.now().toString(36)}`;
  const user: RegisteredUser = {
    persona_id: `p_user_${slug}`,
    user_id: `u_user_${slug}`,
    username,
    password,
    created_at: new Date().toISOString(),
  };

  writeJson(USERS_KEY, [...users, user]);

  const profiles = readJson<Record<string, UserProfile>>(PROFILES_KEY, {});
  profiles[user.persona_id] = createEmptyProfile("");
  writeJson(PROFILES_KEY, profiles);

  return { ok: true, user };
}

export function authenticateAccount(
  accountInput: string,
  password: string,
): { ok: true; personaId: string } | { ok: false; error: string } {
  const key = accountInput.trim().toLowerCase();
  if (!key) {
    return { ok: false, error: "Vui lòng nhập tài khoản." };
  }

  // 1. Kiểm tra tài khoản demo
  const demoId = DEMO_ACCOUNT_MAP[key];
  if (demoId) {
    const saved = getDemoPasswords();
    const expected = saved[demoId] ?? "123456";
    if (password !== expected) {
      return {
        ok: false,
        error: "Mật khẩu chưa đúng. Bạn có thể bấm 'Quên mật khẩu?' để đặt lại.",
      };
    }
    return { ok: true, personaId: demoId };
  }

  // 2. Kiểm tra tài khoản tự tạo
  const users = getRegisteredUsers();
  const found = users.find(
    (u) => u.username.toLowerCase() === key || u.persona_id.toLowerCase() === key,
  );
  if (!found) {
    return {
      ok: false,
      error: "Không tìm thấy tài khoản. Bạn có thể bấm 'Tạo tài khoản' để đăng ký mới.",
    };
  }
  if (found.password !== password) {
    return {
      ok: false,
      error: "Mật khẩu chưa đúng. Bạn có thể bấm 'Quên mật khẩu?' để đặt lại.",
    };
  }
  return { ok: true, personaId: found.persona_id };
}

export function resetAccountPassword(
  accountInput: string,
  newPassword: string,
): { ok: true; label: string } | { ok: false; error: string } {
  const key = accountInput.trim().toLowerCase();
  if (newPassword.length < 4) {
    return { ok: false, error: "Mật khẩu mới cần ít nhất 4 ký tự." };
  }

  const demoId = DEMO_ACCOUNT_MAP[key];
  if (demoId) {
    const saved = getDemoPasswords();
    saved[demoId] = newPassword;
    writeJson(PASSWORDS_KEY, saved);
    return { ok: true, label: accountInput.trim() };
  }

  const users = getRegisteredUsers();
  const idx = users.findIndex((u) => u.username.toLowerCase() === key);
  if (idx === -1) {
    return { ok: false, error: "Không tìm thấy tài khoản này." };
  }

  users[idx] = { ...users[idx], password: newPassword };
  writeJson(USERS_KEY, users);
  return { ok: true, label: users[idx].username };
}

export function getUserProfile(personaId: string): UserProfile {
  const profiles = readJson<Record<string, UserProfile>>(PROFILES_KEY, {});
  if (profiles[personaId]) return profiles[personaId];
  if (DEMO_PROFILES[personaId]) return DEMO_PROFILES[personaId];
  return createEmptyProfile();
}

export function saveUserProfile(personaId: string, profile: UserProfile): void {
  const profiles = readJson<Record<string, UserProfile>>(PROFILES_KEY, {});
  profiles[personaId] = profile;
  writeJson(PROFILES_KEY, profiles);
}

export function needsOnboarding(personaId: string): boolean {
  if (personaId in DEMO_PROFILES) return false;
  const profile = getUserProfile(personaId);
  return !profile.onboarded;
}

export function buildRegisteredPersona(user: RegisteredUser): Persona {
  const profile = getUserProfile(user.persona_id);
  const displayName = profile.nickname.trim() || user.username;
  const occ =
    profile.occupation === "Khác" && profile.occupationCustom.trim()
      ? profile.occupationCustom.trim()
      : profile.occupation || "Thành viên mới";

  return {
    persona_id: user.persona_id,
    user_id: user.user_id,
    display_name: displayName,
    university: occ,
    study_year: 0,
    avatar: displayName.charAt(0).toUpperCase() || "A",
    story_vi: `Hồ sơ của ${displayName}`,
    suggested_questions: [
      "Lập kế hoạch chi tiêu tháng này giúp mình",
      "Mình nên tiết kiệm bao nhiêu mỗi tháng?",
    ],
  };
}
