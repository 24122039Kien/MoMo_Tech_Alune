"use client";

import { useState } from "react";

import { VoiceBox } from "@/components/VoiceBox";
import {
  parseVoiceMany,
  type VoiceBatchDraft,
  type VoiceContact,
  type VoiceDraft,
} from "@/lib/api";
import { useVoice } from "@/lib/useVoice";

import { t } from "@/lib/i18n";
import { serverText } from "@/lib/serverText";
interface Props {
  userId: string;
  // Draft only fills the form; the transfer page still requires clicking Check and entering PIN
  onDraft: (draft: VoiceDraft) => void;
  // When the utterance has 2–5 recipients -> switch to the per-recipient confirmation screen
  onBatchDraft?: (batch: VoiceBatchDraft) => void;
}

export function VoiceCommand({ userId, onDraft, onBatchDraft }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState<VoiceDraft | null>(null);
  const [batchNote, setBatchNote] = useState<string | null>(null);
  const voice = useVoice(userId, (text) => void understand(text));

  async function understand(text: string) {
    const said = text.trim();
    if (!said) return;
    setBusy(true);
    setError(null);
    setDraft(null);
    setBatchNote(null);
    try {
      const batch = await parseVoiceMany(userId, said);
      if (batch.issue_vi) {
        setError(serverText(batch.issue_vi));
        void voice.speak(batch.spoken_vi);
        return;
      }
      if (batch.transfers.length >= 2 && onBatchDraft) {
        setBatchNote(serverText(batch.readback_vi));
        onBatchDraft(batch);
        void voice.speak(batch.spoken_vi);
        return;
      }
      if (batch.transfers.length === 1) {
        const single = batch.transfers[0];
        setDraft(single);
        onDraft(single);
        void voice.speak(batch.spoken_vi || single.spoken_vi);
      } else {
        setError(serverText(batch.readback_vi));
      }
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
      title={t("Nói để chuyển tiền (1 hoặc nhiều người)", "Say it to transfer (1 or more people)")}
      example={t(
        "Ví dụ: “Chuyển cho Khoa 150 nghìn tiền sách” hoặc “Chuyển cho Khoa 100 nghìn và Lan 200 nghìn”",
        "Speak Vietnamese, e.g. “Chuyển cho Khoa 100 nghìn và Lan 200 nghìn” (send Khoa 100k and Lan 200k)",
      )}
      placeholder={t("Hoặc gõ câu lệnh ở đây", "Or type the command here")}
      submitLabel={t("Điền form", "Fill form")}
      footer={t("Giọng nói chỉ điền form, không tự chuyển tiền.", "Voice only fills the form; it never sends money by itself.")}
      busy={busy}
      error={error}
      onTyped={(text) => void understand(text)}
    >
      {batchNote ? (
        <div
          aria-live="polite"
          className="mt-3 rounded-[12px] bg-success-soft px-3 py-2 text-[13px] text-ink"
        >
          <p className="font-medium">✓ {batchNote}</p>
        </div>
      ) : null}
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
