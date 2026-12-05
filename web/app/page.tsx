"use client";

import { useEffect, useState, type FormEvent } from "react";

import { LogoMark } from "@/components/icons";
import { PERSONAS } from "@/lib/data";
import {
  DEFAULT_FESTIVE_SETTINGS,
  FESTIVE_CONFIGS,
  FESTIVE_EVENT,
  loadFestiveSettings,
  resolveActiveFestival,
  saveFestiveSettings,
  type FestiveSettings,
} from "@/lib/festive";
import {
  ALLOW_SIGN_UP,
  authenticateAccount,
  DEMO_PASSWORD,
  isDefaultDemoPassword,
  needsOnboarding,
  registerAccount,
  resetAccountPassword,
} from "@/lib/profile";
import { setPersonaId } from "@/lib/session";
import {
  getActiveDisplayPrefs,
  loadAppSettings,
  saveAppSettings,
  setActiveTheme,
  type AppTheme,
} from "@/lib/settings";
import type { Persona } from "@/lib/types";

import { t } from "@/lib/i18n";
const DEFAULT_USERNAME: Record<string, string> = {
  p_an: "an@alune.vn",
  p_binh: "binh@alune.vn",
  p_chi: "chi@alune.vn",
};

type Mode = "login" | "register" | "reset";

