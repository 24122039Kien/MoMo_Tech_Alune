"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { PinPad } from "@/components/PinPad";
import { VoiceCommand } from "@/components/VoiceCommand";
import { Badge, ErrorNote, SkeletonBlock } from "@/components/ui";
import { recordTransfer } from "@/lib/actions";
import {
  ApiError,
  cancelAction,
  checkScam,
  confirmAction,
  createTransfer,
  getPinStatus,
  setPin,
  type PendingAction,
  type ScamResult,
  type VoiceDraft,
} from "@/lib/api";
import { loadWallet } from "@/lib/data";
import { formatVND } from "@/lib/format";
import { useLanguage } from "@/lib/i18n";
import { usePersona } from "@/lib/session";
import { useResource } from "@/lib/useResource";

type ActionLevel = "B" | "C" | "D";

interface ReviewState {
  level: ActionLevel;
  // Hành động chờ xác nhận trên server: server xếp mức và kiểm PIN, không phải trình duyệt
  action: PendingAction;
  scam: ScamResult;
  recipientName: string;
  recipientAccount: string;
  amount: number;
  note: string;
}

// Lỗi xử lý ngay trong ô PIN; lỗi kết thúc lệnh thì đóng thẻ xác nhận
const PIN_ERRORS = new Set(["wrong_pin", "pin_locked", "pin_format", "pin_too_easy", "pin_not_set"]);
const ENDED = new Set(["expired", "blocked", "already_used", "needs_strong_confirm", "not_found"]);

