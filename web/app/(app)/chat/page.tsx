"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { PinPad } from "@/components/PinPad";
import { Badge, SkeletonBlock } from "@/components/ui";
import { TransactionRow } from "@/components/wallet/TransactionRow";
import {
  addSimulatedPiggy,
  recordInstallment,
  removeSimulatedPiggy,
} from "@/lib/actions";
import {
  ApiError,
  cancelAction,
  confirmAction,
  createInstallmentAction,
  getPinStatus,
  sendChat,
  setPin,
  type ChatCard,
  type ChatResponse,
  type CreditResult,
  type Decision,
  type EvidenceItem,
  type PendingAction,
  type PlanOption,
  type ScamResult,
  type WhatIfPath,
} from "@/lib/api";
import { CATEGORY_LABEL } from "@/lib/categories";
import { loadTransactions } from "@/lib/data";
import { removeRecord, saveRecord } from "@/lib/records";
import { formatVND } from "@/lib/format";
import { usePersona } from "@/lib/session";
import type { Category } from "@/lib/types";
import { useResource } from "@/lib/useResource";

interface QuickExpenseDraft {
  kind: "expense" | "income";
  amount: number;
  counterparty: string;
  category: Category;
  recordedTxId?: string;
}

function parseQuickTransaction(text: string): QuickExpenseDraft | null {
  const lower = text.toLowerCase();
  // Không kích hoạt khi đang hỏi mua trả góp hoặc kiểm tra lừa đảo
  if (
    /trả góp|được không|duyệt|phí hồ sơ|stk|lừa đảo|vay|tín dụng|hạn mức/.test(
      lower,
    )
  ) {
    return null;
  }
  const hasAction =
    /(vừa|mới|đã|chi|ăn|uống|cà phê|cafe|trà sữa|mua|đổ xăng|grab|be|xem phim|nhận lương|lương|mẹ gửi|bố gửi)/.test(
      lower,
    );
  if (!hasAction) return null;

  const match = lower.match(/(\d+(?:[.,]\d+)?)\s*(triệu|tr|k|nghìn|ngàn|đ|vnd)?\b/);
  if (!match) return null;
  const rawNum = Number(match[1].replace(",", "."));
  const unit = match[2] ?? "";
  let amount = rawNum;
  if (unit === "triệu" || unit === "tr") amount = rawNum * 1_000_000;
  else if (unit === "k" || unit === "nghìn" || unit === "ngàn") amount = rawNum * 1_000;
  amount = Math.round(amount);
  if (!Number.isFinite(amount) || amount < 1000 || amount > 50_000_000) return null;

  const isIncome = /(nhận lương|lương|mẹ gửi|bố gửi|gia đình gửi|thưởng|nhận tiền)/.test(
    lower,
  );
  let category: Category = isIncome ? "income_parttime" : "other";
  let label = isIncome ? "Khoản thu mới" : "Khoản chi mới";

  if (isIncome) {
    if (/mẹ|bố|gia đình/.test(lower)) {
      category = "income_family";
      label = "Gia đình gửi";
    } else {
      category = "income_parttime";
      label = "Lương làm thêm";
    }
  } else if (/ăn|uống|cà phê|cafe|trà sữa|bún|phở|cơm/.test(lower)) {
    category = "food";
    label = /cà phê|cafe/.test(lower)
      ? "Cà phê"
      : /trà sữa/.test(lower)
        ? "Trà sữa"
        : "Ăn uống";
  } else if (/grab|be|xăng|xe buýt|đi lại/.test(lower)) {
    category = "transport";
    label = "Di chuyển";
  } else if (/phim|game|giải trí|du lịch/.test(lower)) {
    category = "entertainment";
    label = "Giải trí";
  } else if (/mua|sách|áo|quần|giày/.test(lower)) {
    category = "shopping";
    label = "Mua sắm";
  }

  return { kind: isIncome ? "income" : "expense", amount, counterparty: label, category };
}

interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  text: string;
  response?: ChatResponse;
  quickDraft?: QuickExpenseDraft;
  error?: string;
}

interface PendingLevelB {
  optionId: string;
  title: string;
  monthlyPayment: number;
  months: number;
  totalCost: number;
  action: PendingAction;
}

