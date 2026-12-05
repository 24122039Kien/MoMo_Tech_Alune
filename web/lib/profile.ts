import type { Persona } from "@/lib/types";

import { t } from "@/lib/i18n";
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

/** Hashed password (PBKDF2-SHA256), never stored in plaintext. */
export interface PasswordHash {
  salt: string; // base64
  hash: string; // base64
}

export interface RegisteredUser {
  persona_id: string;
  user_id: string;
  username: string;
  password_hash?: PasswordHash;
  /** Legacy plaintext field: automatically migrated to `password_hash` on the next successful sign-in. */
  password?: string;
  created_at: string;
}

/**
 * Allow users to create new accounts (stored locally with PBKDF2-SHA256 password hashing)
 * alongside the 3 built-in demo accounts (An, Bình, Chi).
 */
export const ALLOW_SIGN_UP = true;
export const DEMO_PASSWORD = "123456";
const SIGN_UP_CLOSED = () =>
  t(
    "Bản demo chỉ dùng 3 tài khoản mẫu (An, Bình, Chi). Bạn chọn một tài khoản ở bên dưới nhé.",
    "The demo only uses the 3 sample accounts (An, Bình, Chi). Please pick one below.",
  );

// ── Passwords: only simulated client-side passwords, yet still never stored in
// plaintext because users may type real passwords they reuse.
const PBKDF2_ITERATIONS = 100_000;

function toBase64(bytes: Uint8Array): string {
  return btoa(String.fromCharCode(...bytes));
}

function fromBase64(text: string): Uint8Array {
  return Uint8Array.from(atob(text), (c) => c.charCodeAt(0));
}

function subtleCrypto(): SubtleCrypto | null {
  // WebCrypto is only available over HTTPS or localhost
  return typeof window !== "undefined" && window.crypto?.subtle ? window.crypto.subtle : null;
}

async function derive(password: string, salt: Uint8Array): Promise<string> {
  const subtle = subtleCrypto();
  if (!subtle) throw new Error("no-webcrypto");
  const key = await subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, [
    "deriveBits",
  ]);
  const bits = await subtle.deriveBits(
    { name: "PBKDF2", hash: "SHA-256", salt: salt as BufferSource, iterations: PBKDF2_ITERATIONS },
    key,
    256,
  );
  return toBase64(new Uint8Array(bits));
}

async function hashPassword(password: string): Promise<PasswordHash> {
  const salt = window.crypto.getRandomValues(new Uint8Array(16));
  return { salt: toBase64(salt), hash: await derive(password, salt) };
}

async function passwordMatches(
  password: string,
  stored: PasswordHash | string | undefined,
  fallback?: string,
): Promise<boolean> {
  if (stored === undefined) return fallback !== undefined && password === fallback;
  if (typeof stored === "string") return password === stored; // legacy plaintext, will be re-hashed
  return (await derive(password, fromBase64(stored.salt))) === stored.hash;
}

const NO_WEBCRYPTO = () =>
  t(
    "Trình duyệt chưa hỗ trợ mã hóa mật khẩu (cần mở trang qua HTTPS).",
    "This browser cannot encrypt passwords (open the page over HTTPS).",
  );

export interface UserProfile {
  onboarded: boolean;
  // Step 1: Basic info
  nickname: string;
  age: string;
  /** Birthday in YYYY-MM-DD format (used for profile & birthday effects) */
  birthday?: string;
  occupation: string;
  occupationCustom: string;
  currency: string;
  // Step 2: Income
  monthlyIncome: string;
  incomeSources: string[];
  incomeCycle: string;
  // Step 3: Spending
  expenseCategories: string[];
  categoryBudgets: Record<string, string>;
  // Step 4: Financial goals
  goals: string[];
  goalAmount: string;
  goalDeadline: string;
}

