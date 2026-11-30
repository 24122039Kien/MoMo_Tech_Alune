"use client";

import { useState, type FormEvent } from "react";

import { LogoMark } from "@/components/icons";
import { PERSONAS } from "@/lib/data";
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
import type { Persona } from "@/lib/types";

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
    setPersonaId(res.personaId);
    const nextPath = needsOnboarding(res.personaId) ? "/onboarding" : "/wallet";
    window.location.assign(nextPath);
  }

  async function handleRegister(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);

    if (regPassword !== regConfirm) {
      setError("Mật khẩu nhập lại không khớp.");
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
      `Tạo tài khoản "${res.user.username}" thành công! Hãy đăng nhập để thiết lập thông tin cá nhân.`,
    );
  }

  async function handleResetPassword(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);

    if (newPassword !== confirmPassword) {
      setError("Mật khẩu xác nhận không khớp.");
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
    setNotice(`Đã đặt lại mật khẩu cho "${res.label}". Bạn có thể đăng nhập ngay.`);
  }

  function fillDemoAccount(persona: Persona) {
    setError(null);
    setNotice(null);
    setAccount(DEFAULT_USERNAME[persona.persona_id] ?? persona.display_name.toLowerCase());
    // Mật khẩu đã đặt lại thì không còn biết nguyên văn (chỉ lưu bản băm): để người dùng tự gõ
    setPassword(isDefaultDemoPassword(persona.persona_id) ? DEMO_PASSWORD : "");
  }

  return (
    <div className="flex flex-1 flex-col overflow-y-auto bg-canvas">
      {/* Header */}
      <div className="flex flex-col items-center px-6 pb-5 pt-9">
        <div className="mb-2 flex items-center gap-2 text-rose-deep">
          <LogoMark className="h-8 w-8 text-rose" />
          <span className="font-display text-[32px] font-bold tracking-tight text-ink">
            Alune
          </span>
        </div>
        <p className="text-center text-[14px] leading-relaxed text-muted">
          Trợ lý tài chính AI cho sinh viên
        </p>
      </div>

      {/* Main Card */}
      <div className="flex flex-1 flex-col rounded-t-[32px] border-t border-hairline bg-white px-6 pb-8 pt-6 shadow-sm">
        {/* Tabs Đăng nhập / Tạo tài khoản (bản demo: chỉ 3 tài khoản mẫu) */}
        {!ALLOW_SIGN_UP && mode === "login" ? (
          <p className="mb-4 rounded-[14px] bg-canvas px-4 py-2.5 text-[12.5px] text-muted">
            Tài khoản mô phỏng cho bản demo. Đừng dùng mật khẩu thật của bạn.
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
              Đăng nhập
            </button>
            <button
              type="button"
              onClick={() => switchMode("register")}
              className={`rounded-full py-2 text-[13px] font-semibold transition-colors ${
                mode === "register" ? "bg-rose text-white" : "text-muted"
              }`}
            >
              Tạo tài khoản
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
                  Tài khoản
                </label>
                <input
                  id="login-account"
                  type="text"
                  autoComplete="username"
                  value={account}
                  onChange={(e) => setAccount(e.target.value)}
                  placeholder="Email hoặc tên đăng nhập"
                  className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <div className="mb-1.5 flex items-center justify-between">
                  <label
                    htmlFor="login-password"
                    className="text-[13px] font-medium text-ink"
                  >
                    Mật khẩu
                  </label>
                  <button
                    type="button"
                    onClick={() => {
                      setResetAccount(account);
                      switchMode("reset");
                    }}
                    className="text-[12px] font-semibold text-rose-deep"
                  >
                    Quên mật khẩu?
                  </button>
                </div>
                <div className="relative">
                  <input
                    id="login-password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Nhập mật khẩu"
                    className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas pl-4 pr-14 text-[14px] text-ink outline-none focus:border-rose"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((v) => !v)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-[12px] font-medium text-muted"
                  >
                    {showPassword ? "Ẩn" : "Hiện"}
                  </button>
                </div>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="mt-1 inline-flex h-12 w-full items-center justify-center rounded-full bg-rose text-[15px] font-semibold text-white transition-transform active:scale-[0.98] disabled:opacity-60"
              >
                {loading ? "Đang đăng nhập..." : "Đăng nhập"}
              </button>
            </form>

            {/* Quick demo account selector */}
            <div className="mt-6 border-t border-hairline pt-4">
              <p className="mb-2.5 text-[12px] text-muted">
                Điền nhanh tài khoản demo (mật khẩu mặc định:{" "}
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
              Tạo tài khoản mới
            </h1>
            <p className="mb-4 text-[13px] text-muted">
              Sau khi tạo xong, lần đầu đăng nhập Alune sẽ hỏi vài thông tin để cá nhân hóa cho bạn.
            </p>

            <form onSubmit={handleRegister} className="flex flex-col gap-3.5">
              <div>
                <label
                  htmlFor="reg-account"
                  className="mb-1.5 block text-[13px] font-medium text-ink"
                >
                  Tài khoản
                </label>
                <input
                  id="reg-account"
                  type="text"
                  autoComplete="username"
                  value={regAccount}
                  onChange={(e) => setRegAccount(e.target.value)}
                  placeholder="Ví dụ: minh@alune.vn hoặc minh123"
                  className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <label
                  htmlFor="reg-password"
                  className="mb-1.5 block text-[13px] font-medium text-ink"
                >
                  Mật khẩu
                </label>
                <input
                  id="reg-password"
                  type="password"
                  autoComplete="new-password"
                  value={regPassword}
                  onChange={(e) => setRegPassword(e.target.value)}
                  placeholder="Ít nhất 4 ký tự"
                  className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <label
                  htmlFor="reg-confirm"
                  className="mb-1.5 block text-[13px] font-medium text-ink"
                >
                  Nhập lại mật khẩu
                </label>
                <input
                  id="reg-confirm"
                  type="password"
                  autoComplete="new-password"
                  value={regConfirm}
                  onChange={(e) => setRegConfirm(e.target.value)}
                  placeholder="Nhập lại giống mật khẩu trên"
                  className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
                />
              </div>

              <button
                type="submit"
                className="mt-1 inline-flex h-12 w-full items-center justify-center rounded-full bg-rose text-[15px] font-semibold text-white transition-transform active:scale-[0.98]"
              >
                Tạo tài khoản
              </button>
            </form>
          </>
        ) : (
          <>
            <div className="mb-4 flex items-center justify-between">
              <h1 className="font-display text-[22px] font-bold text-ink">
                Đặt lại mật khẩu
              </h1>
              <button
                type="button"
                onClick={() => switchMode("login")}
                className="text-[13px] font-semibold text-rose-deep"
              >
                ← Quay lại
              </button>
            </div>
            <p className="mb-5 text-[13px] text-muted">
              Nhập tài khoản và mật khẩu mới bạn muốn sử dụng.
            </p>

            <form onSubmit={handleResetPassword} className="flex flex-col gap-3.5">
              <div>
                <label
                  htmlFor="reset-account"
                  className="mb-1.5 block text-[13px] font-medium text-ink"
                >
                  Tài khoản cần đổi mật khẩu
                </label>
                <input
                  id="reset-account"
                  type="text"
                  value={resetAccount}
                  onChange={(e) => setResetAccount(e.target.value)}
                  placeholder="Nhập tài khoản đã đăng ký"
                  className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <label
                  htmlFor="new-password"
                  className="mb-1.5 block text-[13px] font-medium text-ink"
                >
                  Mật khẩu mới
                </label>
                <input
                  id="new-password"
                  type="password"
                  autoComplete="new-password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Ít nhất 4 ký tự"
                  className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <label
                  htmlFor="confirm-password"
                  className="mb-1.5 block text-[13px] font-medium text-ink"
                >
                  Nhập lại mật khẩu mới
                </label>
                <input
                  id="confirm-password"
                  type="password"
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Nhập lại giống mật khẩu mới"
                  className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
                />
              </div>

              <button
                type="submit"
                className="mt-2 inline-flex h-12 w-full items-center justify-center rounded-full bg-rose text-[15px] font-semibold text-white transition-transform active:scale-[0.98]"
              >
                Lưu mật khẩu mới
              </button>
            </form>
          </>
        )}

        <p className="mt-auto pt-6 text-center text-[11px] text-muted">
          Dữ liệu mô phỏng · Không phải khoản vay thật
        </p>
      </div>
    </div>
  );
}
