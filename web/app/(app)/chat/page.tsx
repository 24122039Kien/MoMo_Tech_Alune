"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { ChatMicButton } from "@/components/chat/ChatMicButton";
import { SpeakReplyButton } from "@/components/chat/SpeakReplyButton";
import { TypingBubble } from "@/components/chat/TypingBubble";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { HighlightedScamText } from "@/components/HighlightedScamText";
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
  getEvidenceDetail,
  getPinStatus,
  sendChat,
  setPin,
  type ChatCard,
  type CreditResult,
  type Decision,
  type EvidenceItem,
  type PendingAction,
  type PlanOption,
  type ScamResult,
  type WhatIfPath,
} from "@/lib/api";
import { CATEGORY_LABEL } from "@/lib/categories";
import { followUpQuestions } from "@/lib/chatFollowUps";
import {
  autoTitleFromMessage,
  deleteChatSession,
  formatSessionTime,
  loadChatSessions,
  makeChatId,
  renameChatSession,
  upsertChatSession,
  type ChatSession,
  type ChatTurn,
  type QuickExpenseDraft,
} from "@/lib/chatSessions";
import { loadTransactions } from "@/lib/data";
import { removeRecord, saveRecord } from "@/lib/records";
import { formatDayMonth, formatVND } from "@/lib/format";
import { currentLanguage, t, useLanguage } from "@/lib/i18n";
import { usePersona } from "@/lib/session";
import { loadAppSettings } from "@/lib/settings";
import type { Category, Persona } from "@/lib/types";
import { useResource } from "@/lib/useResource";

import {
  formatPlanMonthlySummary,
  humanizeChatText,
  parseQuickTransaction,
  splitPlanOptions,
} from "@/features/chat/logic";
import { serverText } from "@/lib/serverText";

