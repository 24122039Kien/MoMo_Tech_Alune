"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

import { t } from "@/lib/i18n";
/** Shown when rendered: conditionally mounted by parent, so each open starts with a fresh empty input. */
export interface PinPadProps {
  /** "set": session has no PIN yet, enter twice to set. "verify": enter PIN to confirm. */
  mode: "set" | "verify";
  /** Summary of the action being confirmed, e.g. "Transfer 500,000 ₫ to Lan". */
  summary: string;
  busy?: boolean;
  /** Error returned by the server (wrong PIN, locked, etc.). */
  error?: string | null;
  onSubmit: (pin: string) => void;
  onCancel: () => void;
}

const PIN_LENGTH = 6;

/**
 * 6-digit demo PIN modal for confirming tier B and C money actions. PIN verification happens on the
 * server (alune/pin.py); this component only collects input and displays errors. This is a demo
 * session PIN, not a real bank PIN.
 */
export function PinPad({ mode, summary, busy, error, onSubmit, onCancel }: PinPadProps) {
  const [pin, setPin] = useState("");
  const [first, setFirst] = useState<string | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);
  const [dismissedError, setDismissedError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCancel();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onCancel]);

  useEffect(() => {
    if (!busy) inputRef.current?.focus();
  }, [busy, first, error]);

  const confirming = mode === "set" && first !== null;
  const title =
    mode === "verify" ? t("Nhập PIN để xác nhận", "Enter PIN to confirm") : confirming ? t("Nhập lại PIN", "Repeat PIN") : t("Đặt PIN demo", "Set demo PIN");
  const hint =
    mode === "verify"
      ? t("PIN bạn đã đặt cho phiên demo này.", "The PIN you set for this demo session.")
      : confirming
        ? t("Nhập lại 6 số vừa chọn.", "Enter the same 6 digits again.")
        : t("Chọn 6 số để xác nhận chuyển tiền trong phiên này.", "Choose 6 digits to confirm money actions in this session.");

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (pin.length !== PIN_LENGTH || busy) return;
    if (mode === "set" && first === null) {
      setFirst(pin);
      setPin("");
      setLocalError(null);
      return;
    }
    if (mode === "set" && pin !== first) {
      setFirst(null);
      setPin("");
      setLocalError(t("Hai lần nhập không khớp, bạn đặt lại nhé.", "The two entries don't match. Please set it again."));
      return;
    }
    onSubmit(pin);
    setPin(""); // clear so user re-enters from scratch on failure
  }

  const shownError = localError ?? (error && error !== dismissedError ? error : null);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="pin-pad-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-5"
      onClick={onCancel}
    >
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-[360px] rounded-[24px] border border-hairline bg-white p-5 shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <h2 id="pin-pad-title" className="font-display text-[17px] font-bold text-ink">
          🔒 {title}
        </h2>
        <p className="mt-1 text-[13px] font-medium text-ink">{summary}</p>
        <p className="mt-1 text-[12px] text-muted">{hint}</p>

        <label htmlFor="pin-input" className="sr-only">
          {t("PIN 6 số", "6-digit PIN")}
        </label>
        <input
          id="pin-input"
          ref={inputRef}
          type="password"
          inputMode="numeric"
          autoComplete="off"
          maxLength={PIN_LENGTH}
          value={pin}
          disabled={busy}
          onChange={(e) => {
            setPin(e.target.value.replace(/\D/g, "").slice(0, PIN_LENGTH));
            setLocalError(null);
            setDismissedError(error ?? null); // typing again clears the previous server error
          }}
          aria-invalid={Boolean(shownError)}
          aria-describedby={shownError ? "pin-error" : undefined}
          className="mt-4 h-12 w-full rounded-[14px] border border-hairline-strong bg-canvas text-center font-mono text-[22px] tracking-[0.6em] text-ink outline-none focus:border-rose"
        />

        {shownError ? (
          <p id="pin-error" role="alert" className="mt-2 text-[12px] font-medium text-danger">
            {shownError}
          </p>
        ) : null}

        <p className="mt-3 rounded-[10px] bg-canvas px-3 py-2 text-[11px] text-muted">
          {t("PIN demo, tiền mô phỏng. Đừng dùng PIN ngân hàng hay mật khẩu thật.", "Demo PIN, simulated money. Don't use your bank PIN or a real password.")}
        </p>

        <div className="mt-4 grid grid-cols-2 gap-2.5">
          <button
            type="button"
            onClick={onCancel}
            className="h-10 rounded-full border border-hairline-strong bg-white text-[13px] font-semibold text-ink"
          >
            {t("Huỷ", "Cancel")}
          </button>
          <button
            type="submit"
            disabled={busy || pin.length !== PIN_LENGTH}
            className="h-10 rounded-full bg-rose text-[13px] font-semibold text-white disabled:opacity-50"
          >
            {busy ? t("Đang kiểm tra...", "Checking...") : mode === "set" && !confirming ? t("Tiếp tục", "Continue") : t("Xác nhận", "Confirm")}
          </button>
        </div>
      </form>
    </div>
  );
}