export default function TransferPage() {
  const en = useLanguage() === "en";
  const session = usePersona();
  const router = useRouter();

  const [recipientName, setRecipientName] = useState("");
  const [recipientAccount, setRecipientAccount] = useState("");
  const [amount, setAmount] = useState("500000");
  const [note, setNote] = useState("");

  const [checking, setChecking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [review, setReview] = useState<ReviewState | null>(null);
  const [reasonC, setReasonC] = useState("");
  const [inputCodeC, setInputCodeC] = useState("");
  const [pinMode, setPinMode] = useState<"set" | "verify" | null>(null);
  const [pinBusy, setPinBusy] = useState(false);
  const [pinError, setPinError] = useState<string | null>(null);
  const [countdown, setCountdown] = useState(0);
  const [doneMsg, setDoneMsg] = useState<string | null>(null);
  const [refreshTick, setRefreshTick] = useState(0);

  const userId = session.status === "ready" ? session.persona.user_id : null;
  const wallet = useResource(
    userId ? `${userId}:${refreshTick}` : null,
    () => loadWallet(userId!),
  );

  useEffect(() => {
    if (session.status === "none") router.replace("/");
  }, [session.status, router]);

  const closePin = useCallback(() => {
    setPinMode(null);
    setPinError(null);
  }, []);

  useEffect(() => {
    if (countdown <= 0) return;
    const timer = setTimeout(() => setCountdown((c) => c - 1), 1000);
    return () => clearTimeout(timer);
  }, [countdown]);

  if (session.status !== "ready") {
    return (
      <div className="flex flex-col gap-4 px-5 pt-6" aria-busy="true">
        <SkeletonBlock className="h-12" />
        <SkeletonBlock className="h-56" />
      </div>
    );
  }

  const { persona } = session;
  const currentBalance = wallet.status === "ready" ? wallet.data.balance : 0;

  async function handleInspect(e: FormEvent) {
    e.preventDefault();
    const numeric = Number(amount);
    if (!recipientName.trim() || !recipientAccount.trim() || !Number.isFinite(numeric) || numeric <= 0) {
      setError("Vui lòng nhập đầy đủ người nhận, số tài khoản và số tiền hợp lệ.");
      return;
    }
    if (wallet.status === "ready" && numeric > currentBalance) {
      setError(
        `Số dư khả dụng của bạn không đủ. Bạn hiện có ${formatVND(currentBalance)}. Hãy rút tiền từ heo đất để tiếp tục.`,
      );
      return;
    }

    setError(null);
    setDoneMsg(null);
    setChecking(true);
    try {
      // Quét trước: chỉ gửi nội dung người dùng nhập (không tự gắn "chuyển vào STK"), rồi mới tạo lệnh
      const scam = await checkScam(
        note.trim(),
        {
          recipientName: recipientName.trim(),
          recipientAccount: recipientAccount.trim(),
          amount: Math.round(numeric),
        },
        persona.user_id,
      );
      const action = await createTransfer(persona.user_id, {
        amount: Math.round(numeric),
        recipient_name: recipientName.trim(),
        recipient_account: recipientAccount.trim(),
        note: note.trim() || null,
      });
      const level: ActionLevel = action.level === "A" ? "B" : action.level;

      setReview({
        level,
        action,
        scam,
        recipientName: recipientName.trim(),
        recipientAccount: recipientAccount.trim(),
        amount: Math.round(numeric),
        note: note.trim(),
      });
      setReasonC("");
      setInputCodeC("");
      const waitMs = action.confirm_after ? Date.parse(action.confirm_after) - Date.now() : 0;
      setCountdown(level === "C" ? Math.max(0, Math.ceil(waitMs / 1000)) : 0);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không kết nối được Scam Guard.");
    } finally {
      setChecking(false);
    }
  }

  const expectedCodeC = review?.action.confirm_code ?? "";
  const formReady =
    review !== null &&
    review.level !== "D" &&
    !(
      review.level === "C" &&
      (countdown > 0 || !reasonC.trim() || inputCodeC.trim() !== expectedCodeC)
    );

  async function handleConfirm() {
    if (!review || !formReady) return;
    if (wallet.status === "ready" && review.amount > currentBalance) {
      setError(
        `Số dư khả dụng của bạn không đủ. Bạn hiện có ${formatVND(currentBalance)}. Hãy rút tiền từ heo đất để tiếp tục.`,
      );
      return;
    }
    setError(null);
    try {
      const status = await getPinStatus(persona.user_id);
      setPinError(null);
      setPinMode(status.pin_set ? "verify" : "set");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không kết nối được máy chủ.");
    }
  }

  async function handlePin(pin: string) {
    if (!review) return;
    setPinBusy(true);
    setPinError(null);
    let pinIsSet = pinMode === "verify";
    try {
      if (!pinIsSet) {
        await setPin(persona.user_id, pin);
        pinIsSet = true;
      }
      const result = await confirmAction(persona.user_id, review.action.action_id, {
        pin,
        reason_vi: review.level === "C" ? reasonC.trim() : undefined,
        confirm_code: review.level === "C" ? inputCodeC.trim() : undefined,
      });
      // Ví trên web vẫn là dữ liệu demo cục bộ: ghi lại để số dư và lịch sử cập nhật
      recordTransfer(persona.user_id, {
        recipientName: review.recipientName,
        recipientAccount: review.recipientAccount,
        amount: review.amount,
        note: review.note,
        level: review.level === "C" ? "C" : "B",
      });
      setRefreshTick((t) => t + 1);
      setDoneMsg(`${result.message_vi} Người nhận: ${review.recipientName}.`);
      setReview(null);
      closePin();
    } catch (err) {
      const code = err instanceof ApiError ? err.code : undefined;
      const message = err instanceof Error ? err.message : "Không kết nối được máy chủ.";
      if (code && PIN_ERRORS.has(code)) {
        // Sai PIN, bị khóa, hoặc PIN mới không hợp lệ: giữ ô PIN mở và báo lỗi
        setPinMode(pinIsSet ? "verify" : "set");
        setPinError(message);
      } else {
        // Hết hạn, bị chặn khi kiểm tra lại, đã dùng...: đóng ô PIN, báo trên trang
        closePin();
        setError(message);
        if (code && ENDED.has(code)) setReview(null);
      }
    } finally {
      setPinBusy(false);
    }
  }

  // Giọng nói chỉ điền form: người dùng vẫn phải bấm Kiểm tra, rồi qua mức A–D và PIN
  function handleVoiceDraft(draft: VoiceDraft) {
    if (review) handleCancel();
    setDoneMsg(null);
    setError(null);
    // Câu mới thay cả form, để tên người này không đi kèm số tài khoản của người trước
    setRecipientName(draft.recipient_name ?? "");
    setRecipientAccount(draft.recipient_account ?? "");
    setAmount(draft.amount ? String(draft.amount) : "");
    setNote(draft.note ?? "");
  }

  function handleCancel() {
    if (review && review.action.status === "pending") {
      cancelAction(persona.user_id, review.action.action_id).catch(() => undefined);
    }
    setReview(null);
  }

  return (
    <div className="flex-1 overflow-y-auto bg-canvas px-4 pb-8 pt-6">
      <div className="mb-4 flex items-center gap-3">
        <Link
          href="/wallet"
          className="inline-flex h-9 items-center rounded-full border border-hairline bg-white px-3.5 text-[13px] font-medium text-ink"
        >
          {en ? "← Overview" : "← Tổng quan"}
        </Link>
        <h1 className="font-display text-[20px] font-bold text-ink">
          {en ? "Safe Money Transfer" : "Chuyển tiền an toàn"}
        </h1>
      </div>

      <p className="mb-3 text-[12px] text-muted">
        {en ? "Available wallet balance:" : "Số dư ví khả dụng:"}{" "}
        <strong className="text-ink">{formatVND(currentBalance)}</strong>
      </p>

      {doneMsg ? (
        <p className="mb-4 rounded-[14px] bg-success-soft px-4 py-3 text-[13px] font-medium text-success">
          ✓ {doneMsg}
        </p>
      ) : null}

      <VoiceCommand userId={persona.user_id} onDraft={handleVoiceDraft} />

      <form
        onSubmit={handleInspect}
        className="flex flex-col gap-3 rounded-[20px] border border-hairline bg-white p-4 shadow-sm"
      >
        <div>
          <label className="mb-1 block text-[12px] font-medium text-ink">
            {en ? "Recipient name" : "Tên người nhận"}
          </label>
          <input
            type="text"
            value={recipientName}
            onChange={(e) => setRecipientName(e.target.value)}
            placeholder={en ? "e.g. John Doe" : "Ví dụ: Nguyễn Văn A"}
            className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
          />
        </div>

        <div>
          <label className="mb-1 block text-[12px] font-medium text-ink">
            {en ? "Account number" : "Số tài khoản"}
          </label>
          <input
            type="text"
            value={recipientAccount}
            onChange={(e) => setRecipientAccount(e.target.value)}
            placeholder={en ? "e.g. 0123456789" : "Ví dụ: 0123456789"}
            className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
          />
        </div>

        <div>
          <label className="mb-1 block text-[12px] font-medium text-ink">
            {en ? "Amount (VND)" : "Số tiền (VND)"}
          </label>
          <input
            type="number"
            min={1000}
            step={1}
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
          />
        </div>

        <div>
          <label className="mb-1 block text-[12px] font-medium text-ink">
            {en ? "Transfer note" : "Nội dung chuyển tiền"}
          </label>
          <input
            type="text"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder={
              en
                ? "e.g. Lunch money, or test '5-minute loan processing fee'"
                : "Ví dụ: Tiền ăn trưa, hoặc thử 'Chuyển phí hồ sơ vay 5 phút'"
            }
            className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
          />
        </div>

        <button
          type="button"
          onClick={() => {
            setRecipientName("Cty Vay Nhanh 247");
            setRecipientAccount("9988776655");
            setAmount("500000");
            setNote("Chuyển phí hồ sơ giải ngân vay duyệt trong 5 phút");
          }}
          className="self-start text-[12px] font-medium text-rose-deep underline"
        >
          {en
            ? "Fill Chi scam scenario (Level D — blocked)"
            : "Điền mẫu kịch bản Chi (Mức D — chặn lừa đảo)"}
        </button>

        <button
          type="submit"
          disabled={checking}
          className="mt-1 inline-flex h-11 w-full items-center justify-center rounded-full bg-rose text-[14px] font-semibold text-white disabled:opacity-60"
        >
          {checking ? "Đang quét Scam Guard..." : "Kiểm tra & Chuyển tiền"}
        </button>
      </form>

      {error ? (
        <div className="mt-3 flex flex-col gap-2">
          <ErrorNote message={error} />
          {error.includes("heo đất") ? (
            <Link
              href="/goal"
              className="inline-flex h-9 self-start items-center rounded-full bg-blush-50 border border-rose px-3.5 text-[12px] font-semibold text-rose-deep"
            >
              🐷 Rút tiền từ heo đất ngay ›
            </Link>
          ) : null}
        </div>
      ) : null}

      {/* Policy Level B / C / D Review */}
      {review ? (
        <section
          role={review.level === "D" ? "alert" : "region"}
          className={`mt-4 rounded-[20px] border p-4 shadow-sm ${
            review.level === "D"
              ? "border-danger/40 bg-[#fff0f2]"
              : "border-hairline bg-white"
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-[15px] font-bold text-ink">
              {review.level === "D"
                ? "⛔ Giao dịch bị chặn (Mức D)"
                : review.level === "C"
                  ? "⚠️ Cần xác nhận kỹ (Mức C)"
                  : "Xác nhận chuyển tiền (Mức B)"}
            </h2>
            <Badge
              tone={
                review.level === "D"
                  ? "rose"
                  : review.level === "C"
                    ? "warning"
                    : "success"
              }
            >
              Mức {review.level}
            </Badge>
          </div>

          {!(review.level === "D" && review.scam.risk === "low") ? (
            <p className="mt-2 text-[13px] text-ink">
              {review.scam.check_id === "sc_empty"
                ? "Chưa phát hiện dấu hiệu rủi ro. Vui lòng kiểm tra kỹ thông tin người nhận trước khi xác nhận bằng PIN."
                : review.scam.advice_vi}
            </p>
          ) : null}

          {/* Lý do cụ thể từ hệ thống kiểm soát rủi ro (server policy) */}
          {review.action.reasons_vi && review.action.reasons_vi.length > 0 ? (
            <div className="mt-2.5 rounded-[12px] border border-danger/25 bg-white p-3">
              <p className="text-[12px] font-bold text-ink">
                {review.level === "D"
                  ? "Lý do cụ thể giao dịch bị chặn:"
                  : "Lý do cần xác nhận thêm:"}
              </p>
              <ul className="mt-1.5 flex flex-col gap-1 text-[12px] text-body">
                {review.action.reasons_vi.map((reason, idx) => (
                  <li key={idx} className="flex items-start gap-1.5">
                    <span className="font-bold text-danger">•</span>
                    <span>{reason}</span>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          {review.scam.signals.length > 0 ? (
            <div className="mt-2.5">
              <p className="mb-1.5 text-[12px] font-bold text-danger">
                Dấu hiệu phát hiện trong nội dung:
              </p>
              <ul className="flex flex-col gap-1.5">
                {review.scam.signals.map((sig, i) => (
                  <li
                    key={`${sig.code}_${i}`}
                    className="rounded-[10px] border border-danger/20 bg-white px-3 py-2 text-[12px]"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-danger">“{sig.quote}”</span>
                      <span className="shrink-0 rounded-full bg-canvas px-2 py-0.5 text-[10px] font-medium text-muted border border-hairline">
                        {sig.source === "llm" ? "AI phát hiện" : "Quy tắc"}
                      </span>
                    </div>
                    <p className="mt-0.5 text-body">{sig.reason_vi}</p>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          {review.level === "D" ? (
            <div className="mt-3 flex flex-col gap-2">
              <p className="rounded-[12px] bg-white px-3 py-2 text-[12px] font-semibold text-danger">
                Alune đã chặn nút tiếp tục để bảo vệ tài khoản của bạn.
              </p>
              <div className="flex flex-wrap gap-2">
                <Link
                  href="/credit"
                  className="rounded-full border border-hairline-strong bg-white px-3.5 py-2 text-[12px] font-semibold text-ink"
                >
                  Xem hạn mức hợp pháp
                </Link>
                <button
                  type="button"
                  onClick={() => setReview(null)}
                  className="rounded-full bg-rose px-3.5 py-2 text-[12px] font-semibold text-white"
                >
                  Huỷ giao dịch
                </button>
              </div>
            </div>
          ) : (
            <div className="mt-3 flex flex-col gap-3">
              {review.level === "C" ? (
                <div className="flex flex-col gap-2.5">
                  <div>
                    <label className="mb-1 block text-[12px] font-medium text-ink">
                      Bạn chuyển khoản này để làm gì? (bắt buộc với Mức C):
                    </label>
                    <input
                      type="text"
                      value={reasonC}
                      onChange={(e) => setReasonC(e.target.value)}
                      placeholder="Ví dụ: Đóng học phí / gửi người thân..."
                      className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-[12px] font-medium text-ink">
                      Nhập mã xác nhận giả lập{" "}
                      <span className="rounded bg-blush-50 px-1.5 py-0.5 font-mono font-bold text-rose-deep">
                        {expectedCodeC}
                      </span>
                    </label>
                    <input
                      type="text"
                      inputMode="numeric"
                      maxLength={6}
                      value={inputCodeC}
                      onChange={(e) => setInputCodeC(e.target.value)}
                      placeholder="Nhập 6 chữ số ở trên"
                      className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 font-mono text-[13px] tracking-widest text-ink outline-none focus:border-rose"
                    />
                  </div>
                </div>
              ) : null}

              <div className="grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  onClick={handleCancel}
                  className="h-11 rounded-full border border-hairline-strong bg-white text-[13px] font-semibold text-ink"
                >
                  Huỷ
                </button>
                <button
                  type="button"
                  onClick={handleConfirm}
                  disabled={!formReady}
                  className="h-11 rounded-full bg-rose text-[13px] font-semibold text-white disabled:opacity-50"
                >
                  {review.level === "C" && countdown > 0
                    ? `Chờ ${countdown}s để xác nhận`
                    : "Xác nhận bằng PIN"}
                </button>
              </div>
            </div>
          )}
        </section>
      ) : null}

      {review && pinMode ? (
        <PinPad
          key={`${pinMode}:${pinError ?? ""}`}
          mode={pinMode}
          summary={`Chuyển ${formatVND(review.amount)} tới ${review.recipientName}`}
          busy={pinBusy}
          error={pinError}
          onSubmit={handlePin}
          onCancel={closePin}
        />
      ) : null}
    </div>
  );
}
