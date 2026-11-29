"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { HealthBadge } from "@/components/HealthBadge";
import { SkeletonBlock } from "@/components/ui";
import { sendChat, type ChatResponse } from "@/lib/api";
import { usePersona } from "@/lib/session";

interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  text: string;
  response?: ChatResponse;
  error?: string;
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
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (session.status === "none") router.replace("/");
  }, [session.status, router]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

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

    const userTurn: ChatTurn = {
      id: `u_${Date.now()}`,
      role: "user",
      text,
    };
    setMessages((prev) => [...prev, userTurn]);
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

  return (
    <div className="flex min-h-0 flex-1 flex-col bg-canvas">
      {/* Header */}
      <header className="flex items-center justify-between border-b border-hairline bg-white px-5 py-3.5">
        <div>
          <h1 className="font-display text-[18px] font-bold text-ink">
            Trò chuyện với Alune
          </h1>
          <p className="text-[11px] text-muted">
            Trợ lý AI kèm bằng chứng từ dữ liệu của {persona.display_name}
          </p>
        </div>
        <HealthBadge />
      </header>

      {/* Messages area */}
      <div className="flex-1 overflow-y-auto px-4 py-4">
        {messages.length === 0 ? (
          <div className="flex flex-col gap-3">
            <div className="rounded-[18px] border border-hairline bg-white p-4 shadow-sm">
              <p className="text-[14px] font-semibold text-ink">
                Chào {persona.display_name} 👋
              </p>
              <p className="mt-1 text-[13px] leading-relaxed text-muted">
                Bạn có thể hỏi Alune về khoản mua trả góp, bậc sẵn sàng tín dụng,
                hoặc dán tin nhắn đáng ngờ để kiểm tra lừa đảo.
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
                  <div className="max-w-[92%] rounded-[18px] rounded-bl-sm border border-hairline bg-white p-3.5 shadow-sm">
                    {turn.error ? (
                      <p className="text-[13px] text-danger">{turn.error}</p>
                    ) : (
                      <>
                        {turn.response?.recommendation ? (
                          <div className="mb-2 inline-flex items-center gap-1.5 rounded-full bg-blush-50 px-3 py-1 text-[11px] font-semibold text-rose-deep">
                            <span>✨</span>
                            <span>{turn.response.recommendation.title_vi}</span>
                          </div>
                        ) : null}

                        <div className="whitespace-pre-line text-[13px] leading-relaxed text-ink">
                          {turn.text}
                        </div>

                        {/* Evidence pills */}
                        {turn.response &&
                        Object.keys(turn.response.evidence).length > 0 ? (
                          <details className="mt-3 rounded-[12px] bg-canvas p-2.5">
                            <summary className="cursor-pointer text-[11px] font-semibold text-rose-deep">
                              Xem {Object.keys(turn.response.evidence).length} bằng
                              chứng xác thực
                            </summary>
                            <ul className="mt-2 flex flex-col gap-1.5 text-[11px] text-body">
                              {Object.values(turn.response.evidence).map((ev) => (
                                <li
                                  key={ev.evidence_id}
                                  className="rounded-[8px] bg-white px-2.5 py-1.5 border border-hairline"
                                >
                                  {ev.label_vi}
                                </li>
                              ))}
                            </ul>
                          </details>
                        ) : null}

                        {/* Meta info */}
                        {turn.response?.meta ? (
                          <p className="mt-2 text-[10px] text-muted">
                            {turn.response.meta.tools_called.length > 0
                              ? `Công cụ: ${turn.response.meta.tools_called.join(", ")} · `
                              : ""}
                            {turn.response.meta.latency_ms}ms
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
                  Alune đang phân tích dữ liệu...
                </div>
              </div>
            ) : null}
            <div ref={bottomRef} />
          </div>
        )}
      </div>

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
          className="h-10 flex-1 rounded-full border border-hairline-strong bg-canvas px-4 text-[13px] text-ink outline-none focus:border-rose disabled:opacity-60"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="inline-flex h-10 shrink-0 items-center justify-center rounded-full bg-rose px-4 text-[13px] font-semibold text-white disabled:opacity-50"
        >
          Gửi
        </button>
      </form>
    </div>
  );
}
