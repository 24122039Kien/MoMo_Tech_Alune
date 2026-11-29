"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { Badge, ErrorNote, SkeletonBlock } from "@/components/ui";
import { recordTransfer } from "@/lib/actions";
import { checkScam, type ScamResult } from "@/lib/api";
import { loadWallet } from "@/lib/data";
import { formatVND } from "@/lib/format";
import { usePersona } from "@/lib/session";
import { useResource } from "@/lib/useResource";

type ActionLevel = "B" | "C" | "D";

interface ReviewState {
  level: ActionLevel;
  scam: ScamResult;
  recipientName: string;
  recipientAccount: string;
  amount: number;
  note: string;
}

export default function TransferPage() {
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
  const [expectedCodeC, setExpectedCodeC] = useState("");
  const [inputCodeC, setInputCodeC] = useState("");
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

    setError(null);
    setDoneMsg(null);
    setChecking(true);
    try {
      const scam = await checkScam(note.trim(), {
        recipientName: recipientName.trim(),
        recipientAccount: recipientAccount.trim(),
        amount: Math.round(numeric),
      });

      let level: ActionLevel = "B";
      if (scam.risk === "high") {
        level = "D";
      } else if (scam.risk === "medium" || numeric > 2_000_000) {
        level = "C";
      }

      setReview({
        level,
        scam,
        recipientName: recipientName.trim(),
        recipientAccount: recipientAccount.trim(),
        amount: Math.round(numeric),
        note: note.trim(),
      });
      setReasonC("");
      setInputCodeC("");
      setExpectedCodeC(
        level === "C" ? String(1000 + Math.floor(Math.random() * 9000)) : "",
      );
      setCountdown(level === "C" ? 10 : 0);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không kết nối được Scam Guard.");
    } finally {
      setChecking(false);
    }
  }

  function handleConfirm() {
    if (!review || review.level === "D") return;
    if (
      review.level === "C" &&
      (countdown > 0 || !reasonC.trim() || inputCodeC.trim() !== expectedCodeC)
    ) {
      return;
    }
    if (wallet.status === "ready" && review.amount > currentBalance) {
      setError(
        `Số dư ví khả dụng không đủ (hiện còn ${formatVND(currentBalance)}).`,
      );
      return;
    }

    recordTransfer(persona.user_id, {
      recipientName: review.recipientName,
      recipientAccount: review.recipientAccount,
      amount: review.amount,
      note: review.note,
      level: review.level,
    });
    setRefreshTick((t) => t + 1);
    setDoneMsg(
      `Đã ghi nhận chuyển ${formatVND(review.amount)} tới ${review.recipientName} (mô phỏng · Mức ${review.level}).`,
    );
    setReview(null);
  }

  return (
    <div className="flex-1 overflow-y-auto bg-canvas px-4 pb-8 pt-6">
      <div className="mb-4 flex items-center gap-3">
        <Link
          href="/wallet"
          className="inline-flex h-9 items-center rounded-full border border-hairline bg-white px-3.5 text-[13px] font-medium text-ink"
        >
          ← Tổng quan
        </Link>
        <h1 className="font-display text-[20px] font-bold text-ink">
          Chuyển tiền an toàn
        </h1>
      </div>

      <p className="mb-3 text-[12px] text-muted">
        Số dư ví khả dụng:{" "}
        <strong className="text-ink">{formatVND(currentBalance)}</strong>
      </p>

      {doneMsg ? (
        <p className="mb-4 rounded-[14px] bg-success-soft px-4 py-3 text-[13px] font-medium text-success">
          ✓ {doneMsg}
        </p>
      ) : null}

      <form
        onSubmit={handleInspect}
        className="flex flex-col gap-3 rounded-[20px] border border-hairline bg-white p-4 shadow-sm"
      >
        <div>
          <label className="mb-1 block text-[12px] font-medium text-ink">
            Tên người nhận
          </label>
          <input
            type="text"
            value={recipientName}
            onChange={(e) => setRecipientName(e.target.value)}
            placeholder="Ví dụ: Nguyễn Văn A"
            className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
          />
        </div>

        <div>
          <label className="mb-1 block text-[12px] font-medium text-ink">
            Số tài khoản
          </label>
          <input
            type="text"
            value={recipientAccount}
            onChange={(e) => setRecipientAccount(e.target.value)}
            placeholder="Ví dụ: 0123456789"
            className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
          />
        </div>

        <div>
          <label className="mb-1 block text-[12px] font-medium text-ink">
            Số tiền (VND)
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
            Nội dung chuyển tiền
          </label>
          <input
            type="text"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Ví dụ: Tiền ăn trưa, hoặc thử 'Chuyển phí hồ sơ vay 5 phút'"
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
          Điền mẫu kịch bản Chi (Mức D — chặn lừa đảo)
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
        <div className="mt-3">
          <ErrorNote message={error} />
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

          <p className="mt-2 text-[13px] text-ink">{review.scam.advice_vi}</p>

          {review.scam.signals.length > 0 ? (
            <ul className="mt-2.5 flex flex-col gap-1.5">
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
                      maxLength={4}
                      value={inputCodeC}
                      onChange={(e) => setInputCodeC(e.target.value)}
                      placeholder="Nhập 4 chữ số ở trên"
                      className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 font-mono text-[13px] tracking-widest text-ink outline-none focus:border-rose"
                    />
                  </div>
                </div>
              ) : null}

              <div className="grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  onClick={() => setReview(null)}
                  className="h-11 rounded-full border border-hairline-strong bg-white text-[13px] font-semibold text-ink"
                >
                  Huỷ
                </button>
                <button
                  type="button"
                  onClick={handleConfirm}
                  disabled={
                    review.level === "C" &&
                    (countdown > 0 ||
                      !reasonC.trim() ||
                      inputCodeC.trim() !== expectedCodeC)
                  }
                  className="h-11 rounded-full bg-rose text-[13px] font-semibold text-white disabled:opacity-50"
                >
                  {review.level === "C" && countdown > 0
                    ? `Chờ ${countdown}s để xác nhận`
                    : "Xác nhận chuyển"}
                </button>
              </div>
            </div>
          )}
        </section>
      ) : null}
    </div>
  );
}