const USERS_KEY = "alune.users";
const PROFILES_KEY = "alune.profiles";
const PASSWORDS_KEY = "alune.passwords";
// Transaction confirmation PIN lives on the server (/api/session/pin, scrypt-hashed, locked after repeated failures),
// never stored in the browser.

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
    birthday: "",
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
    // Storage blocked by browser: ignore.
  }
}

export function getRegisteredUsers(): RegisteredUser[] {
  return readJson<RegisteredUser[]>(USERS_KEY, []);
}

function getDemoPasswords(): Record<string, PasswordHash | string> {
  return readJson<Record<string, PasswordHash | string>>(PASSWORDS_KEY, {});
}

/** Whether a demo account still uses the default password (for pre-filling the sign-in screen). */
export function isDefaultDemoPassword(personaId: string): boolean {
  return getDemoPasswords()[personaId] === undefined;
}

export async function registerAccount(
  usernameInput: string,
  password: string,
): Promise<{ ok: true; user: RegisteredUser } | { ok: false; error: string }> {
  if (!ALLOW_SIGN_UP) {
    return { ok: false, error: SIGN_UP_CLOSED() };
  }
  const username = usernameInput.trim();
  const normalized = username.toLowerCase();

  if (normalized.length < 3) {
    return { ok: false, error: t("Tên tài khoản cần ít nhất 3 ký tự.", "The username needs at least 3 characters.") };
  }
  if (password.length < 4) {
    return { ok: false, error: t("Mật khẩu cần ít nhất 4 ký tự.", "The password needs at least 4 characters.") };
  }

  if (DEMO_ACCOUNT_MAP[normalized]) {
    return { ok: false, error: t("Tài khoản này đã tồn tại.", "This account already exists.") };
  }

  const users = getRegisteredUsers();
  if (users.some((u) => u.username.toLowerCase() === normalized)) {
    return { ok: false, error: t("Tài khoản này đã được đăng ký trước đó.", "This account is already registered.") };
  }

  let password_hash: PasswordHash;
  try {
    password_hash = await hashPassword(password);
  } catch {
    return { ok: false, error: NO_WEBCRYPTO() };
  }
  const slug = `${Date.now().toString(36)}`;
  const user: RegisteredUser = {
    persona_id: `p_user_${slug}`,
    user_id: `u_user_${slug}`,
    username,
    password_hash,
    created_at: new Date().toISOString(),
  };

  writeJson(USERS_KEY, [...users, user]);

  const profiles = readJson<Record<string, UserProfile>>(PROFILES_KEY, {});
  profiles[user.persona_id] = createEmptyProfile("");
  writeJson(PROFILES_KEY, profiles);

  return { ok: true, user };
}

const WRONG_PASSWORD = () =>
  t(
    "Mật khẩu chưa đúng. Bạn có thể bấm 'Quên mật khẩu?' để đặt lại.",
    "Wrong password. Tap 'Forgot password?' to reset it.",
  );

export async function authenticateAccount(
  accountInput: string,
  password: string,
): Promise<{ ok: true; personaId: string } | { ok: false; error: string }> {
  const key = accountInput.trim().toLowerCase();
  if (!key) {
    return { ok: false, error: t("Vui lòng nhập tài khoản.", "Please enter your username.") };
  }

  try {
    // 1. Demo accounts: default to DEMO_PASSWORD until reset
    const demoId = DEMO_ACCOUNT_MAP[key];
    if (demoId) {
      const saved = getDemoPasswords();
      if (!(await passwordMatches(password, saved[demoId], DEMO_PASSWORD))) {
        return { ok: false, error: WRONG_PASSWORD() };
      }
      if (typeof saved[demoId] === "string") {
        saved[demoId] = await hashPassword(password); // legacy plaintext: re-hash
        writeJson(PASSWORDS_KEY, saved);
      }
      return { ok: true, personaId: demoId };
    }

    // 2. Self-registered accounts (only when sign-up is enabled)
    if (!ALLOW_SIGN_UP) {
      return { ok: false, error: SIGN_UP_CLOSED() };
    }
    const users = getRegisteredUsers();
    const idx = users.findIndex(
      (u) => u.username.toLowerCase() === key || u.persona_id.toLowerCase() === key,
    );
    if (idx === -1) {
      return {
        ok: false,
        error: t("Không tìm thấy tài khoản. Bạn có thể bấm 'Tạo tài khoản' để đăng ký mới.", "Account not found. Tap 'Create account' to sign up."),
      };
    }
    const found = users[idx];
    if (!(await passwordMatches(password, found.password_hash ?? found.password))) {
      return { ok: false, error: WRONG_PASSWORD() };
    }
    if (found.password !== undefined) {
      const { password: _plain, ...rest } = found; // drop legacy plaintext field
      void _plain;
      users[idx] = { ...rest, password_hash: await hashPassword(password) };
      writeJson(USERS_KEY, users);
    }
    return { ok: true, personaId: found.persona_id };
  } catch {
    return { ok: false, error: NO_WEBCRYPTO() };
  }
}