function nowTimeLabel(): string {
  const d = new Date();
  return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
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

const SCAM_SAMPLE_VI =
  "Kiểm tra tin nhắn này giúp mình: Vay duyệt trong 5 phút không cần thẩm định, chuyển phí hồ sơ 500k vào STK cá nhân để giải ngân ngay";
const SCAM_SAMPLE_EN =
  "Check this message for me: Loan approved in 5 minutes with no checks, transfer a 500k processing fee to this account 5556667778 to receive the money";

const EVERYDAY_SAMPLES_VI = [
  "Tháng này mình chi nhiều nhất vào việc gì?",
  "Tuần này mình còn được tiêu bao nhiêu?",
];
const EVERYDAY_SAMPLES_EN = [
  "What did I spend the most on this month?",
  "How much can I still spend this week?",
];

// Suggested questions per persona when the app is in English mode (Vietnamese version in lib/data.ts)
const PERSONA_SAMPLES_EN: Record<string, string[]> = {
  p_an: ["Can I buy headphones for 1.8 million on installments?", "What credit tier am I at?"],
  p_binh: ["I want to buy a 15 million laptop", "How can I get installments?"],
  p_chi: ["Is this loan message a scam?", "What should I do if I need money urgently?"],
};

export default function ChatPage() {
  const session = usePersona();
  const router = useRouter();

  useEffect(() => {
    if (session.status === "none") router.replace("/");
  }, [session.status, router]);

  if (session.status !== "ready") {
    return (
      <div className="flex flex-col gap-4 px-5 pt-6" aria-busy="true">
        <SkeletonBlock className="h-12" />
        <SkeletonBlock className="h-48" />
      </div>
    );
  }

  return <ChatContent key={session.persona.user_id} persona={session.persona} />;
}

function ChatContent({ persona }: { persona: Persona }) {
  const [sessions, setSessions] = useState<ChatSession[]>(() =>
    loadChatSessions(persona.user_id),
  );
  const [activeSessionId, setActiveSessionId] = useState<string | null>(() => {
    const list = loadChatSessions(persona.user_id);
    return list[0]?.id ?? null;
  });
  const activeSession = sessions.find((s) => s.id === activeSessionId) ?? null;
  const messages = activeSession?.messages ?? [];
  const conversationId = activeSession?.conversationId;

  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  // Drawer for managing chat sessions (view, rename, delete)
  const [showSessions, setShowSessions] = useState(false);
  const [editingSessionId, setEditingSessionId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState("");
  const [pendingDeleteSession, setPendingDeleteSession] = useState<ChatSession | null>(null);

  // Evidence Drawer (UI-03)
  const [activeEvidence, setActiveEvidence] = useState<EvidenceItem | null>(null);
  // "See other options" button on the plan comparison card (W1)
  const [expandedPlans, setExpandedPlans] = useState<Record<string, boolean>>({});

  // Level B confirm modal (An: Choose installment -> confirm via /api/actions + PinPad)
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

  // Level A undo toast (Bình: Create piggy bank -> 10s Undo)
  const [undoBanner, setUndoBanner] = useState<UndoBanner | null>(null);

  const bottomRef = useRef<HTMLDivElement | null>(null);
  const txs = useResource(persona.user_id, loadTransactions);
  const serverEvidence = useResource(
    activeEvidence ? `${persona.user_id}:ev:${activeEvidence.evidence_id}` : null,
    () => getEvidenceDetail(persona.user_id, activeEvidence!.evidence_id),
  );

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, sending, activeSessionId]);

  useEffect(() => {
    if (!undoBanner) return;
    if (undoBanner.secondsLeft <= 0) {
      const done = setTimeout(() => setUndoBanner(null), 0);
      return () => clearTimeout(done);
    }
    const timer = setTimeout(() => {
      setUndoBanner((prev) =>
        prev ? { ...prev, secondsLeft: prev.secondsLeft - 1 } : null,
      );
    }, 1000);
    return () => clearTimeout(timer);
  }, [undoBanner]);

  const isEnglish = currentLanguage() === "en";
  const suggestions = isEnglish
    ? [
        ...(PERSONA_SAMPLES_EN[persona.persona_id] ?? []),
        ...EVERYDAY_SAMPLES_EN,
        SCAM_SAMPLE_EN,
      ]
    : [...persona.suggested_questions, ...EVERYDAY_SAMPLES_VI, SCAM_SAMPLE_VI];
  const lastTurn = messages[messages.length - 1];
  const followUps = lastTurn?.role === "assistant" ? followUpQuestions(lastTurn.response) : [];
  const quickReplies = followUps.length > 0 ? followUps : suggestions;
  const lastUserQuestion = [...messages].reverse().find((m) => m.role === "user")?.text ?? "";

  function updateSessionTurns(
    sessionId: string,
    updater: (prev: ChatTurn[]) => ChatTurn[],
    nextConversationId?: string,
    fallbackTitle?: string,
  ) {
    setSessions((prev) => {
      const current = prev.find((s) => s.id === sessionId);
      const updated: ChatSession = current
        ? {
            ...current,
            conversationId: nextConversationId ?? current.conversationId,
            updatedAt: new Date().toISOString(),
            messages: updater(current.messages),
          }
        : {
            id: sessionId,
            conversationId: nextConversationId,
            title: fallbackTitle ?? t("Cuộc trò chuyện mới", "New chat"),
            updatedAt: new Date().toISOString(),
            messages: updater([]),
          };
      return upsertChatSession(persona.user_id, updated);
    });
  }

  function handleNewChat() {
    setActiveSessionId(null);
    setActionErr(null);
    setActiveEvidence(null);
    setShowSessions(false);
  }

  function handleSelectSession(id: string) {
    setActiveSessionId(id);
    setActionErr(null);
    setActiveEvidence(null);
    setShowSessions(false);
  }

  function handleStartRename(s: ChatSession) {
    setEditingSessionId(s.id);
    setEditingTitle(s.title);
  }

  function handleSaveRename(sessionId: string) {
    if (!editingTitle.trim()) return;
    setSessions(renameChatSession(persona.user_id, sessionId, editingTitle));
    setEditingSessionId(null);
    setEditingTitle("");
  }

  function handleConfirmDeleteSession() {
    if (!pendingDeleteSession) return;
    const nextList = deleteChatSession(persona.user_id, pendingDeleteSession.id);
    setSessions(nextList);
    if (activeSessionId === pendingDeleteSession.id) {
      setActiveSessionId(nextList[0]?.id ?? null);
    }
    setPendingDeleteSession(null);
  }

  function handleCopy(turnId: string, text: string) {
    if (typeof navigator !== "undefined" && navigator.clipboard) {
      navigator.clipboard.writeText(text).catch(() => undefined);
      setCopiedId(turnId);
      setTimeout(() => setCopiedId((prev) => (prev === turnId ? null : prev)), 2000);
    }
  }

  async function handleSend(rawText: string) {
    const text = rawText.trim();
    if (!text || sending) return;

    const targetSessionId = activeSessionId ?? makeChatId("cs");
    const targetConvId = activeSessionId ? conversationId : undefined;
    if (!activeSessionId) {
      setActiveSessionId(targetSessionId);
    }

    const quickDraft = parseQuickTransaction(text);
    const time = nowTimeLabel();
    const userTurn: ChatTurn = { id: makeChatId("u"), role: "user", text, time };
    updateSessionTurns(
      targetSessionId,
      (prev) => [...prev, userTurn],
      targetConvId,
      autoTitleFromMessage(text),
    );
    setInput("");
    setSending(true);

    try {
      const res = await sendChat(persona.user_id, text, targetConvId);
      const combinedText =
        res.answer_blocks.map((b) => b.text).join("\n\n") ||
        res.recommendation?.title_vi ||
        t("Alune đã nhận được câu hỏi của bạn.", "Alune received your question.");
      const assistantTurn: ChatTurn = {
        id: makeChatId("a"),
        role: "assistant",
        text: combinedText,
        time: nowTimeLabel(),
        response: res,
        quickDraft: quickDraft ?? undefined,
      };
      updateSessionTurns(
        targetSessionId,
        (prev) => [...prev, assistantTurn],
        res.conversation_id,
      );
    } catch (err) {
      const errTurn: ChatTurn = {
        id: makeChatId("e"),
        role: "assistant",
        text: "",
        time: nowTimeLabel(),
        error:
          err instanceof Error
            ? err.message
            : "Không kết nối được backend AI. Hãy đảm bảo backend đang chạy.",
      };
      updateSessionTurns(targetSessionId, (prev) => [...prev, errTurn], targetConvId);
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
      label: t(`Đã tạo heo đất "${created.goal_name}"`, `Created piggy bank "${created.goal_name}"`),
      secondsLeft: 10,
    });
    return created;
  }

  /**
   * "Create a 5M travel fund": server parses name and goal, returns a suggestion card (piggy_create).
   * Piggy banks created on the web live in the browser (lib/actions.ts), so when clicking Create,
   * the web creates it there just like the existing "Create piggy bank" button, and cancels the
   * server-side suggestion to avoid duplicates.
   */
  function handleCreatePiggyFromChat(turnId: string, action: PendingAction) {
    const name = String(action.params?.goal_name ?? "").trim();
    if (!name) return;
    const created = handleCreatePiggyLevelA(name, action.amount);
    cancelAction(persona.user_id, action.action_id).catch(() => undefined);
    if (activeSessionId) {
      updateSessionTurns(activeSessionId, (prev) =>
        prev.map((m) => (m.id === turnId ? { ...m, createdPiggyId: created.piggy_id } : m)),
      );
    }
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
        // Like custom accounts (stored in browser): quick-add always affects wallet balance
        source: "wallet",
      });
    } catch (err) {
      setActionErr(err instanceof Error ? err.message : "Không ghi được giao dịch.");
      return;
    }
    if (activeSessionId) {
      updateSessionTurns(activeSessionId, (prev) =>
        prev.map((m) =>
          m.id === turnId && m.quickDraft
            ? { ...m, quickDraft: { ...m.quickDraft, recordedTxId: txId } }
            : m,
        ),
      );
    }
    setUndoBanner({
      kind: "tx",
      targetId: txId,
      label: t(`Đã ghi ${draft.counterparty} ${formatVND(draft.amount)}`, `Recorded ${draft.counterparty} ${formatVND(draft.amount)}`),
      secondsLeft: 10,
    });
  }

  function handleUndoPiggy() {
    if (!undoBanner) return;
    if (undoBanner.kind === "piggy") {
      removeSimulatedPiggy(persona.user_id, undoBanner.targetId);
      setConfirmedNote(t("Đã hoàn tác việc tạo heo đất.", "Piggy bank creation undone."));
    } else {
      removeRecord(persona.user_id, undoBanner.targetId).catch(() =>
        setActionErr(t("Không hoàn tác được, bạn xóa ở màn Giao dịch nhé.", "Could not undo; please delete it on the Transactions screen.")),
      );
      setConfirmedNote(t("Đã hoàn tác giao dịch vừa ghi.", "The recorded transaction was undone."));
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
      setConfirmedNote(
        serverText(res.message_vi) ||
          t(`Đã xác thực PIN và ghi nhận "${pendingB.title}".`, `PIN verified, "${pendingB.title}" recorded.`),
      );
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

  function renderCard(card: ChatCard, idx: number, turnId: string, userSourceText?: string) {
    if (card.type === "scam_alert") {
      const data = card.data as unknown as ScamResult;
      const isHigh = data.risk === "high";
      // Low risk: avoid showing a "warning" title with a contradictory "Caution (0%)" badge
      const isLow = data.risk === "low";
      const quotes = (data.signals ?? []).map((s) => s.quote).filter(Boolean);
      return (
        <div
          key={`card_${idx}`}
          role={isLow ? "status" : "alert"}
          className={`mt-3 rounded-[16px] border p-3.5 ${
            isHigh
              ? "border-danger/30 bg-danger-bg"
              : isLow
                ? "border-success/30 bg-success-soft/45"
                : "border-warning-line/45 bg-warning-soft/55"
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <p className={`text-[13px] font-bold ${isLow ? "text-success" : "text-danger"}`}>
              {isHigh
                ? t("⛔ Đã chặn giao dịch nghi lừa đảo", "⛔ Suspected scam transfer blocked")
                : isLow
                  ? t("✅ Chưa thấy dấu hiệu lừa đảo rõ ràng", "✅ No clear scam signs")
                  : t("⚠️ Cảnh báo rủi ro", "⚠️ Risk warning")}
            </p>
            <Badge tone={isHigh ? "rose" : isLow ? "success" : "warning"}>
              {isHigh
                ? t("Rủi ro CAO", "HIGH risk")
                : isLow
                  ? t("Rủi ro thấp", "Low risk")
                  : t("Cảnh giác", "Caution")}{" "}
              ({Math.round((data.score ?? 0) * 100)}%)
            </Badge>
          </div>
          <p className="mt-1.5 text-[12px] leading-relaxed text-ink">
            {serverText(data.advice_vi)}
          </p>

          {userSourceText && quotes.length > 0 ? (
            <div className="mt-2.5 rounded-[12px] border border-hairline bg-white px-3 py-2.5">
              <p className="mb-1 text-[10.5px] font-semibold text-muted">
                {en
                  ? "Highlighted in original message:"
                  : "Dấu hiệu tô đậm trong tin nhắn gốc:"}
              </p>
              <HighlightedScamText
                text={userSourceText}
                quotes={quotes}
                className="text-[12px] text-ink"
              />
            </div>
          ) : null}

          {data.signals && data.signals.length > 0 ? (
            <ul className="mt-2.5 flex flex-col gap-1.5">
              {data.signals.slice(0, 4).map((sig, i) => (
                <li
                  key={`${sig.code}_${i}`}
                  className="rounded-[12px] border border-hairline bg-white px-3 py-2 text-[11.5px] leading-relaxed"
                >
                  <span className="font-semibold text-danger">“{sig.quote}”</span>
                  <span className="text-body"> — {serverText(sig.reason_vi)}</span>
                </li>
              ))}
            </ul>
          ) : null}

          {isHigh ? (
            <div className="mt-2.5 rounded-[12px] border border-danger/20 bg-white px-3 py-2 text-[11.5px] font-medium text-danger">
              {t(
                "Không có nút tiếp tục chuyển tiền vì phát hiện dấu hiệu lừa đảo nghiêm trọng.",
                "There is no button to continue the transfer: serious scam signs were found.",
              )}
            </div>
          ) : null}

          <div className="mt-3 flex flex-wrap gap-2">
            <Link
              href="/credit"
              className="rounded-full border border-hairline-strong bg-white px-3.5 py-1.5 text-[11.5px] font-semibold text-ink transition-colors hover:border-rose/50 hover:text-rose-deep"
            >
              {t("Xem hạn mức hợp pháp", "See your legal limit")}
            </Link>
            <Link
              href="/plan"
              className="rounded-full border border-hairline-strong bg-white px-3.5 py-1.5 text-[11.5px] font-semibold text-ink transition-colors hover:border-rose/50 hover:text-rose-deep"
            >
              {t("Lập kế hoạch an toàn", "Make a safe plan")}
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
              {t("Mức sẵn sàng tín dụng", "Credit readiness")}
            </span>
            <Badge tone={credit.tier === "T0" ? "warning" : "success"}>
              {credit.tier === "T0"
                ? t("Đang tích lũy điều kiện", "Building readiness")
                : t("Đã sẵn sàng mở hạn mức", "Ready for a limit")}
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
                  {serverText(f.sentence_vi)}
                </li>
              ))}
            </ul>
          ) : null}
          <Link
            href="/credit"
            className="mt-2 inline-block text-[11px] font-semibold text-rose-deep"
          >
            {t("Xem chi tiết điểm tín dụng ›", "See credit details ›")}
          </Link>
        </div>
      );
    }

    if (card.type === "plan_compare") {
      const payload = card.data as { decision?: Decision; options?: PlanOption[] };
      const options = payload.options ?? [];
      const { primary, others } = splitPlanOptions(options);
      if (!primary) return null;
      const planKey = `${turnId}_plan_${idx}`;
      const showOthers = Boolean(expandedPlans[planKey]);

      const renderOption = (opt: PlanOption, isPrimary: boolean) => (
        <div
          key={opt.option_id}
          className={`rounded-[12px] border p-2.5 text-[12px] ${
            isPrimary ? "border-rose/30 bg-white" : "border-hairline bg-white"
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="font-semibold text-ink">{serverText(opt.title_vi)}</span>
            <Badge tone={opt.affordable ? "success" : "warning"}>
              {opt.affordable ? t("Phù hợp", "Affordable") : t("Áp lực cao", "High pressure")}
            </Badge>
          </div>
          <p className="mt-1 text-[11px] text-muted">{formatPlanMonthlySummary(opt)}</p>

          {opt.type === "installment" && opt.affordable ? (
            <button
              type="button"
              onClick={() => void handleSelectInstallment(opt)}
              className="mt-2 inline-flex h-8 items-center rounded-full bg-rose px-3.5 text-[11px] font-semibold text-white"
            >
              {t("Chọn", "Choose")} {serverText(opt.title_vi)}
            </button>
          ) : null}

          {opt.type === "snpl" ? (
            <button
              type="button"
              onClick={() =>
                handleCreatePiggyLevelA(
                  t(`Tích lũy mua (${formatVND(opt.total_cost)})`, `Save to buy (${formatVND(opt.total_cost)})`),
                  Math.round(opt.total_cost * 0.3),
                )
              }
              className="mt-2 inline-flex h-8 items-center rounded-full border border-rose bg-blush-50 px-3.5 text-[11px] font-semibold text-rose-deep"
            >
              {t("Tạo heo đất tích lũy", "Create a savings piggy bank")}
            </button>
          ) : null}
        </div>
      );

      return (
        <div
          key={`card_${idx}`}
          className="mt-3 rounded-[14px] border border-hairline bg-canvas p-3.5"
        >
          <p className="mb-2 text-[12px] font-bold text-ink">
            {t("Phương án đề xuất", "Recommended plan")}
          </p>
          <div className="flex flex-col gap-2">
            {renderOption(primary, true)}
            {showOthers ? others.map((opt) => renderOption(opt, false)) : null}
          </div>
          {others.length > 0 ? (
            <button
              type="button"
              onClick={() =>
                setExpandedPlans((prev) => ({ ...prev, [planKey]: !prev[planKey] }))
              }
              className="mt-2.5 inline-flex items-center gap-1 text-[11.5px] font-semibold text-rose-deep"
            >
              {showOthers
                ? t("Thu gọn phương án khác ▲", "Hide other options ▲")
                : t(`Xem phương án khác (${others.length}) ▼`, `See other options (${others.length}) ▼`)}
            </button>
          ) : null}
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
            {t("Lộ trình cải thiện", "Improvement path")} ({first.weeks_needed} {t("tuần", "weeks")})
          </p>
          <ul className="mt-1.5 flex flex-col gap-1 text-[11px] text-ink">
            {first.changes.map((c) => (
              <li key={c.feature}>✓ {serverText(c.action_vi)}</li>
            ))}
          </ul>
          <button
            type="button"
            onClick={() =>
              handleCreatePiggyLevelA(
                t(`Lộ trình tích lũy ${first.weeks_needed} tuần`, `${first.weeks_needed}-week savings path`),
                first.weeks_needed * 100_000,
              )
            }
            className="mt-2 inline-flex h-8 items-center rounded-full bg-rose px-3.5 text-[11px] font-semibold text-white"
          >
            {t("Tạo heo đất theo lộ trình", "Create a piggy bank for this path")}
          </button>
        </div>
      );
    }

    return null;
  }

  // Prefer real evidence transactions from GET /api/evidence/{id}; fall back to local filtering for computed metrics
  const drawerTxs = (() => {
    if (!activeEvidence) return [];
    if (
      serverEvidence.status === "ready" &&
      serverEvidence.data.transactions &&
      serverEvidence.data.transactions.length > 0
    ) {
      return serverEvidence.data.transactions.map((t) => ({
        tx_id: t.tx_id,
        ts: t.ts,
        amount: t.amount,
        category: t.category as Category,
        counterparty: t.counterparty,
        counterparty_type: t.counterparty_type,
        note: t.note ?? "",
        cash: t.cash,
      }));
    }
    if (txs.status !== "ready") return [];
    const exact = txs.data.filter((t) => activeEvidence.tx_ids?.includes(t.tx_id));
    if (exact.length > 0) return exact;
    const id = activeEvidence.evidence_id.toLowerCase();
    if (id.includes("income")) return txs.data.filter((t) => t.amount > 0).slice(0, 6);
    if (id.includes("piggy")) return txs.data.filter((t) => t.category === "piggy_in").slice(0, 6);
    if (id.includes("bill")) return txs.data.filter((t) => t.category.startsWith("bill")).slice(0, 6);
    return txs.data.slice(0, 4);
  })();

  const lang = useLanguage();
  const en = lang === "en";
  const aiPrefs = loadAppSettings(persona.user_id).ai;
  const aiStyleText =
    aiPrefs.style === "friendly"
      ? en
        ? "Friendly"
        : "Thân thiện"
      : aiPrefs.style === "professional"
        ? en
          ? "Professional"
          : "Chuyên nghiệp"
        : en
          ? "Concise"
          : "Ngắn gọn";
  const restrictedParts = [
    !aiPrefs.allowTransactions ? (en ? "Transactions" : "Giao dịch") : null,
    !aiPrefs.allowBudget ? (en ? "Budget" : "Ngân sách") : null,
    !aiPrefs.allowGoals ? (en ? "Goals" : "Mục tiêu") : null,
  ].filter(Boolean);
  const enSuggestions = [
    "Can I afford a 5,000,000 VND laptop on installments?",
    "Why am I at my current credit readiness tier?",
    "Scan this message: Congratulations, transfer 200k fee to claim your prize!",
  ];
  const displaySuggestions = en ? enSuggestions : suggestions;

  return (
    <div className="relative flex h-full min-h-0 flex-col overflow-hidden bg-canvas">
      {/* Header always pinned at the top */}
      <header className="shrink-0 flex items-center justify-between gap-2 border-b border-hairline bg-white px-4 py-3">
        <div className="min-w-0 flex-1">
          <h1 className="truncate font-display text-[17px] font-bold text-ink">
            {activeSession
              ? activeSession.title
              : en
                ? "Chat with Alune"
                : "Trò chuyện với Alune"}
          </h1>
          <p className="truncate text-[11px] text-muted">
            {aiStyleText} ·{" "}
            {aiPrefs.proactivity === "proactive"
              ? `${en ? "Proactive" : "Chủ động"} (${aiPrefs.proactiveThresholdPct}%)`
              : en
                ? "On demand"
                : "Chỉ trả lời khi hỏi"}{" "}
            ·{" "}
            <Link href="/profile" className="font-semibold text-rose-deep underline">
              {en ? "AI Settings" : "Cài đặt AI"}
            </Link>
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          <button
            type="button"
            onClick={() => {
              setEditingSessionId(null);
              setShowSessions(true);
            }}
            className="rounded-full border border-hairline-strong bg-canvas px-2.5 py-1.5 text-[11px] font-semibold text-ink"
          >
            💬 {en ? "Chats" : "Phiên"} ({sessions.length})
          </button>
          <button
            type="button"
            onClick={handleNewChat}
            disabled={sending}
            className="rounded-full border border-rose/40 bg-blush-50 px-2.5 py-1.5 text-[11px] font-semibold text-rose-deep disabled:opacity-50"
          >
            ✨ {en ? "New" : "Mới"}
          </button>
        </div>
      </header>

      {restrictedParts.length > 0 ? (
        <div className="shrink-0 border-b border-warning/30 bg-warning-soft px-4 py-1.5 text-[11px] text-warning">
          🔒{" "}
          {en
            ? "AI data access disabled for:"
            : "Bạn đang tắt quyền AI phân tích:"}{" "}
          <strong>{restrictedParts.join(", ")}</strong>.{" "}
          <Link href="/profile" className="font-bold underline">
            {en ? "Enable" : "Bật lại"}
          </Link>
        </div>
      ) : null}

      {/* Level A Undo Toast / Confirmed Notice */}
      {undoBanner ? (
        <div className="mx-4 mt-3 flex items-center justify-between gap-2 rounded-[14px] border border-hairline bg-plum px-3.5 py-2.5 text-[12px] text-white shadow">
          <span className="truncate">{undoBanner.label}</span>
          <button
            type="button"
            onClick={handleUndoPiggy}
            className="shrink-0 rounded-full bg-rose px-3 py-1 text-[11px] font-semibold text-white"
          >
            {t("Hoàn tác", "Undo")} ({undoBanner.secondsLeft}s)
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

      {/* Messages area (only this section scrolls; header and chat input stay pinned) */}
      <div className="min-h-0 flex-1 overflow-y-auto px-4 py-4">
        {messages.length === 0 ? (
          <div className="flex flex-col gap-3">
            <div className="rounded-[18px] border border-hairline bg-white p-4 shadow-sm">
              <p className="text-[14px] font-semibold text-ink">
                {en ? `Hi ${persona.display_name} 👋` : `Chào ${persona.display_name} 👋`}
              </p>
              <p className="mt-1 text-[13px] leading-relaxed text-muted">
                {en
                  ? "Ask Alune about installment plans, credit readiness, or paste a suspicious message to scan. Every number comes with clickable evidence."
                  : "Hỏi Alune về khoản mua trả góp, bậc tín dụng hoặc dán tin nhắn đáng ngờ. Mọi con số đều kèm chip bằng chứng bấm xem được."}
              </p>
            </div>

            <p className="mt-1 text-[12px] font-medium text-muted">
              {en ? "Suggested questions:" : "Câu hỏi gợi ý:"}
            </p>
            <div className="flex flex-col gap-2">
              {displaySuggestions.map((q) => (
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
            {messages.map((turn, turnIdx) => {
              const prevUserText =
                turnIdx > 0 && messages[turnIdx - 1]?.role === "user"
                  ? messages[turnIdx - 1].text
                  : undefined;
              const steps = turn.response?.meta.steps ?? [];
              const claimsTotal = turn.response?.meta.claims_total ?? 0;
              const claimsGrounded = turn.response?.meta.claims_grounded ?? 0;
              return turn.role === "user" ? (
                <div key={turn.id} className="flex justify-end">
                  <div className="max-w-[85%] rounded-[18px] rounded-br-sm bg-gradient-to-br from-[#6A58CC] to-[#8776E0] px-4 py-2.5 text-[14px] font-medium leading-relaxed text-white shadow-sm">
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
                              <span>{humanizeChatText(serverText(turn.response.recommendation.title_vi))}</span>
                            </span>
                          ) : null}
                          {turn.response?.meta.fallback ? (
                            <span className="inline-flex items-center rounded-full bg-canvas px-2.5 py-1 text-[10px] font-medium text-muted border border-hairline">
                              {t("Trả lời nhanh từ dữ liệu", "Quick answer from your data")}
                            </span>
                          ) : null}
                        </div>

                        {/* Quick-add transaction card — only shown for actual income/expense logging, not for purchase/scam queries */}
                        {turn.quickDraft &&
                        turn.response?.pending_action?.type !== "piggy_create" &&
                        !(turn.response?.cards ?? []).some(
                          (c) =>
                            c.type === "plan_compare" ||
                            c.type === "credit_readiness" ||
                            c.type === "scam_alert",
                        ) ? (
                          <div className="mb-2.5 rounded-[14px] border border-rose/30 bg-blush-50/70 p-3 text-[12px]">
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-bold text-rose-deep">
                                {t("📝 Ghi nhanh vào sổ giao dịch", "📝 Quick-add to transactions")}
                              </span>
                              <span className="font-bold text-ink tabular-nums">
                                {turn.quickDraft.kind === "income" ? "+" : "−"}
                                {formatVND(turn.quickDraft.amount)}
                              </span>
                            </div>
                            <p className="mt-1 text-body">
                              {serverText(turn.quickDraft.counterparty)} ·{" "}
                              {CATEGORY_LABEL[turn.quickDraft.category]}
                            </p>
                            {turn.quickDraft.recordedTxId ? (
                              <p className="mt-2 font-semibold text-success">
                                {t("✓ Đã lưu vào lịch sử giao dịch", "✓ Saved to your transactions")}
                              </p>
                            ) : (
                              <button
                                type="button"
                                onClick={() =>
                                  handleRecordQuickTx(turn.id, turn.quickDraft!)
                                }
                                className="mt-2 inline-flex h-8 items-center rounded-full bg-rose px-3.5 text-[11px] font-semibold text-white"
                              >
                                {t("Ghi vào sổ giao dịch", "Save to transactions")}
                              </button>
                            )}
                          </div>
                        ) : null}

                        {/* Natural conversational answer text */}
                        <div className="flex flex-col gap-2 text-[14px] leading-relaxed text-ink">
                          {turn.response && turn.response.answer_blocks.length > 0 ? (
                            turn.response.answer_blocks.map((block, bIdx) => (
                              <p key={bIdx} className="whitespace-pre-line">
                                {humanizeChatText(block.text)}
                              </p>
                            ))
                          ) : (
                            <p className="whitespace-pre-line">{humanizeChatText(turn.text)}</p>
                          )}
                        </div>

                        {/* Suggestion card to create a new piggy bank ("Create a 5M travel fund"), Level A */}
                        {turn.response?.pending_action?.type === "piggy_create" ? (
                          <div className="mt-3 rounded-[14px] border border-rose/30 bg-blush-50/70 p-3.5 text-[12px]">
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-bold text-rose-deep">
                                🐷 {String(turn.response.pending_action.params?.goal_name ?? "")}
                              </span>
                              <span className="font-bold text-ink tabular-nums">
                                {t("Mục tiêu", "Goal")}{" "}
                                {formatVND(turn.response.pending_action.amount)}
                              </span>
                            </div>
                            <p className="mt-1 text-body">
                              {t(
                                "Heo đất mới, chưa có tiền nào di chuyển. Mức A: tạo ngay, hoàn tác được trong 10 giây.",
                                "A new empty piggy bank; no money moves. Level A: created at once, undo within 10 seconds.",
                              )}
                            </p>
                            {turn.createdPiggyId ? (
                              <p className="mt-2 font-semibold text-success">
                                {t("✓ Đã tạo, xem ở Mục tiêu & Heo đất", "✓ Created, see Goals & Piggy banks")}
                              </p>
                            ) : (
                              <button
                                type="button"
                                onClick={() =>
                                  handleCreatePiggyFromChat(turn.id, turn.response!.pending_action!)
                                }
                                className="mt-2 inline-flex h-8 items-center rounded-full bg-rose px-3.5 text-[11px] font-semibold text-white"
                              >
                                {t("Tạo heo đất", "Create piggy bank")}
                              </button>
                            )}
                          </div>
                        ) : null}

                        {/* K1 PurchasePlan card: 1 conclusion + dated steps + See other options button */}
                        {turn.response?.plan ? (
                          (() => {
                            const plan = turn.response.plan;
                            const altKey = `${turn.id}_k1_alts`;
                            const showAlts = Boolean(expandedPlans[altKey]);
                            const planCard = turn.response.cards.find(
                              (c) => c.type === "plan_compare",
                            );
                            const planOpts =
                              ((planCard?.data as { options?: PlanOption[] } | undefined)
                                ?.options) ?? [];
                            const primaryOpt =
                              planOpts.find((o) => o.option_id === plan.option_id) ?? null;

                            return (
                              <div className="mt-3 rounded-[16px] border border-hairline bg-canvas p-3.5">
                                <p className="text-[12.5px] font-bold text-ink">
                                  🗓️ {en ? "Your Purchase Plan" : "Kế hoạch đề xuất"}
                                </p>
                                <p className="mt-1 text-[12.5px] font-medium leading-relaxed text-ink">
                                  {humanizeChatText(
                                    en ? plan.summary_en : plan.summary_vi,
                                  )}
                                </p>

                                {plan.steps.length > 0 ? (
                                  <ol className="mt-2.5 flex flex-col gap-2">
                                    {plan.steps.map((step, sIdx) => (
                                      <li
                                        key={`${step.when}_${sIdx}`}
                                        className="flex items-start gap-2.5 rounded-[12px] border border-hairline bg-white px-3 py-2 text-[12px]"
                                      >
                                        <span className="mt-0.5 shrink-0 rounded-full bg-blush-50 px-2 py-0.5 text-[10.5px] font-bold text-rose-deep tabular-nums">
                                          {formatDayMonth(step.when)}
                                        </span>
                                        <span className="leading-relaxed text-body">
                                          {humanizeChatText(
                                            en ? step.text_en : step.text_vi,
                                          )}
                                        </span>
                                      </li>
                                    ))}
                                  </ol>
                                ) : null}

                                {/* Action button paired with the recommended option */}
                                {primaryOpt?.type === "installment" && primaryOpt.affordable ? (
                                  <button
                                    type="button"
                                    onClick={() => void handleSelectInstallment(primaryOpt)}
                                    className="mt-2.5 inline-flex h-8 items-center rounded-full bg-rose px-3.5 text-[11.5px] font-semibold text-white"
                                  >
                                    {t("Chọn", "Choose")} {serverText(primaryOpt.title_vi)}
                                  </button>
                                ) : primaryOpt?.type === "snpl" ? (
                                  <button
                                    type="button"
                                    onClick={() =>
                                      handleCreatePiggyLevelA(
                                        t(
                                          `Tích lũy mua (${formatVND(primaryOpt.total_cost)})`,
                                          `Save to buy (${formatVND(primaryOpt.total_cost)})`,
                                        ),
                                        Math.round(primaryOpt.total_cost * 0.3),
                                      )
                                    }
                                    className="mt-2.5 inline-flex h-8 items-center rounded-full border border-rose bg-blush-50 px-3.5 text-[11.5px] font-semibold text-rose-deep"
                                  >
                                    {t("Tạo heo đất tích lũy", "Create a savings piggy bank")}
                                  </button>
                                ) : null}

                                {plan.alternatives.length > 0 ? (
                                  <div className="mt-2.5">
                                    <button
                                      type="button"
                                      onClick={() =>
                                        setExpandedPlans((prev) => ({
                                          ...prev,
                                          [altKey]: !prev[altKey],
                                        }))
                                      }
                                      className="inline-flex items-center gap-1 text-[11.5px] font-semibold text-rose-deep"
                                    >
                                      {showAlts
                                        ? t("Thu gọn phương án khác ▲", "Hide other options ▲")
                                        : t(
                                            `Xem phương án khác (${plan.alternatives.length}) ▼`,
                                            `See other options (${plan.alternatives.length}) ▼`,
                                          )}
                                    </button>
                                    {showAlts ? (
                                      <ul className="mt-2 flex flex-col gap-1.5">
                                        {plan.alternatives.map((alt) => (
                                          <li
                                            key={alt.option_id}
                                            className="rounded-[12px] border border-hairline bg-white px-3 py-2 text-[11.5px]"
                                          >
                                            <div className="flex items-center justify-between gap-2">
                                              <span className="font-semibold text-ink">
                                                {en ? alt.title_en : alt.title_vi}
                                              </span>
                                              <Badge tone={alt.affordable ? "success" : "warning"}>
                                                {alt.affordable
                                                  ? t("Khả thi", "Feasible")
                                                  : t("Áp lực cao", "High pressure")}
                                              </Badge>
                                            </div>
                                            <p className="mt-1 leading-relaxed text-muted">
                                              {humanizeChatText(
                                                en ? alt.description_en : alt.description_vi,
                                              )}
                                            </p>
                                          </li>
                                        ))}
                                      </ul>
                                    ) : null}
                                  </div>
                                ) : null}
                              </div>
                            );
                          })()
                        ) : null}

                        {/* Interactive Cards (hide legacy plan_compare card when K1 plan is present to avoid duplication) */}
                        {turn.response?.cards
                          .filter((card) => !(turn.response?.plan && card.type === "plan_compare"))
                          .map((card, idx) => renderCard(card, idx, turn.id, prevUserText))}

                        {/* Compact collapsible evidence chips so chat reads naturally */}
                        {turn.response &&
                        Object.keys(turn.response.evidence).length > 0 ? (
                          <details className="mt-2.5">
                            <summary className="cursor-pointer select-none text-[11px] font-semibold text-rose-deep">
                              📎 {t("Xem", "See")} {Object.keys(turn.response.evidence).length} {t("bằng chứng từ dữ liệu", "pieces of evidence from your data")}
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
                                    {serverText(ev.label_vi)}
                                  </span>
                                </button>
                              ))}
                            </div>
                          </details>
                        ) : null}

                        {/* Technical details: credit tier, score, control levels A–D, and processing steps */}
                        {(() => {
                          const creditCard = turn.response?.cards.find(
                            (c) => c.type === "credit_readiness",
                          );
                          const creditData = creditCard
                            ? (creditCard.data as unknown as CreditResult)
                            : null;
                          const scamCard = turn.response?.cards.find(
                            (c) => c.type === "scam_alert",
                          );
                          const scamData = scamCard
                            ? (scamCard.data as unknown as ScamResult)
                            : null;
                          const hasTechDetails =
                            steps.length > 0 ||
                            claimsTotal > 0 ||
                            creditData !== null ||
                            scamData !== null;
                          if (!turn.response || !hasTechDetails) return null;
                          return (
                            <details className="mt-2 rounded-[12px] border border-hairline bg-canvas px-2.5 py-1.5">
                              <summary className="flex cursor-pointer select-none flex-wrap items-center justify-between gap-1.5 text-[10.5px] font-semibold text-muted">
                                <span>
                                  ⚙️{" "}
                                  {en
                                    ? "Technical details"
                                    : "Chi tiết kỹ thuật"}
                                </span>
                                {claimsTotal > 0 ? (
                                  <span className="rounded-full bg-success-soft px-2 py-0.5 text-[10px] font-bold text-success tabular-nums">
                                    ✓ {claimsGrounded}/{claimsTotal}{" "}
                                    {en ? "grounded" : "có bằng chứng"}
                                  </span>
                                ) : null}
                              </summary>
                              <div className="mt-2 flex flex-col gap-1.5 border-t border-hairline pt-2 text-[11px] text-body">
                                {creditData ? (
                                  <p>
                                    <span className="font-semibold text-ink">
                                      {t("Xếp hạng nội bộ:", "Internal rating:")}
                                    </span>{" "}
                                    {t("Bậc", "Tier")} {creditData.tier} ·{" "}
                                    {creditData.scorecard_points}/850 {t("điểm", "pts")}
                                  </p>
                                ) : null}
                                {scamData?.risk === "high" ? (
                                  <p>
                                    <span className="font-semibold text-ink">
                                      {t("Mức kiểm soát:", "Control level:")}
                                    </span>{" "}
                                    {t("Mức D (chặn tự động)", "Level D (auto-blocked)")}
                                  </p>
                                ) : null}
                                {steps.length > 0 ? (
                                  <ol className="flex flex-col gap-1">
                                    {steps.map((step, sIdx) => {
                                      const dur = Math.max(0, step.end_ms - step.start_ms);
                                      const dotColor =
                                        step.status === "ok" || step.status === "pass"
                                          ? "bg-success"
                                          : step.status === "error" || step.status === "fail"
                                            ? "bg-danger"
                                            : "bg-warning";
                                      return (
                                        <li
                                          key={`${step.name}_${sIdx}`}
                                          className="flex items-center justify-between gap-2 text-body"
                                        >
                                          <span className="flex items-center gap-1.5">
                                            <span
                                              className={`inline-block h-1.5 w-1.5 rounded-full ${dotColor}`}
                                            />
                                            <span className="font-medium text-ink">
                                              {step.name}
                                            </span>
                                            <span className="text-[10px] text-muted">
                                              ({step.status})
                                            </span>
                                          </span>
                                          <span className="text-[10px] text-muted tabular-nums">
                                            {dur}ms
                                          </span>
                                        </li>
                                      );
                                    })}
                                  </ol>
                                ) : null}
                              </div>
                            </details>
                          );
                        })()}

                        {/* Actions footer: speak, copy, timestamp */}
                        <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-hairline/70 pt-2">
                          <div className="flex items-center gap-1.5">
                            <SpeakReplyButton userId={persona.user_id} text={humanizeChatText(turn.text)} />
                            <button
                              type="button"
                              onClick={() => handleCopy(turn.id, humanizeChatText(turn.text))}
                              className="inline-flex items-center gap-1 rounded-full border border-hairline bg-canvas px-2.5 py-0.5 text-[11px] font-medium text-muted hover:text-ink"
                            >
                              {copiedId === turn.id ? t("✓ Đã chép", "✓ Copied") : t("Sao chép", "Copy")}
                            </button>
                          </div>
                          {turn.time ? (
                            <span className="text-[10px] text-muted tabular-nums">
                              {turn.time}
                            </span>
                          ) : null}
                        </div>

                      </>
                    )}
                  </div>
                </div>
              );
            })}

            {sending ? <TypingBubble question={lastUserQuestion} /> : null}
            <div ref={bottomRef} />
          </div>
        )}
      </div>

      {/* Contextual follow-up questions based on the latest reply (DESIGN.md 6.3) */}
      {messages.length > 0 && !sending ? (
        <div
          aria-label={followUps.length > 0 ? t("Câu hỏi nối tiếp", "Follow-up questions") : t("Câu hỏi gợi ý nhanh", "Suggested questions")}
          className="flex gap-1.5 overflow-x-auto border-t border-hairline bg-canvas px-4 py-2 [scrollbar-width:none]"
        >
          {followUps.length > 0 ? (
            <span className="shrink-0 self-center text-[11px] font-semibold text-muted">
              {t("Hỏi tiếp:", "Ask next:")}
            </span>
          ) : null}
          {quickReplies.map((q) => (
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

      {/* Input form always pinned at the bottom */}
      <form
        onSubmit={onSubmit}
        className="shrink-0 flex items-center gap-2 border-t border-hairline bg-white px-4 py-3"
      >
        <ChatMicButton
          userId={persona.user_id}
          disabled={sending}
          onSentence={(text) => void handleSend(text)}
        />
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={
            en
              ? "Ask Alune or paste a suspicious message..."
              : "Hỏi Alune hoặc dán tin nhắn cần kiểm tra..."
          }
          disabled={sending}
          className="h-11 min-w-0 flex-1 rounded-full border border-hairline-strong bg-canvas px-4 text-[13px] text-ink outline-none focus:border-rose disabled:opacity-60"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="inline-flex h-11 shrink-0 items-center justify-center rounded-full bg-rose px-4 text-[13px] font-semibold text-white disabled:opacity-50"
        >
          {en ? "Send" : "Gửi"}
        </button>
      </form>

      {/* Evidence Drawer (UI-03) */}
      {activeEvidence ? (
        <div
          className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 md:items-center md:p-6"
          onClick={() => setActiveEvidence(null)}
        >
          <div
            className="max-h-[75vh] w-full max-w-[430px] overflow-y-auto rounded-t-[24px] md:max-w-[520px] md:rounded-[24px] bg-white p-5 shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-3 flex items-center justify-between gap-2">
              <p className="text-[15px] font-bold text-ink">
                📎 {en ? "Source Evidence" : "Bằng chứng gốc"}
              </p>
              <button
                type="button"
                onClick={() => setActiveEvidence(null)}
                className="rounded-full bg-canvas px-3 py-1 text-[12px] font-semibold text-muted"
              >
                {en ? "Close" : "Đóng"}
              </button>
            </div>
            <div className="rounded-[14px] border border-hairline bg-blush-50 p-3 text-[13px] font-medium text-ink">
              {serverText(activeEvidence.label_vi)}
            </div>
            <p className="mt-3 mb-1.5 text-[12px] font-semibold text-muted">
              {t("Giao dịch liên quan", "Related transactions")} ({drawerTxs.length}):
            </p>
            {drawerTxs.length > 0 ? (
              <ul>
                {drawerTxs.map((tx) => (
                  <TransactionRow key={tx.tx_id} tx={tx} showDate />
                ))}
              </ul>
            ) : (
              <p className="text-[12px] text-muted">
                {t("Bằng chứng được tính trực tiếp từ quy tắc kiểm tra / mô hình điểm.", "This evidence is computed directly by the check rules or the scoring model.")}
              </p>
            )}
          </div>
        </div>
      ) : null}

      {/* Level B Confirmation Sheet (An: Choose installment -> /api/actions + PinPad) */}
      {pendingB ? (
        <div
          className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 md:items-center md:p-6"
          onClick={handleCancelPendingB}
        >
          <div
            className="w-full max-w-[430px] rounded-t-[24px] md:max-w-[520px] md:rounded-[24px] bg-white p-5 shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <Badge tone="warning">{t("Xác nhận bằng mã PIN", "Confirm with PIN")}</Badge>
            <h2 className="mt-2 font-display text-[18px] font-bold text-ink">
              {pendingB.title}
            </h2>
            <dl className="mt-3 grid grid-cols-2 gap-y-2 rounded-[14px] bg-canvas p-3.5 text-[13px]">
              <dt className="text-muted">{t("Trả mỗi tháng", "Monthly payment")}</dt>
              <dd className="text-right font-bold text-ink">
                {formatVND(pendingB.monthlyPayment)}
              </dd>
              <dt className="text-muted">{t("Số kỳ", "Installments")}</dt>
              <dd className="text-right font-semibold text-ink">
                {pendingB.months} {t("tháng", "months")}
              </dd>
              <dt className="text-muted">{t("Tổng chi phí", "Total cost")}</dt>
              <dd className="text-right font-semibold text-ink">
                {formatVND(pendingB.totalCost)}
              </dd>
            </dl>
            <p className="mt-2.5 text-[11px] text-muted">
              {t(
                "Hành động được xác nhận bằng mã PIN demo trên máy chủ — không phát sinh khoản vay thật.",
                "Confirmed with the demo PIN on the server — no real loan is created.",
              )}
            </p>
            <div className="mt-4 grid grid-cols-2 gap-2.5">
              <button
                type="button"
                onClick={handleCancelPendingB}
                className="h-11 rounded-full border border-hairline-strong bg-white text-[13px] font-semibold text-ink"
              >
                {t("Huỷ", "Cancel")}
              </button>
              <button
                type="button"
                onClick={() => void handleOpenInstallmentPin()}
                className="h-11 rounded-full bg-rose text-[13px] font-semibold text-white"
              >
                {t("Nhập PIN xác nhận", "Enter PIN to confirm")}
              </button>
            </div>
          </div>
        </div>
      ) : null}

      {pinMode && pendingB ? (
        <PinPad
          mode={pinMode}
          summary={`${pendingB.title} (${formatVND(pendingB.monthlyPayment)}/${t("tháng", "mo")})`}
          busy={pinBusy}
          error={pinErr}
          onSubmit={(pin) => void handleInstallmentPin(pin)}
          onCancel={closePin}
        />
      ) : null}

      {/* Drawer for managing chat sessions (select, rename, delete) */}
      {showSessions ? (
        <div
          className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 md:items-center md:p-6"
          onClick={() => {
            setShowSessions(false);
            setEditingSessionId(null);
          }}
        >
          <div
            className="flex max-h-[82vh] w-full max-w-[430px] flex-col rounded-t-[24px] md:max-w-[520px] md:rounded-[24px] bg-white p-5 shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-3 flex items-center justify-between gap-2">
              <div>
                <p className="text-[16px] font-bold text-ink">
                  💬 {en ? "Conversations" : "Các phiên trò chuyện"} ({sessions.length})
                </p>
                <p className="text-[11px] text-muted">
                  {en
                    ? "Select to resume, rename, or delete a chat"
                    : "Chọn để tiếp tục, sửa tên hoặc xóa phiên cũ"}
                </p>
              </div>
              <button
                type="button"
                onClick={() => {
                  setShowSessions(false);
                  setEditingSessionId(null);
                }}
                className="rounded-full bg-canvas px-3 py-1 text-[12px] font-semibold text-muted"
              >
                {t("Đóng", "Close")}
              </button>
            </div>

            <button
              type="button"
              onClick={handleNewChat}
              className="mb-3 inline-flex h-10 w-full shrink-0 items-center justify-center rounded-full bg-rose text-[13px] font-semibold text-white"
            >
              {t("+ Bắt đầu cuộc trò chuyện mới", "+ Start a new chat")}
            </button>

            <div className="flex-1 overflow-y-auto">
              {sessions.length === 0 ? (
                <p className="rounded-[14px] bg-canvas p-4 text-center text-[12px] text-muted">
                  {t("Chưa có phiên trò chuyện nào được lưu. Hãy gửi câu hỏi đầu tiên cho Alune!", "No saved chats yet. Send Alune your first question!")}
                </p>
              ) : (
                <ul className="flex flex-col gap-2">
                  {sessions.map((s) => {
                    const isCurrent = s.id === activeSessionId;
                    const isEditing = editingSessionId === s.id;
                    const lastMsg = s.messages[s.messages.length - 1];
                    return (
                      <li
                        key={s.id}
                        className={`rounded-[14px] border p-3 ${
                          isCurrent
                            ? "border-rose bg-blush-50/70"
                            : "border-hairline bg-canvas"
                        }`}
                      >
                        {isEditing ? (
                          <form
                            onSubmit={(e) => {
                              e.preventDefault();
                              handleSaveRename(s.id);
                            }}
                            className="flex flex-col gap-2"
                          >
                            <input
                              type="text"
                              value={editingTitle}
                              onChange={(e) => setEditingTitle(e.target.value)}
                              maxLength={60}
                              autoFocus
                              placeholder={t("Nhập tên phiên trò chuyện...", "Chat name...")}
                              className="h-9 w-full rounded-[10px] border border-hairline-strong bg-white px-3 text-[13px] text-ink outline-none focus:border-rose"
                            />
                            <div className="flex justify-end gap-2">
                              <button
                                type="button"
                                onClick={() => setEditingSessionId(null)}
                                className="rounded-full border border-hairline-strong bg-white px-3 py-1 text-[11px] font-semibold text-muted"
                              >
                                {t("Hủy", "Cancel")}
                              </button>
                              <button
                                type="submit"
                                disabled={!editingTitle.trim()}
                                className="rounded-full bg-rose px-3.5 py-1 text-[11px] font-semibold text-white disabled:opacity-50"
                              >
                                {t("Lưu tên", "Save name")}
                              </button>
                            </div>
                          </form>
                        ) : (
                          <>
                            <button
                              type="button"
                              onClick={() => handleSelectSession(s.id)}
                              className="w-full text-left"
                            >
                              <div className="flex items-center justify-between gap-2">
                                <p className="truncate text-[13px] font-bold text-ink">
                                  {s.title}
                                </p>
                                {isCurrent ? (
                                  <Badge tone="rose">{t("Đang mở", "Open")}</Badge>
                                ) : null}
                              </div>
                              {lastMsg?.text ? (
                                <p className="mt-0.5 truncate text-[11px] text-body">
                                  {lastMsg.text}
                                </p>
                              ) : null}
                              <p className="mt-1 text-[10px] text-muted">
                                {s.messages.length} {t("tin nhắn", "messages")} · {formatSessionTime(s.updatedAt)}
                              </p>
                            </button>
                            <div className="mt-2 flex items-center justify-end gap-3 border-t border-hairline/70 pt-1.5">
                              <button
                                type="button"
                                onClick={() => handleStartRename(s)}
                                className="text-[11px] font-semibold text-rose-deep"
                              >
                                {t("Sửa tên", "Rename")}
                              </button>
                              <button
                                type="button"
                                onClick={() => setPendingDeleteSession(s)}
                                className="text-[11px] font-semibold text-danger"
                              >
                                {t("Xóa", "Delete")}
                              </button>
                            </div>
                          </>
                        )}
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          </div>
        </div>
      ) : null}

      <ConfirmDialog
        open={pendingDeleteSession !== null}
        title={t("Xóa phiên trò chuyện?", "Delete this chat?")}
        description={
          pendingDeleteSession
            ? t(`Bạn có chắc muốn xóa phiên "${pendingDeleteSession.title}"? Lịch sử tin nhắn trong phiên này sẽ không thể khôi phục.`, `Delete "${pendingDeleteSession.title}"? Its messages cannot be recovered.`)
            : ""
        }
        confirmLabel={t("Xóa phiên", "Delete chat")}
        tone="danger"
        onConfirm={handleConfirmDeleteSession}
        onCancel={() => setPendingDeleteSession(null)}
      />
    </div>
  );
}
