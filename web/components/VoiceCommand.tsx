"use client";

import { useState } from "react";

import { VoiceBox } from "@/components/VoiceBox";
import { parseVoice, type VoiceContact, type VoiceDraft } from "@/lib/api";
import { useVoice } from "@/lib/useVoice";

import { t } from "@/lib/i18n";
import { serverText } from "@/lib/serverText";
interface Props {
  userId: string;
  // Bản nháp chỉ điền form; trang chuyển tiền vẫn bắt bấm Kiểm tra và nhập PIN
  onDraft: (draft: VoiceDraft) => void;
}

export function VoiceCommand({ userId, onDraft }: Props) {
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
      readback_vi: t(`Đã chọn ${contact.name} (${contact.account}).`, `Selected ${contact.name} (${contact.account}).`),
    };
    setDraft(picked);
    onDraft(picked);
  }

  const missing = draft?.missing ?? [];
  const candidates = draft?.candidates ?? [];

  return (
    <VoiceBox
      voice={voice}
      title={t("Nói để chuyển tiền", "Say it to transfer")}
      example={t("Ví dụ: “Chuyển cho Khoa 150 nghìn tiền sách”", "Speak Vietnamese, e.g. “Chuyển cho Khoa 150 nghìn tiền sách” (send Khoa 150k for books)")}
      placeholder={t("Hoặc gõ câu lệnh ở đây", "Or type the command here")}
      submitLabel={t("Điền form", "Fill form")}
      footer={t("Giọng nói chỉ điền form, không tự chuyển tiền.", "Voice only fills the form; it never sends money by itself.")}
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
            {serverText(draft.readback_vi)}
          </p>
          {candidates.length > 0 ? (
            <div className="mt-2 flex flex-wrap gap-2">
              <span className="text-[12px] text-muted">{t("Bạn muốn chuyển cho ai?", "Who do you want to send to?")}</span>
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
              {t("Mình đã điền form bên dưới. Bạn kiểm tra lại rồi bấm “Kiểm tra & Chuyển tiền”.", "The form below is filled in. Check it, then tap “Check & Transfer”.")}
            </p>
          ) : null}
        </div>
      ) : null}
    </VoiceBox>
  );
}
