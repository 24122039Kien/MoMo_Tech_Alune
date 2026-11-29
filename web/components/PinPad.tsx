"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

/** Hiện khi được render: cha render có điều kiện, nên mỗi lần mở là một ô trống mới. */
export interface PinPadProps {
  /** "set": phiên chưa có PIN, nhập 2 lần để đặt. "verify": nhập PIN để xác nhận. */
  mode: "set" | "verify";
  /** Dòng mô tả việc đang xác nhận, ví dụ "Chuyển 500.000 ₫ tới Lan". */
  summary: string;
  busy?: boolean;
  /** Lỗi do server trả về (sai PIN, bị khóa...). */
  error?: string | null;
  onSubmit: (pin: string) => void;
  onCancel: () => void;
}

const PIN_LENGTH = 6;

/**
 * Ô nhập PIN demo 6 số khi xác nhận hành động có tiền mức B và C. Server mới là nơi kiểm PIN
 * (alune/pin.py); ở đây chỉ nhập và hiển thị lỗi. Đây là PIN của phiên demo, không phải PIN
 * ngân hàng.
 */
export function PinPad({ mode, summary, busy, error, onSubmit, onCancel }: PinPadProps) {
  const [pin, setPin] = useState("");
  const [first, setFirst] = useState<string | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);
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
    mode === "verify" ? "Nhập PIN để xác nhận" : confirming ? "Nhập lại PIN" : "Đặt PIN demo";
  const hint =
    mode === "verify"
      ? "PIN bạn đã đặt cho phiên demo này."
      : confirming
        ? "Nhập lại 6 số vừa chọn."
        : "Chọn 6 số để xác nhận chuyển tiền trong phiên này.";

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
      setLocalError("Hai lần nhập không khớp, bạn đặt lại nhé.");
      return;
    }
    onSubmit(pin);
    setPin(""); // sai thì nhập lại từ đầu
  }

  const shownError = localError ?? error;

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
          PIN 6 số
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
          onChange={(e) => setPin(e.target.value.replace(/\D/g, "").slice(0, PIN_LENGTH))}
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
          PIN demo, tiền mô phỏng. Đừng dùng PIN ngân hàng hay mật khẩu thật.
        </p>

        <div className="mt-4 grid grid-cols-2 gap-2.5">
          <button
            type="button"
            onClick={onCancel}
            className="h-10 rounded-full border border-hairline-strong bg-white text-[13px] font-semibold text-ink"
          >
            Huỷ
          </button>
          <button
            type="submit"
            disabled={busy || pin.length !== PIN_LENGTH}
            className="h-10 rounded-full bg-rose text-[13px] font-semibold text-white disabled:opacity-50"
          >
            {busy ? "Đang kiểm tra..." : mode === "set" && !confirming ? "Tiếp tục" : "Xác nhận"}
          </button>
        </div>
      </form>
    </div>
  );
}
