"use client";

import { useState, type FormEvent, type ReactNode } from "react";

import { IconMic } from "@/components/icons";
import type { useVoice } from "@/lib/useVoice";

import { t } from "@/lib/i18n";
interface Props {
  voice: ReturnType<typeof useVoice>;
  title: string;
  example: string;
  placeholder: string;
  submitLabel: string;
  footer: string;
  busy: boolean;
  error: string | null;
  onTyped: (text: string) => void;
  /** Parsed utterance result (draft). */
  children?: ReactNode;
}

/** Shared container: mic button, text command input, transcript display, and read-aloud toggle. */
export function VoiceBox({
  voice,
  title,
  example,
  placeholder,
  submitLabel,
  footer,
  busy,
  error,
  onTyped,
  children,
}: Props) {
  const [typed, setTyped] = useState("");
  const shownError = error ?? voice.micError;

  function handleTyped(e: FormEvent) {
    e.preventDefault();
    voice.setHeard(typed);
    onTyped(typed);
  }

  return (
    <section aria-label={title} className="mb-4 rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={voice.listening ? voice.stop : voice.start}
          disabled={!voice.supported || busy}
          aria-label={voice.listening ? "Dừng nghe" : "Bắt đầu nói"}
          aria-pressed={voice.listening}
          className={`inline-flex h-12 w-12 shrink-0 items-center justify-center rounded-full text-white transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:opacity-50 ${
            voice.listening ? "bg-rose-deep motion-safe:animate-pulse" : "bg-rose"
          }`}
        >
          <IconMic className="h-6 w-6" />
        </button>
        <div className="min-w-0">
          <p className="text-[14px] font-semibold text-ink">
            {voice.listening ? t("Mình đang nghe...", "Listening...") : busy ? t("Mình đang đọc câu bạn nói...", "Reading what you said...") : title}
          </p>
          <p className="text-[12px] text-muted">{example}</p>
        </div>
      </div>

      {voice.supported === false ? (
        <p className="mt-3 rounded-[12px] bg-warning-soft px-3 py-2 text-[12px] text-ink">
          {t("Trình duyệt này chưa nhận được giọng nói. Bạn dùng Chrome hoặc Edge, hoặc gõ câu lệnh bên dưới.", "This browser can't take voice input. Use Chrome or Edge, or type below.")}
        </p>
      ) : null}

      <p aria-live="polite" className="mt-3 min-h-[1.25rem] text-[13px] text-body">
        {voice.heard ? <>{t("Bạn nói", "You said")}: “{voice.heard}”</> : null}
      </p>

      <form onSubmit={handleTyped} className="mt-2 flex gap-2">
        <input
          type="text"
          value={typed}
          onChange={(e) => setTyped(e.target.value)}
          placeholder={placeholder}
          aria-label={placeholder}
          maxLength={300}
          className="h-10 min-w-0 flex-1 rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
        />
        <button
          type="submit"
          disabled={busy || !typed.trim()}
          className="h-10 shrink-0 rounded-full border border-hairline-strong bg-white px-4 text-[13px] font-semibold text-ink disabled:opacity-50"
        >
          {submitLabel}
        </button>
      </form>

      {shownError ? (
        <p role="alert" className="mt-3 rounded-[12px] bg-danger-bg px-3 py-2 text-[12px] text-ink">
          {shownError}
        </p>
      ) : null}

      {children}

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-muted">
        <label className="inline-flex items-center gap-1.5">
          <input
            type="checkbox"
            checked={voice.readAloud}
            onChange={(e) => voice.setReadAloud(e.target.checked)}
            className="accent-rose"
          />
          {t("Đọc lại bằng giọng nói", "Read back aloud")}
        </label>
        {voice.serverVoice ? (
          <span>{t("Giọng đọc", "Voice")}: VieNeu-TTS</span>
        ) : voice.noVietnameseVoice ? (
          <span>{t("Thiết bị chưa có giọng đọc tiếng Việt.", "This device has no Vietnamese voice.")}</span>
        ) : null}
      </div>
      <p className="mt-1 text-[11px] text-muted">
        {footer} {t("Chrome và Edge gửi âm thanh tới máy chủ của hãng để đổi thành chữ.", "Chrome and Edge send the audio to their servers to turn it into text.")}
      </p>
    </section>
  );
}