export default function LoginPage() {
  const [mode, setMode] = useState<Mode>("login");

  // Login state
  const [account, setAccount] = useState("an@alune.vn");
  const [password, setPassword] = useState("123456");
  const [showPassword, setShowPassword] = useState(false);

  // Register state
  const [regAccount, setRegAccount] = useState("");
  const [regPassword, setRegPassword] = useState("");
  const [regConfirm, setRegConfirm] = useState("");

  // Reset password state
  const [resetAccount, setResetAccount] = useState("an@alune.vn");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [theme, setTheme] = useState<AppTheme>("light");
  const [festive, setFestive] = useState<FestiveSettings>(DEFAULT_FESTIVE_SETTINGS);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    const syncPrefs = () => {
      const prefs = getActiveDisplayPrefs();
      setTheme(prefs.theme);
      document.documentElement.classList.toggle("dark", prefs.theme === "dark");
      setFestive(loadFestiveSettings());
      setHydrated(true);
    };
    const timer = setTimeout(syncPrefs, 0);
    window.addEventListener(FESTIVE_EVENT, syncPrefs);
    return () => {
      clearTimeout(timer);
      window.removeEventListener(FESTIVE_EVENT, syncPrefs);
    };
  }, []);

  function toggleTheme() {
    const next: AppTheme = theme === "dark" ? "light" : "dark";
    setTheme(next);
    setActiveTheme(next);
  }

  function toggleFestive() {
    const nextMode = festive.mode === "off" ? "auto" : "off";
    const next: FestiveSettings = { ...festive, mode: nextMode };
    setFestive(next);
    saveFestiveSettings(next);
  }

  function toggleFalling() {
    const next: FestiveSettings = {
      ...festive,
      fallingParticles: !festive.fallingParticles,
    };
    setFestive(next);
    saveFestiveSettings(next);
  }

  const activeFestivalId = hydrated ? resolveActiveFestival(festive) : null;
  const activeFestival = activeFestivalId ? FESTIVE_CONFIGS[activeFestivalId] : null;

  function switchMode(next: Mode) {
    setError(null);
    setNotice(null);
    setMode(next);
  }

  async function handleLogin(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);

    const res = await authenticateAccount(account, password);
    if (!res.ok) {
      setError(res.error);
      return;
    }

    setLoading(true);
    const userId = res.personaId.replace(/^p_/, "u_");
    const userSettings = loadAppSettings(userId);
    if (userSettings.general.theme !== theme) {
      saveAppSettings(userId, {
        ...userSettings,
        general: { ...userSettings.general, theme },
      });
    }
    setPersonaId(res.personaId);
    const nextPath = needsOnboarding(res.personaId) ? "/onboarding" : "/wallet";
    window.location.assign(nextPath);
  }

  async function handleRegister(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);

    if (regPassword !== regConfirm) {
      setError(t("Mật khẩu nhập lại không khớp.", "The passwords do not match."));
      return;
    }

    const res = await registerAccount(regAccount, regPassword);
    if (!res.ok) {
      setError(res.error);
      return;
    }

    setAccount(res.user.username);
    setPassword(regPassword);
    setRegAccount("");
    setRegPassword("");
    setRegConfirm("");
    setMode("login");
    setNotice(
      t(`Tạo tài khoản "${res.user.username}" thành công! Hãy đăng nhập để thiết lập thông tin cá nhân.`, `Account "${res.user.username}" created! Sign in to set up your profile.`),
    );
  }

  async function handleResetPassword(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);

    if (newPassword !== confirmPassword) {
      setError(t("Mật khẩu xác nhận không khớp.", "The confirmation password does not match."));
      return;
    }

    const res = await resetAccountPassword(resetAccount, newPassword);
    if (!res.ok) {
      setError(res.error);
      return;
    }

    setAccount(res.label);
    setPassword(newPassword);
    setNewPassword("");
    setConfirmPassword("");
    setMode("login");
    setNotice(t(`Đã đặt lại mật khẩu cho "${res.label}". Bạn có thể đăng nhập ngay.`, `Password reset for "${res.label}". You can sign in now.`));
  }

  function fillDemoAccount(persona: Persona) {
    setError(null);
    setNotice(null);
    setAccount(DEFAULT_USERNAME[persona.persona_id] ?? persona.display_name.toLowerCase());
    // Once reset, the plaintext password is no longer known (only hash is stored): let user type it
    setPassword(isDefaultDemoPassword(persona.persona_id) ? DEMO_PASSWORD : "");
  }

  return (
    <div className="flex flex-1 flex-col overflow-y-auto bg-canvas md:max-w-[460px] md:m-auto md:max-h-[calc(100dvh-3rem)] md:w-full md:flex-none md:rounded-[32px] md:border md:border-hairline-strong md:shadow-lg">
      {/* Header */}
      <div className="flex flex-col items-center px-5 pb-5 pt-4">
        <div className="mb-3 flex w-full flex-wrap items-center justify-end gap-1.5">
          <button
            type="button"
            onClick={toggleFestive}
            aria-pressed={activeFestival !== null}
            className={`inline-flex h-7 items-center gap-1 rounded-full border px-2.5 text-[11.5px] font-semibold shadow-sm transition-colors ${
              activeFestival
                ? "border-rose/60 bg-white text-ink"
                : "border-hairline-strong bg-white text-muted"
            }`}
          >
            <span aria-hidden>{activeFestival ? activeFestival.icon : "✨"}</span>
            <span>
              {activeFestival
                ? t("Lễ hội: Bật", "Festive: ON")
                : t("Lễ hội: Tắt", "Festive: OFF")}
            </span>
          </button>

          <button
            type="button"
            onClick={toggleFalling}
            disabled={!activeFestival}
            aria-pressed={festive.fallingParticles}
            className={`inline-flex h-7 items-center gap-1 rounded-full border px-2.5 text-[11.5px] font-semibold shadow-sm transition-colors disabled:opacity-45 ${
              festive.fallingParticles && activeFestival
                ? "border-rose/60 bg-white text-ink"
                : "border-hairline-strong bg-white text-muted"
            }`}
          >
            <span aria-hidden>{festive.fallingParticles ? "❄️" : "⏸️"}</span>
            <span>
              {festive.fallingParticles
                ? t("Rơi: Bật", "Fall: ON")
                : t("Rơi: Tắt", "Fall: OFF")}
            </span>
          </button>

          <button
            type="button"
            onClick={toggleTheme}
            aria-label={
              theme === "dark"
                ? t("Chuyển sang giao diện sáng", "Switch to light mode")
                : t("Chuyển sang giao diện tối", "Switch to dark mode")
            }
            className="inline-flex h-7 items-center gap-1 rounded-full border border-hairline-strong bg-white px-2.5 text-[11.5px] font-semibold text-ink shadow-sm transition-colors hover:border-rose/60"
          >
            <span aria-hidden>{theme === "dark" ? "☀️" : "🌙"}</span>
            <span>{theme === "dark" ? t("Sáng", "Light") : t("Tối", "Dark")}</span>
          </button>
        </div>
        <div className="mb-2 flex items-center gap-2 text-rose-deep">
          <LogoMark className="h-8 w-8 text-rose" />
          <span className="font-display text-[32px] font-bold tracking-tight text-ink">
            Alune
          </span>
        </div>
        <p className="text-center text-[14px] leading-relaxed text-muted">
          {t("Trợ lý tài chính AI cho sinh viên", "AI finance assistant for students")}
        </p>
      </div>

      {/* Main Card */}
      <div className="flex flex-1 flex-col rounded-t-[32px] border-t border-hairline bg-white px-6 pb-8 pt-6 shadow-sm">
        {/* Sign in / Create account tabs (demo build: 3 sample accounts only) */}
        {!ALLOW_SIGN_UP && mode === "login" ? (
          <p className="mb-4 rounded-[14px] bg-canvas px-4 py-2.5 text-[12.5px] text-muted">
            {t("Tài khoản mô phỏng cho bản demo. Đừng dùng mật khẩu thật của bạn.", "Simulated accounts for the demo. Don't use your real password.")}
          </p>
        ) : null}
        {ALLOW_SIGN_UP && mode !== "reset" ? (
          <div className="mb-5 grid grid-cols-2 gap-1.5 rounded-full border border-hairline bg-canvas p-1">
            <button
              type="button"
              onClick={() => switchMode("login")}
              className={`rounded-full py-2 text-[13px] font-semibold transition-colors ${
                mode === "login" ? "bg-rose text-white" : "text-muted"
              }`}
            >
              {t("Đăng nhập", "Sign in")}
            </button>
            <button
              type="button"
              onClick={() => switchMode("register")}
              className={`rounded-full py-2 text-[13px] font-semibold transition-colors ${
                mode === "register" ? "bg-rose text-white" : "text-muted"
              }`}
            >
              {t("Tạo tài khoản", "Create account")}
            </button>
          </div>
        ) : null}

        {error ? (
          <p
            role="alert"
            className="mb-4 rounded-[14px] bg-blush-50 px-4 py-2.5 text-[13px] text-danger"
          >
            {error}
          </p>
        ) : null}

        {notice ? (
          <p className="mb-4 rounded-[14px] bg-success-soft px-4 py-2.5 text-[13px] text-success">
            {notice}
          </p>
        ) : null}

        {mode === "login" ? (
          <>
            <form onSubmit={handleLogin} className="flex flex-col gap-3.5">
              <div>
                <label
                  htmlFor="login-account"
                  className="mb-1.5 block text-[13px] font-medium text-ink"
                >
                  {t("Tài khoản", "Username")}
                </label>
                <input
                  id="login-account"
                  type="text"
                  autoComplete="username"
                  value={account}
                  onChange={(e) => setAccount(e.target.value)}
                  placeholder={t("Email hoặc tên đăng nhập", "Email or username")}
                  className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <div className="mb-1.5 flex items-center justify-between">
                  <label
                    htmlFor="login-password"
                    className="text-[13px] font-medium text-ink"
                  >
                    {t("Mật khẩu", "Password")}
                  </label>
                  <button
                    type="button"
                    onClick={() => {
                      setResetAccount(account);
                      switchMode("reset");
                    }}
                    className="text-[12px] font-semibold text-rose-deep"
                  >
                    {t("Quên mật khẩu?", "Forgot password?")}
                  </button>
                </div>
                <div className="relative">
                  <input
                    id="login-password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder={t("Nhập mật khẩu", "Password")}
                    className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas pl-4 pr-14 text-[14px] text-ink outline-none focus:border-rose"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((v) => !v)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-[12px] font-medium text-muted"
                  >
                    {showPassword ? t("Ẩn", "Hide") : t("Hiện", "Show")}
                  </button>
                </div>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="mt-1 inline-flex h-12 w-full items-center justify-center rounded-full bg-rose text-[15px] font-semibold text-white transition-transform active:scale-[0.98] disabled:opacity-60"
              >
                {loading ? t("Đang đăng nhập...", "Signing in...") : t("Đăng nhập", "Sign in")}
              </button>
            </form>

            {/* Quick demo account selector */}
            <div className="mt-6 border-t border-hairline pt-4">
              <p className="mb-2.5 text-[12px] text-muted">
                {t("Điền nhanh tài khoản demo (mật khẩu mặc định:", "Quick-fill a demo account (default password:")}{" "}
                <span className="font-semibold text-ink">123456</span>):
              </p>
              <div className="grid grid-cols-3 gap-2">
                {PERSONAS.map((persona) => (
                  <button
                    key={persona.persona_id}
                    type="button"
                    onClick={() => fillDemoAccount(persona)}
                    className="flex flex-col items-center gap-1 rounded-[14px] border border-hairline bg-blush-50 px-2 py-2.5 text-center transition-transform active:scale-[0.97]"
                  >
                    <span className="flex h-8 w-8 items-center justify-center rounded-full bg-blush-100 font-display text-[15px] font-bold text-rose-deep">
                      {persona.avatar}
                    </span>
                    <span className="text-[12px] font-semibold text-ink">
                      {persona.display_name}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          </>
        ) : mode === "register" ? (
          <>
            <h1 className="mb-1 font-display text-[20px] font-bold text-ink">
              {t("Tạo tài khoản mới", "Create a new account")}
            </h1>
            <p className="mb-4 text-[13px] text-muted">
              {t("Sau khi tạo xong, lần đầu đăng nhập Alune sẽ hỏi vài thông tin để cá nhân hóa cho bạn.", "After you sign up, Alune asks a few questions the first time you sign in, to personalize the app.")}
            </p>

            <form onSubmit={handleRegister} className="flex flex-col gap-3.5">
              <div>
                <label
                  htmlFor="reg-account"
                  className="mb-1.5 block text-[13px] font-medium text-ink"
                >
                  {t("Tài khoản", "Username")}
                </label>
                <input
                  id="reg-account"
                  type="text"
                  autoComplete="username"
                  value={regAccount}
                  onChange={(e) => setRegAccount(e.target.value)}
                  placeholder={t("Ví dụ: minh@alune.vn hoặc minh123", "e.g. minh@alune.vn or minh123")}
                  className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <label
                  htmlFor="reg-password"
                  className="mb-1.5 block text-[13px] font-medium text-ink"
                >
                  {t("Mật khẩu", "Password")}
                </label>
                <input
                  id="reg-password"
                  type="password"
                  autoComplete="new-password"
                  value={regPassword}
                  onChange={(e) => setRegPassword(e.target.value)}
                  placeholder={t("Ít nhất 4 ký tự", "At least 4 characters")}
                  className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <label
                  htmlFor="reg-confirm"
                  className="mb-1.5 block text-[13px] font-medium text-ink"
                >
                  {t("Nhập lại mật khẩu", "Repeat password")}
                </label>
                <input
                  id="reg-confirm"
                  type="password"
                  autoComplete="new-password"
                  value={regConfirm}
                  onChange={(e) => setRegConfirm(e.target.value)}
                  placeholder={t("Nhập lại giống mật khẩu trên", "Repeat the password above")}
                  className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
                />
              </div>

              <button
                type="submit"
                className="mt-1 inline-flex h-12 w-full items-center justify-center rounded-full bg-rose text-[15px] font-semibold text-white transition-transform active:scale-[0.98]"
              >
                {t("Tạo tài khoản", "Create account")}
              </button>
            </form>
          </>
        ) : (
          <>
            <div className="mb-4 flex items-center justify-between">
              <h1 className="font-display text-[22px] font-bold text-ink">
                {t("Đặt lại mật khẩu", "Reset password")}
              </h1>
              <button
                type="button"
                onClick={() => switchMode("login")}
                className="text-[13px] font-semibold text-rose-deep"
              >
                {t("← Quay lại", "← Back")}
              </button>
            </div>
            <p className="mb-5 text-[13px] text-muted">
              {t("Nhập tài khoản và mật khẩu mới bạn muốn sử dụng.", "Enter your username and the new password you want.")}
            </p>

            <form onSubmit={handleResetPassword} className="flex flex-col gap-3.5">
              <div>
                <label
                  htmlFor="reset-account"
                  className="mb-1.5 block text-[13px] font-medium text-ink"
                >
                  {t("Tài khoản cần đổi mật khẩu", "Account to reset")}
                </label>
                <input
                  id="reset-account"
                  type="text"
                  value={resetAccount}
                  onChange={(e) => setResetAccount(e.target.value)}
                  placeholder={t("Nhập tài khoản đã đăng ký", "Your registered username")}
                  className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <label
                  htmlFor="new-password"
                  className="mb-1.5 block text-[13px] font-medium text-ink"
                >
                  {t("Mật khẩu mới", "New password")}
                </label>
                <input
                  id="new-password"
                  type="password"
                  autoComplete="new-password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder={t("Ít nhất 4 ký tự", "At least 4 characters")}
                  className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <label
                  htmlFor="confirm-password"
                  className="mb-1.5 block text-[13px] font-medium text-ink"
                >
                  {t("Nhập lại mật khẩu mới", "Repeat new password")}
                </label>
                <input
                  id="confirm-password"
                  type="password"
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder={t("Nhập lại giống mật khẩu mới", "Repeat the new password")}
                  className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
                />
              </div>

              <button
                type="submit"
                className="mt-2 inline-flex h-12 w-full items-center justify-center rounded-full bg-rose text-[15px] font-semibold text-white transition-transform active:scale-[0.98]"
              >
                {t("Lưu mật khẩu mới", "Save new password")}
              </button>
            </form>
          </>
        )}

        <p className="mt-auto pt-6 text-center text-[11px] text-muted">
          {t("Dữ liệu mô phỏng · Không phải khoản vay thật", "Simulated data · Not a real loan")}
        </p>
      </div>
    </div>
  );
}
