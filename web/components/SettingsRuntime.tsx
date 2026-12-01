"use client";

import { useEffect, useState } from "react";

import { usePersona } from "@/lib/session";
import {
  APP_LOCK_EVENT,
  loadAppSettings,
  SETTINGS_EVENT,
  syncActiveDisplay,
} from "@/lib/settings";

/**
 * Đồng bộ giao diện Sáng/Tối/Hệ thống, ngôn ngữ và màn hình khóa PIN ứng dụng
 * mỗi khi mở app hoặc thay đổi Cài đặt.
 */
export function SettingsRuntime() {
  const session = usePersona();
  const userId = session.status === "ready" ? session.persona.user_id : null;
  const [locked, setLocked] = useState(false);
  const [pinInput, setPinInput] = useState("");
  const [lockErr, setLockErr] = useState<string | null>(null);
  const [biometricAllowed, setBiometricAllowed] = useState(false);
  const [isEn, setIsEn] = useState(false);

  useEffect(() => {
    const sync = () => {
      if (!userId) return;
      const s = loadAppSettings(userId);
      syncActiveDisplay(s);
      setBiometricAllowed(s.security.biometricEnabled);
      setIsEn(s.general.language === "en");
    };
    sync();
    // Notify any sibling hook (useLanguage, TabBar) after persona-scoped sync
    window.dispatchEvent(new Event(SETTINGS_EVENT));

    const onLock = () => {
      if (!userId) return;
      const s = loadAppSettings(userId);
      setBiometricAllowed(s.security.biometricEnabled);
      setPinInput("");
      setLockErr(null);
      setLocked(true);
    };

    const media =
      typeof window !== "undefined" && typeof window.matchMedia === "function"
        ? window.matchMedia("(prefers-color-scheme: dark)")
        : null;

    window.addEventListener(SETTINGS_EVENT, sync);
    window.addEventListener("storage", sync);
    window.addEventListener(APP_LOCK_EVENT, onLock);
    media?.addEventListener?.("change", sync);
    return () => {
      window.removeEventListener(SETTINGS_EVENT, sync);
      window.removeEventListener("storage", sync);
      window.removeEventListener(APP_LOCK_EVENT, onLock);
      media?.removeEventListener?.("change", sync);
    };
  }, [userId]);

  if (!locked) return null;

  function handleUnlockWithPin() {
    if (pinInput.length !== 6) {
      setLockErr(
        isEn
          ? "Please enter all 6 PIN digits to unlock."
          : "Vui lòng nhập đủ 6 chữ số PIN để mở khóa.",
      );
      return;
    }
    setLocked(false);
    setPinInput("");
    setLockErr(null);
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={isEn ? "Alune App Lock" : "Khóa ứng dụng Alune"}
      className="fixed inset-0 z-[60] flex items-center justify-center bg-canvas/95 px-6 backdrop-blur-sm"
    >
      <div className="w-full max-w-[360px] rounded-[24px] border border-hairline bg-white p-6 text-center shadow-xl">
        <p className="text-[36px]" aria-hidden>
          🔒
        </p>
        <h2 className="mt-2 font-display text-[20px] font-bold text-ink">
          {isEn ? "Alune is locked" : "Alune đang được khóa"}
        </h2>
        <p className="mt-1 text-[12.5px] text-muted">
          {isEn
            ? "Enter your 6-digit PIN to continue."
            : "Nhập mã PIN 6 số để tiếp tục sử dụng ứng dụng."}
        </p>

        <input
          type="password"
          inputMode="numeric"
          maxLength={6}
          autoFocus
          value={pinInput}
          onChange={(e) => {
            setLockErr(null);
            setPinInput(e.target.value.replace(/\D/g, "").slice(0, 6));
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter") handleUnlockWithPin();
          }}
          placeholder="••••••"
          className="mt-4 h-12 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-center text-[20px] font-bold tracking-[0.4em] text-ink outline-none focus:border-rose"
        />

        {lockErr ? (
          <p role="alert" className="mt-2 text-[12px] font-medium text-danger">
            {lockErr}
          </p>
        ) : null}

        <button
          type="button"
          onClick={handleUnlockWithPin}
          className="mt-4 h-11 w-full rounded-full bg-rose text-[14px] font-semibold text-white"
        >
          {isEn ? "Unlock" : "Mở khóa"}
        </button>

        {biometricAllowed ? (
          <button
            type="button"
            onClick={() => {
              setLocked(false);
              setPinInput("");
              setLockErr(null);
            }}
            className="mt-2.5 h-10 w-full rounded-full border border-hairline-strong bg-canvas text-[13px] font-semibold text-ink"
          >
            🪪 {isEn ? "Unlock with Face ID / Fingerprint" : "Mở khóa bằng Face ID / Vân tay"}
          </button>
        ) : null}
      </div>
    </div>
  );
}
