"use client";

import { useState } from "react";

import { VoiceBox } from "@/components/VoiceBox";
import { parseVoiceRecord, type VoiceRecordDraft } from "@/lib/api";
import { getCategoryLabel } from "@/lib/categories";
import { formatVND } from "@/lib/format";
import { useLanguage } from "@/lib/i18n";
import { saveRecord } from "@/lib/records";
import type { Category } from "@/lib/types";
import { useVoice } from "@/lib/useVoice";

interface Props {
  userId: string;
  onSaved: (message: string) => void;
}

/** Nói để ghi thu chi hoặc chia tiền nhóm. Chỉ lưu sau khi người dùng bấm Lưu. */
export function VoiceRecord({ userId, onSaved }: Props) {
  const en = useLanguage() === "en";
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState<VoiceRecordDraft | null>(null);
  const [fromWallet, setFromWallet] = useState(false);
  const voice = useVoice(userId, (text) => void understand(text));

  async function understand(text: string) {
    const said = text.trim();
    if (!said) return;
    setBusy(true);
    setError(null);
    setDraft(null);
    try {
      const result = await parseVoiceRecord(userId, said);
      setDraft(result);
      setFromWallet(result.source === "wallet");
      void voice.speak(result.spoken_vi);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không kết nối được máy chủ.");
    } finally {
      setBusy(false);
    }
  }

  async function save() {
    if (!draft?.amount || busy) return;
    setBusy(true);
    setError(null);
    const income = draft.kind === "income";
    const title = draft.counterparty || "Khoản mới";
    try {
      await saveRecord(userId, {
        amount: income ? draft.amount : -draft.amount,
        category: (draft.category ?? "other") as Category,
        counterparty: title,
        note:
          draft.kind === "split" && draft.total
            ? `Phần của bạn khi chia ${formatVND(draft.total)} cho ${draft.shares?.length ?? 0} người`
            : "Ghi bằng giọng nói",
        source: fromWallet ? "wallet" : "cash",
        date: draft.date,
      });
      setDraft(null);
      voice.setHeard("");
      onSaved(`Đã lưu ${income ? "khoản thu" : "khoản chi"} ${formatVND(draft.amount)}: ${title}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không lưu được. Bạn thử lại nhé.");
    } finally {
      setBusy(false);
    }
  }

  const ready = Boolean(draft?.amount) && !(draft?.missing ?? []).length;
  const shares = draft?.shares ?? [];

  return (
    <div className="mx-5">
      <VoiceBox
        voice={voice}
        title={en ? "Speak to log income/expense" : "Nói để ghi thu chi"}
        example={
          en
            ? 'Examples: "Lunch 35k", "Mom sent 2M", "Split 300k for 4 people"'
            : "Ví dụ: “Ăn trưa 35 nghìn”, “Mẹ gửi 2 triệu”, “Chia 300 nghìn cho 4 người”"
        }
        placeholder={en ? "Or type an expense/income here" : "Hoặc gõ khoản cần ghi"}
        submitLabel={en ? "Parse" : "Đọc"}
        footer={
          en
            ? "Only saved after you tap Save — never transfers money."
            : "Chỉ ghi chép sau khi bạn bấm Lưu, không chuyển tiền cho ai."
        }
        busy={busy}
        error={error}
        onTyped={(text) => void understand(text)}
      >
        {draft ? (
          <div
            aria-live="polite"
            className={`mt-3 rounded-[12px] px-3 py-2 text-[13px] ${
              ready ? "bg-success-soft text-ink" : "border border-warning-line bg-warning-bg text-ink"
            }`}
          >
            <p className="font-medium">
              {ready ? "✓ " : "⚠️ "}
              {draft.readback_vi}
            </p>
            {ready && shares.length > 0 ? (
              <ul className="mt-2 flex flex-col gap-0.5 text-[12px]">
                {shares.map((s, i) => (
                  <li key={`${s.name}-${i}`} className="flex justify-between gap-2">
                    <span>{s.name}</span>
                    <span className="font-semibold tabular-nums">{formatVND(s.amount)}</span>
                  </li>
                ))}
              </ul>
            ) : null}
            {ready ? (
              <>
                <p className="mt-2 text-[12px] text-muted">
                  {getCategoryLabel((draft.category ?? "other") as Category, en ? "en" : "vi")}
                  {draft.date ? ` · ${en ? "date" : "ngày"} ${draft.date.split("-").reverse().join("/")}` : ""}
                </p>
                <label className="mt-1 flex items-center gap-1.5 text-[12px]">
                  <input
                    type="checkbox"
                    checked={fromWallet}
                    onChange={(e) => setFromWallet(e.target.checked)}
                    className="accent-rose"
                  />
                  {en
                    ? "Apply to wallet balance (uncheck for cash)"
                    : "Tính vào số dư ví (bỏ chọn nếu là tiền mặt)"}
                </label>
                <div className="mt-2 flex gap-2">
                  <button
                    type="button"
                    onClick={() => void save()}
                    disabled={busy}
                    className="h-9 flex-1 rounded-full bg-rose text-[13px] font-semibold text-white disabled:opacity-50"
                  >
                    {en ? "Save" : "Lưu"} {formatVND(draft.amount!)}
                  </button>
                  <button
                    type="button"
                    onClick={() => setDraft(null)}
                    className="h-9 rounded-full border border-hairline-strong bg-white px-4 text-[13px] font-semibold text-ink"
                  >
                    {en ? "Discard" : "Bỏ"}
                  </button>
                </div>
              </>
            ) : null}
          </div>
        ) : null}
      </VoiceBox>
    </div>
  );
}