export async function resetAccountPassword(
  accountInput: string,
  newPassword: string,
): Promise<{ ok: true; label: string } | { ok: false; error: string }> {
  const key = accountInput.trim().toLowerCase();
  if (newPassword.length < 4) {
    return { ok: false, error: t("Mật khẩu mới cần ít nhất 4 ký tự.", "The new password needs at least 4 characters.") };
  }
  let hashed: PasswordHash;
  try {
    hashed = await hashPassword(newPassword);
  } catch {
    return { ok: false, error: NO_WEBCRYPTO() };
  }

  const demoId = DEMO_ACCOUNT_MAP[key];
  if (demoId) {
    const saved = getDemoPasswords();
    saved[demoId] = hashed;
    writeJson(PASSWORDS_KEY, saved);
    return { ok: true, label: accountInput.trim() };
  }

  if (!ALLOW_SIGN_UP) {
    return { ok: false, error: SIGN_UP_CLOSED() };
  }
  const users = getRegisteredUsers();
  const idx = users.findIndex(
    (u) => u.username.toLowerCase() === key || u.persona_id.toLowerCase() === key,
  );
  if (idx === -1) {
    return { ok: false, error: t("Không tìm thấy tài khoản này.", "This account was not found.") };
  }
  const { password: _plain, ...rest } = users[idx];
  void _plain;
  users[idx] = { ...rest, password_hash: hashed };
  writeJson(USERS_KEY, users);
  return { ok: true, label: users[idx].username };
}

export function isDemoProfileId(personaId: string): boolean {
  return personaId in DEMO_PROFILES;
}

export function resetDemoCategoryBudgets(personaId: string): UserProfile {
  const base = DEMO_PROFILES[personaId];
  const current = getUserProfile(personaId);
  if (!base) return current;
  const cleaned: UserProfile = {
    ...current,
    expenseCategories: [...base.expenseCategories],
    categoryBudgets: { ...base.categoryBudgets },
  };
  saveUserProfile(personaId, cleaned);
  return cleaned;
}

export function getUserProfile(personaId: string): UserProfile {
  const profiles = readJson<Record<string, UserProfile>>(PROFILES_KEY, {});
  const stored = profiles[personaId];
  if (stored) {
    // Auto-heal multi-month accumulated budget data from older versions on the 3 demo accounts
    const demoBase = DEMO_PROFILES[personaId];
    if (demoBase) {
      const income = Number(stored.monthlyIncome || demoBase.monthlyIncome) || 3_000_000;
      const totalPlanned = Object.values(stored.categoryBudgets ?? {}).reduce(
        (sum, v) => sum + (Number(v) > 0 ? Number(v) : 0),
        0,
      );
      if (totalPlanned > income * 2.5) {
        const healed: UserProfile = {
          ...stored,
          expenseCategories: [...demoBase.expenseCategories],
          categoryBudgets: { ...demoBase.categoryBudgets },
        };
        profiles[personaId] = healed;
        writeJson(PROFILES_KEY, profiles);
        return healed;
      }
    }
    return stored;
  }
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