const PIN_ERRORS = new Set(["wrong_pin", "pin_locked", "pin_format", "pin_too_easy", "pin_not_set"]);
const ACTION_ENDED = new Set(["expired", "blocked", "already_used", "needs_strong_confirm", "not_found"]);

interface UndoBanner {
  kind: "piggy" | "tx";
  targetId: string;
  label: string;
  secondsLeft: number;
}

const SCAM_SAMPLE =
  "Kiểm tra tin nhắn này giúp mình: Vay duyệt trong 5 phút không cần thẩm định, chuyển phí hồ sơ 500k vào STK cá nhân để giải ngân ngay";

export default function ChatPage() {
  const session = usePersona();
  const router = useRouter();
  const [messages, setMessages] = useState<ChatTurn[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [conversationId, setConversationId] = useState<string | undefined>(undefined);

  // Evidence Drawer (UI-03)
  const [activeEvidence, setActiveEvidence] = useState<EvidenceItem | null>(null);

  // Level B confirm modal (An: Chọn trả góp -> xác nhận qua /api/actions + PinPad)
  const [pendingB, setPendingB] = useState<PendingLevelB | null>(null);
  const [pinMode, setPinMode] = useState<"set" | "verify" | null>(null);
  const [pinBusy, setPinBusy] = useState(false);
  const [pinErr, setPinErr] = useState<string | null>(null);
  const [actionErr, setActionErr] = useState<string | null>(null);
  const [confirmedNote, setConfirmedNote] = useState<string | null>(null);

  const closePin = useCallback(() => {
    setPinMode(null);
    setPinErr(null);
  }, []);

  // Level A undo toast (Bình: Tạo heo đất -> Hoàn tác 10s)
  const [undoBanner, setUndoBanner] = useState<UndoBanner | null>(null);

  const bottomRef = useRef<HTMLDivElement | null>(null);
  const userId = session.status === "ready" ? session.persona.user_id : null;
  const txs = useResource(userId, loadTransactions);

  useEffect(() => {
    if (session.status === "none") router.replace("/");
  }, [session.status, router]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  useEffect(() => {
    if (!undoBanner) return;
    if (undoBanner.secondsLeft <= 0) {
      setUndoBanner(null);
      return;
    }
    const timer = setTimeout(() => {
      setUndoBanner((prev) =>
        prev ? { ...prev, secondsLeft: prev.secondsLeft - 1 } : null,
      );
    }, 1000);
    return () => clearTimeout(timer);
  }, [undoBanner]);

  if (session.status !== "ready") {
    return (
      <div className="flex flex-col gap-4 px-5 pt-6" aria-busy="true">
        <SkeletonBlock className="h-12" />
        <SkeletonBlock className="h-48" />
      </div>
    );
  }

  const { persona } = session;
  const suggestions = [...persona.suggested_questions, SCAM_SAMPLE];

  async function handleSend(rawText: string) {
    const text = rawText.trim();
    if (!text || sending) return;

    const quickDraft = parseQuickTransaction(text);
    setMessages((prev) => [
      ...prev,
      { id: `u_${Date.now()}`, role: "user", text },
    ]);
    setInput("");
    setSending(true);

    try {
      const res = await sendChat(persona.user_id, text, conversationId);
      setConversationId(res.conversation_id);
      const combinedText =
        res.answer_blocks.map((b) => b.text).join("\n\n") ||
        res.recommendation?.title_vi ||
        "Alune đã nhận được câu hỏi của bạn.";
      setMessages((prev) => [
        ...prev,
        {
          id: `a_${Date.now()}`,
          role: "assistant",
          text: combinedText,
          response: res,
          quickDraft: quickDraft ?? undefined,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `e_${Date.now()}`,
          role: "assistant",
          text: "",
          error:
            err instanceof Error
              ? err.message
              : "Không kết nối được backend AI. Hãy đảm bảo backend đang chạy.",
        },
      ]);
    } finally {
      setSending(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    void handleSend(input);
  }

  function handleCreatePiggyLevelA(goalName: string, goalAmount: number) {
    const created = addSimulatedPiggy(persona.user_id, goalName, goalAmount);
    setUndoBanner({
      kind: "piggy",
      targetId: created.piggy_id,
      label: `Đã tạo heo đất "${created.goal_name}" (Mức A)`,
      secondsLeft: 10,
    });
  }

  async function handleRecordQuickTx(turnId: string, draft: QuickExpenseDraft) {
    const signed = draft.kind === "income" ? draft.amount : -draft.amount;
    setActionErr(null);
    let txId: string;
    try {
      txId = await saveRecord(persona.user_id, {
        amount: signed,
        category: draft.category,
        counterparty: draft.counterparty,
        note: "Ghi nhanh qua AI Chat",
        // Như tài khoản tự tạo (lưu trong trình duyệt): ghi nhanh luôn tính vào số dư ví
        source: "wallet",
      });
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Không ghi được giao dịch.");
      return;
    }
    setMessages((prev) =>
      prev.map((m) =>
        m.id === turnId && m.quickDraft
          ? { ...m, quickDraft: { ...m.quickDraft, recordedTxId: txId } }
          : m,
      ),
    );
    setUndoBanner({
      kind: "tx",
      targetId: txId,
      label: `Đã ghi ${draft.counterparty} ${formatVND(draft.amount)} (Mức A)`,
      secondsLeft: 10,
    });
  }

  function handleUndoPiggy() {
    if (!undoBanner) return;
    if (undoBanner.kind === "piggy") {
      removeSimulatedPiggy(persona.user_id, undoBanner.targetId);
      setConfirmedNote("Đã hoàn tác việc tạo heo đất.");
    } else {
      removeRecord(persona.user_id, undoBanner.targetId).catch(() =>
        setActionErr("Không hoàn tác được, bạn xóa ở màn Giao dịch nhé."),
      );
      setConfirmedNote("Đã hoàn tác giao dịch vừa ghi.");
    }
    setUndoBanner(null);
    setTimeout(() => setConfirmedNote(null), 3000);
  }

  async function handleSelectInstallment(opt: PlanOption) {
    setActionErr(null);
    const principal = Math.max(1, opt.total_cost - (opt.fee ?? 0));
    try {
      const action = await createInstallmentAction(persona.user_id, {
        amount: principal,
        option_id: opt.option_id,
        item: opt.title_vi,
      });
      setPendingB({
        optionId: opt.option_id,
        title: opt.title_vi,
        monthlyPayment: opt.monthly_payment,
        months: opt.months,
        totalCost: opt.total_cost,
        action,
      });
    } catch (err) {
      setActionErr(
        err instanceof Error ? err.message : "Không tạo được lệnh trả góp trên máy chủ.",
      );
    }
  }

  async function handleOpenInstallmentPin() {
    if (!pendingB) return;
    setActionErr(null);
    try {
      const status = await getPinStatus(persona.user_id);
      setPinErr(null);
      setPinMode(status.pin_set ? "verify" : "set");
    } catch (err) {
      setActionErr(
        err instanceof Error ? err.message : "Không kiểm tra được trạng thái PIN.",
      );
    }
  }

  async function handleInstallmentPin(pin: string) {
    if (!pendingB) return;
    setPinBusy(true);
    setPinErr(null);
    let pinIsSet = pinMode === "verify";
    try {
      if (!pinIsSet) {
        await setPin(persona.user_id, pin);
        pinIsSet = true;
      }
      const res = await confirmAction(persona.user_id, pendingB.action.action_id, { pin });
      recordInstallment(persona.user_id, {
        title: pendingB.title,
        monthlyPayment: pendingB.monthlyPayment,
        months: pendingB.months,
        totalCost: pendingB.totalCost,
      });
      setPendingB(null);
      closePin();
      setConfirmedNote(res.message_vi || `Đã xác thực PIN và ghi nhận "${pendingB.title}" (Mức B).`);
      setTimeout(() => setConfirmedNote(null), 4000);
    } catch (err) {
      const code = err instanceof ApiError ? err.code : undefined;
      const message = err instanceof Error ? err.message : "Không kết nối được máy chủ.";
      if (code && PIN_ERRORS.has(code)) {
        setPinMode(pinIsSet ? "verify" : "set");
        setPinErr(message);
      } else {
        closePin();
        setActionErr(message);
        if (code && ACTION_ENDED.has(code)) setPendingB(null);
      }
    } finally {
      setPinBusy(false);
    }
  }

  function handleCancelPendingB() {
    if (pendingB && pendingB.action.status === "pending") {
      cancelAction(persona.user_id, pendingB.action.action_id).catch(() => undefined);
    }
    setPendingB(null);
    closePin();
  }

  function renderCard(card: ChatCard, idx: number) {
    if (card.type === "scam_alert") {
      const data = card.data as unknown as ScamResult;
      const isHigh = data.risk === "high";
      return (
        <div
          key={`card_${idx}`}
          role="alert"
          className={`mt-3 rounded-[14px] border p-3.5 ${
            isHigh
              ? "border-danger/40 bg-[#fff0f2]"
              : "border-warning/30 bg-warning-soft/50"
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <p className="text-[13px] font-bold text-danger">
              {isHigh ? "⛔ Chặn giao dịch — Mức D" : "⚠️ Cảnh báo rủi ro"}
            </p>
            <Badge tone={isHigh ? "rose" : "warning"}>
              {isHigh ? "Rủi ro CAO" : "Cảnh giác"} ({Math.round((data.score ?? 0) * 100)}%)
            </Badge>
          </div>
          <p className="mt-1.5 text-[12px] leading-relaxed text-ink">
            {data.advice_vi}
          </p>

          {data.signals && data.signals.length > 0 ? (
            <ul className="mt-2 flex flex-col gap-1.5">
              {data.signals.slice(0, 4).map((sig, i) => (
                <li
                  key={`${sig.code}_${i}`}
                  className="rounded-[10px] border border-danger/20 bg-white px-2.5 py-1.5 text-[11px]"
                >
                  <span className="font-semibold text-danger">“{sig.quote}”</span>
                  <span className="text-body"> — {sig.reason_vi}</span>
                </li>
              ))}
            </ul>
          ) : null}

          {isHigh ? (
            <div className="mt-2.5 rounded-[10px] bg-white/80 px-2.5 py-2 text-[11px] font-medium text-danger">
              Không có nút tiếp tục chuyển tiền vì phát hiện dấu hiệu lừa đảo nghiêm trọng.
            </div>
          ) : null}

          <div className="mt-2.5 flex flex-wrap gap-1.5">
            <Link
              href="/credit"
              className="rounded-full border border-hairline-strong bg-white px-3 py-1 text-[11px] font-semibold text-ink"
            >
              Xem hạn mức hợp pháp
            </Link>
            <Link
              href="/plan"
              className="rounded-full border border-hairline-strong bg-white px-3 py-1 text-[11px] font-semibold text-ink"
            >
              Lập kế hoạch an toàn
            </Link>
          </div>
        </div>
      );
    }

    if (card.type === "credit_readiness") {
      const credit = card.data as unknown as CreditResult;
      return (
        <div
          key={`card_${idx}`}
          className="mt-3 rounded-[14px] border border-hairline bg-canvas p-3.5"
        >
          <div className="flex items-center justify-between gap-2">
            <span className="text-[12px] font-bold text-ink">
              Mức sẵn sàng tín dụng
            </span>
            <Badge tone={credit.tier === "T0" ? "warning" : "success"}>
              Bậc {credit.tier} · {credit.scorecard_points} điểm
            </Badge>
          </div>
          {credit.factors && credit.factors.length > 0 ? (
            <ul className="mt-2 flex flex-col gap-1 text-[11px] text-body">
              {credit.factors.slice(0, 3).map((f) => (
                <li key={f.evidence_id}>
                  <span
                    className={
                      f.direction === "+"
                        ? "font-bold text-success"
                        : "font-bold text-danger"
                    }
                  >
                    {f.direction === "+" ? "+ " : "− "}
                  </span>
                  {f.sentence_vi}
                </li>
              ))}
            </ul>
          ) : null}
          <Link
            href="/credit"
            className="mt-2 inline-block text-[11px] font-semibold text-rose-deep"
          >
            Xem chi tiết điểm tín dụng ›
          </Link>
        </div>
      );
    }

    if (card.type === "plan_compare") {
      const payload = card.data as { decision?: Decision; options?: PlanOption[] };
      const options = payload.options ?? [];
      return (
        <div
          key={`card_${idx}`}
          className="mt-3 rounded-[14px] border border-hairline bg-canvas p-3.5"
        >
          <p className="mb-2 text-[12px] font-bold text-ink">
            So sánh phương án ({options.length})
          </p>
          <div className="flex flex-col gap-2">
            {options.map((opt) => (
              <div
                key={opt.option_id}
                className="rounded-[12px] border border-hairline bg-white p-2.5 text-[12px]"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-ink">{opt.title_vi}</span>
                  <Badge tone={opt.affordable ? "success" : "warning"}>
                    {opt.affordable ? "Phù hợp" : "Áp lực cao"}
                  </Badge>
                </div>
                <p className="mt-1 text-[11px] text-muted">
                  {opt.monthly_payment > 0
                    ? `${formatVND(opt.monthly_payment)}/tháng · ${Math.round(opt.payment_to_min_income * 100)}% thu nhập min`
                    : "Không phát sinh khoản trả góp"}
                </p>

                {opt.type === "installment" && opt.affordable ? (
                  <button
                    type="button"
                    onClick={() => void handleSelectInstallment(opt)}
                    className="mt-2 inline-flex h-8 items-center rounded-full bg-rose px-3.5 text-[11px] font-semibold text-white"
                  >
                    Chọn {opt.title_vi} (Mức B)
                  </button>
                ) : null}

                {opt.type === "snpl" ? (
                  <button
                    type="button"
                    onClick={() =>
                      handleCreatePiggyLevelA(
                        `Tích lũy mua (${formatVND(opt.total_cost)})`,
                        Math.round(opt.total_cost * 0.3),
                      )
                    }
                    className="mt-2 inline-flex h-8 items-center rounded-full border border-rose bg-blush-50 px-3.5 text-[11px] font-semibold text-rose-deep"
                  >
                    Tạo heo đất tích lũy (Mức A)
                  </button>
                ) : null}
              </div>
            ))}
          </div>
        </div>
      );
    }

    if (card.type === "what_if") {
      const payload = card.data as { paths?: WhatIfPath[] };
      const paths = payload.paths ?? [];
      if (paths.length === 0) return null;
      const first = paths[0];
      return (
        <div
          key={`card_${idx}`}
          className="mt-3 rounded-[14px] border border-hairline bg-blush-50/70 p-3.5"
        >
          <p className="text-[12px] font-bold text-rose-deep">
            Lộ trình lên bậc {first.resulting_tier} ({first.weeks_needed} tuần)
          </p>
          <ul className="mt-1.5 flex flex-col gap-1 text-[11px] text-ink">
            {first.changes.map((c) => (
              <li key={c.feature}>✓ {c.action_vi}</li>
            ))}
          </ul>
          <button
            type="button"
            onClick={() =>
              handleCreatePiggyLevelA(
                `Lộ trình lên bậc ${first.resulting_tier}`,
                first.weeks_needed * 100_000,
              )
            }
            className="mt-2 inline-flex h-8 items-center rounded-full bg-rose px-3.5 text-[11px] font-semibold text-white"
          >
            Tạo heo đất theo lộ trình (Mức A)
          </button>
        </div>
      );
    }

    return null;
  }

  // Filter sample transactions for Evidence Drawer
  const drawerTxs = (() => {
    if (!activeEvidence || txs.status !== "ready") return [];
    const exact = txs.data.filter((t) => activeEvidence.tx_ids?.includes(t.tx_id));
    if (exact.length > 0) return exact;
    const id = activeEvidence.evidence_id.toLowerCase();
    if (id.includes("income")) return txs.data.filter((t) => t.amount > 0).slice(0, 6);
    if (id.includes("piggy")) return txs.data.filter((t) => t.category === "piggy_in").slice(0, 6);
    if (id.includes("bill")) return txs.data.filter((t) => t.category.startsWith("bill")).slice(0, 6);
    return txs.data.slice(0, 4);
  })();

  return (
    <div className="relative flex min-h-0 flex-1 flex-col bg-canvas">
      {/* Header */}
      <header className="flex items-center justify-between border-b border-hairline bg-white px-5 py-3.5">
        <div>
          <h1 className="font-display text-[18px] font-bold text-ink">
            Trò chuyện với Alune
          </h1>
          <p className="text-[11px] text-muted">
            Trợ lý AI kèm bằng chứng · Dữ liệu mô phỏng
          </p>
        </div>
      </header>

      {/* Level A Undo Toast / Confirmed Notice */}
      {undoBanner ? (
        <div className="mx-4 mt-3 flex items-center justify-between gap-2 rounded-[14px] bg-ink px-3.5 py-2.5 text-[12px] text-white shadow">
          <span className="truncate">{undoBanner.label}</span>
          <button
            type="button"
            onClick={handleUndoPiggy}
            className="shrink-0 rounded-full bg-rose px-3 py-1 text-[11px] font-semibold text-white"
          >
            Hoàn tác ({undoBanner.secondsLeft}s)
          </button>
        </div>
      ) : null}

      {confirmedNote ? (
        <div className="mx-4 mt-3 rounded-[14px] bg-success-soft px-3.5 py-2 text-[12px] font-medium text-success">
          ✓ {confirmedNote}
        </div>
      ) : null}

      {actionErr ? (
        <div
          role="alert"
          className="mx-4 mt-3 rounded-[14px] bg-blush-50 px-3.5 py-2 text-[12px] font-medium text-danger"
        >
          ⚠️ {actionErr}
        </div>
      ) : null}

      {/* Messages area */}
      <div className="flex-1 overflow-y-auto px-4 py-4">
        {messages.length === 0 ? (
          <div className="flex flex-col gap-3">
            <div className="rounded-[18px] border border-hairline bg-white p-4 shadow-sm">
              <p className="text-[14px] font-semibold text-ink">
                Chào {persona.display_name} 👋
              </p>
              <p className="mt-1 text-[13px] leading-relaxed text-muted">
                Hỏi Alune về khoản mua trả góp, bậc tín dụng hoặc dán tin nhắn đáng
                ngờ. Mọi con số đều kèm chip bằng chứng bấm xem được.
              </p>
            </div>

            <p className="mt-1 text-[12px] font-medium text-muted">
              Câu hỏi gợi ý:
            </p>
            <div className="flex flex-col gap-2">
              {suggestions.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => void handleSend(q)}
                  className="rounded-[16px] border border-hairline bg-blush-50 px-4 py-3 text-left text-[13px] font-medium text-ink transition-transform active:scale-[0.98]"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="flex flex-col gap-3">
            {messages.map((turn) =>
              turn.role === "user" ? (
                <div key={turn.id} className="flex justify-end">
                  <div className="max-w-[85%] rounded-[18px] rounded-br-sm bg-rose px-4 py-2.5 text-[13px] leading-relaxed text-white">
                    {turn.text}
                  </div>
                </div>
              ) : (
                <div key={turn.id} className="flex justify-start">
                  <div className="max-w-[95%] rounded-[18px] rounded-bl-sm border border-hairline bg-white p-3.5 shadow-sm">
                    {turn.error ? (
                      <p className="text-[13px] text-danger">{turn.error}</p>
                    ) : (
                      <>
                        {/* Recommendation + Fallback badge (UI-05) */}
                        <div className="mb-2 flex flex-wrap items-center gap-1.5">
                          {turn.response?.recommendation ? (
                            <span className="inline-flex items-center gap-1 rounded-full bg-blush-50 px-3 py-1 text-[11px] font-semibold text-rose-deep">
                              <span>✨</span>
                              <span>{turn.response.recommendation.title_vi}</span>
                            </span>
                          ) : null}
                          {turn.response?.meta.fallback ? (
                            <span className="inline-flex items-center rounded-full bg-canvas px-2.5 py-1 text-[10px] font-medium text-muted border border-hairline">
                              Trả lời nhanh từ dữ liệu
                            </span>
                          ) : null}
                        </div>

                        {/* Quick-add transaction card parsed from natural language */}
                        {turn.quickDraft ? (
                          <div className="mb-2.5 rounded-[14px] border border-rose/30 bg-blush-50/70 p-3 text-[12px]">
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-bold text-rose-deep">
                                📝 Ghi nhanh vào sổ giao dịch
                              </span>
                              <span className="font-bold text-ink tabular-nums">
                                {turn.quickDraft.kind === "income" ? "+" : "−"}
                                {formatVND(turn.quickDraft.amount)}
                              </span>
                            </div>
                            <p className="mt-1 text-body">
                              {turn.quickDraft.counterparty} ·{" "}
                              {CATEGORY_LABEL[turn.quickDraft.category]}
                            </p>
                            {turn.quickDraft.recordedTxId ? (
                              <p className="mt-2 font-semibold text-success">
                                ✓ Đã lưu vào lịch sử giao dịch
                              </p>
                            ) : (
                              <button
                                type="button"
                                onClick={() =>
                                  handleRecordQuickTx(turn.id, turn.quickDraft!)
                                }
                                className="mt-2 inline-flex h-8 items-center rounded-full bg-rose px-3.5 text-[11px] font-semibold text-white"
                              >
                                Ghi ngay (Mức A)
                              </button>
                            )}
                          </div>
                        ) : null}

                        {/* Natural conversational answer text */}
                        <div className="flex flex-col gap-2 text-[14px] leading-relaxed text-ink">
                          {turn.response && turn.response.answer_blocks.length > 0 ? (
                            turn.response.answer_blocks.map((block, bIdx) => (
                              <p key={bIdx} className="whitespace-pre-line">
                                {block.text}
                              </p>
                            ))
                          ) : (
                            <p className="whitespace-pre-line">{turn.text}</p>
                          )}
                        </div>

                        {/* Interactive Cards (scam_alert, credit_readiness, plan_compare, what_if) */}
                        {turn.response?.cards.map((card, idx) =>
                          renderCard(card, idx),
                        )}

                        {/* Compact collapsible evidence chips so chat reads naturally */}
                        {turn.response &&
                        Object.keys(turn.response.evidence).length > 0 ? (
                          <details className="mt-2.5">
                            <summary className="cursor-pointer select-none text-[11px] font-semibold text-rose-deep">
                              📎 Xem {Object.keys(turn.response.evidence).length} bằng chứng từ dữ liệu
                            </summary>
                            <div className="mt-2 flex flex-wrap gap-1.5">
                              {Object.values(turn.response.evidence).map((ev) => (
                                <button
                                  key={ev.evidence_id}
                                  type="button"
                                  onClick={() => setActiveEvidence(ev)}
                                  className="inline-flex min-h-[34px] items-center gap-1 rounded-full border border-hairline-strong bg-canvas px-3 py-1 text-[11px] font-medium text-rose-deep transition-colors hover:bg-blush-50"
                                >
                                  <span>📎</span>
                                  <span className="max-w-[220px] truncate">
                                    {ev.label_vi}
                                  </span>
                                </button>
                              ))}
                            </div>
                          </details>
                        ) : null}

                        {/* Meta info (chỉ hiện khi backend trả dữ liệu debug, tránh hiện 0ms ở prod) */}
                        {turn.response?.meta &&
                        (turn.response.meta.tools_called.length > 0 ||
                          turn.response.meta.latency_ms > 0) ? (
                          <p className="mt-2.5 text-[10px] text-muted">
                            {turn.response.meta.tools_called.length > 0
                              ? `Công cụ: ${turn.response.meta.tools_called.join(", ")}`
                              : ""}
                            {turn.response.meta.tools_called.length > 0 &&
                            turn.response.meta.latency_ms > 0
                              ? " · "
                              : ""}
                            {turn.response.meta.latency_ms > 0
                              ? `${turn.response.meta.latency_ms}ms`
                              : ""}
                          </p>
                        ) : null}
                      </>
                    )}
                  </div>
                </div>
              ),
            )}

            {sending ? (
              <div className="flex justify-start">
                <div className="rounded-[18px] border border-hairline bg-white px-4 py-2.5 text-[13px] text-muted">
                  Đang kiểm tra giao dịch & quy tắc an toàn…
                </div>
              </div>
            ) : null}
            <div ref={bottomRef} />
          </div>
        )}
      </div>

      {/* QuickReplies bar when chatting (DESIGN.md 6.3) */}
      {messages.length > 0 && !sending ? (
        <div
          aria-label="Câu hỏi gợi ý nhanh"
          className="flex gap-1.5 overflow-x-auto border-t border-hairline bg-canvas px-4 py-2 [scrollbar-width:none]"
        >
          {suggestions.map((q) => (
            <button
              key={q}
              type="button"
              onClick={() => void handleSend(q)}
              className="shrink-0 rounded-full border border-hairline bg-white px-3 py-1.5 text-[11px] font-medium text-rose-deep"
            >
              {q.length > 42 ? `${q.slice(0, 42)}…` : q}
            </button>
          ))}
        </div>
      ) : null}

      {/* Input form */}
      <form
        onSubmit={onSubmit}
        className="flex items-center gap-2 border-t border-hairline bg-white px-4 py-3"
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Hỏi Alune hoặc dán tin nhắn cần kiểm tra..."
          disabled={sending}
          className="h-11 flex-1 rounded-full border border-hairline-strong bg-canvas px-4 text-[13px] text-ink outline-none focus:border-rose disabled:opacity-60"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="inline-flex h-11 shrink-0 items-center justify-center rounded-full bg-rose px-4 text-[13px] font-semibold text-white disabled:opacity-50"
        >
          Gửi
        </button>
      </form>

      {/* Evidence Drawer (UI-03) */}
      {activeEvidence ? (
        <div
          className="absolute inset-0 z-30 flex items-end bg-black/35"
          onClick={() => setActiveEvidence(null)}
        >
          <div
            className="max-h-[70%] w-full overflow-y-auto rounded-t-[24px] bg-white p-5 shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-3 flex items-center justify-between gap-2">
              <p className="text-[15px] font-bold text-ink">📎 Bằng chứng gốc</p>
              <button
                type="button"
                onClick={() => setActiveEvidence(null)}
                className="rounded-full bg-canvas px-3 py-1 text-[12px] font-semibold text-muted"
              >
                Đóng
              </button>
            </div>
            <div className="rounded-[14px] border border-hairline bg-blush-50 p-3 text-[13px] font-medium text-ink">
              {activeEvidence.label_vi}
            </div>
            <p className="mt-3 mb-1.5 text-[12px] font-semibold text-muted">
              Giao dịch liên quan ({drawerTxs.length}):
            </p>
            {drawerTxs.length > 0 ? (
              <ul>
                {drawerTxs.map((tx) => (
                  <TransactionRow key={tx.tx_id} tx={tx} showDate />
                ))}
              </ul>
            ) : (
              <p className="text-[12px] text-muted">
                Bằng chứng được tính trực tiếp từ quy tắc kiểm tra / mô hình điểm.
              </p>
            )}
          </div>
        </div>
      ) : null}

      {/* Level B Confirmation Sheet (An: Chọn trả góp -> /api/actions + PinPad) */}
      {pendingB ? (
        <div
          className="absolute inset-0 z-30 flex items-end bg-black/35"
          onClick={handleCancelPendingB}
        >
          <div
            className="w-full rounded-t-[24px] bg-white p-5 shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <Badge tone="warning">Xác nhận Mức B · Yêu cầu PIN</Badge>
            <h2 className="mt-2 font-display text-[18px] font-bold text-ink">
              {pendingB.title}
            </h2>
            <dl className="mt-3 grid grid-cols-2 gap-y-2 rounded-[14px] bg-canvas p-3.5 text-[13px]">
              <dt className="text-muted">Trả mỗi tháng</dt>
              <dd className="text-right font-bold text-ink">
                {formatVND(pendingB.monthlyPayment)}
              </dd>
              <dt className="text-muted">Số kỳ</dt>
              <dd className="text-right font-semibold text-ink">
                {pendingB.months} tháng
              </dd>
              <dt className="text-muted">Tổng chi phí</dt>
              <dd className="text-right font-semibold text-ink">
                {formatVND(pendingB.totalCost)}
              </dd>
            </dl>
            <p className="mt-2.5 text-[11px] text-muted">
              Hành động được xác nhận bằng mã PIN demo trên máy chủ — không phát
              sinh khoản vay thật.
            </p>
            <div className="mt-4 grid grid-cols-2 gap-2.5">
              <button
                type="button"
                onClick={handleCancelPendingB}
                className="h-11 rounded-full border border-hairline-strong bg-white text-[13px] font-semibold text-ink"
              >
                Huỷ
              </button>
              <button
                type="button"
                onClick={() => void handleOpenInstallmentPin()}
                className="h-11 rounded-full bg-rose text-[13px] font-semibold text-white"
              >
                Nhập PIN xác nhận
              </button>
            </div>
          </div>
        </div>
      ) : null}

      {pinMode && pendingB ? (
        <PinPad
          mode={pinMode}
          summary={`${pendingB.title} (${formatVND(pendingB.monthlyPayment)}/tháng)`}
          busy={pinBusy}
          error={pinErr}
          onSubmit={(pin) => void handleInstallmentPin(pin)}
          onCancel={closePin}
        />
      ) : null}
    </div>
  );
}
