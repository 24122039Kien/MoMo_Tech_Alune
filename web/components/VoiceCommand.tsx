"use client";

import { useState } from "react";

import { VoiceBox } from "@/components/VoiceBox";
import { parseVoice, type VoiceContact, type VoiceDraft } from "@/lib/api";
import { useLanguage } from "@/lib/i18n";
import { useVoice } from "@/lib/useVoice";

interface Props {
  userId: string;
  // Bản nháp chỉ điền form; trang chuyển tiền vẫn bắt bấm Kiểm tra và nhập PIN
  onDraft: (draft: VoiceDraft) => void;
}

export function VoiceCommand({ userId, onDraft }: Props) {
  const en = useLanguage() === "en";
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState<VoiceDraft | null>(null);
  const voice = useVoice(userId, (text) => void understand(text));

  async function understand(text: string) {
    const said = text.trim();
    if (!said) return;
    setBusy(true);
    setError(null);
    setDraft(null);
    try {
      const result = await parseVoice(userId, said);
      setDraft(result);
      onDraft(result);
      void voice.speak(result.spoken_vi);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không kết nối được máy chủ.");
    } finally {
      setBusy(false);
    }
  }

  function pick(contact: VoiceContact) {
    if (!draft) return;
    const picked: VoiceDraft = {
      ...draft,
      recipient_name: contact.name,
      recipient_account: contact.account,
      known_contact: true,
      candidates: [],
      missing: (draft.missing ?? []).filter((m) => m !== "account" && m !== "recipient"),
      readback_vi: `Đã chọn ${contact.name} (${contact.account}).`,
    };
    setDraft(picked);
    onDraft(picked);
  }

  const missing = draft?.missing ?? [];
  const candidates = draft?.candidates ?? [];

  return (
    <VoiceBox
      voice={voice}
      title={en ? "Speak to transfer money" : "Nói để chuyển tiền"}
      example={
        en
          ? 'Example: "Transfer 150k to Khoa for books"'
          : "Ví dụ: “Chuyển cho Khoa 150 nghìn tiền sách”"
      }
      placeholder={en ? "Or type a transfer command here" : "Hoặc gõ câu lệnh ở đây"}
      submitLabel={en ? "Fill form" : "Điền form"}
      footer={
        en
          ? "Voice only fills the form — never transfers automatically."
          : "Giọng nói chỉ điền form, không tự chuyển tiền."
      }
      busy={busy}
      error={error}
      onTyped={(text) => void understand(text)}
    >
      {draft ? (
        <div
          aria-live="polite"
          className={`mt-3 rounded-[12px] px-3 py-2 text-[13px] ${
            missing.length ? "border border-warning-line bg-warning-bg text-ink" : "bg-success-soft text-ink"
          }`}
        >
          <p className="font-medium">
            {missing.length ? "⚠️ " : "✓ "}
            {draft.readback_vi}
          </p>
          {candidates.length > 0 ? (
            <div className="mt-2 flex flex-wrap gap-2">
              <span className="text-[12px] text-muted">Bạn muốn chuyển cho ai?</span>
              {candidates.map((c) => (
                <button
                  key={c.account}
                  type="button"
                  onClick={() => pick(c)}
                  className="rounded-full border border-hairline-strong bg-white px-3 py-1 text-[12px] font-semibold text-ink"
                >
                  {c.name} · {c.account}
                </button>
              ))}
            </div>
          ) : null}
          {!missing.length ? (
            <p className="mt-1 text-[12px] text-muted">
              Mình đã điền form bên dưới. Bạn kiểm tra lại rồi bấm “Kiểm tra &amp; Chuyển tiền”.
            </p>
          ) : null}
        </div>
      ) : null}
    </VoiceBox>
  );
}
