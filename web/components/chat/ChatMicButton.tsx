"use client";

import { IconMic } from "@/components/icons";
import { useVoice } from "@/lib/useVoice";

import { t } from "@/lib/i18n";
interface Props {
  userId: string;
  disabled?: boolean;
  /** Final recognized sentence (end of utterance): sent directly to Alune by the chat page. */
  onSentence: (text: string) => void;
}

/** Microphone button next to the chat input: speak Vietnamese to ask Alune, showing live transcript while listening. */
export function ChatMicButton({ userId, disabled, onSentence }: Props) {
  const voice = useVoice(userId, onSentence);
  const unsupported = voice.supported === false;

  return (
    <>
      {voice.listening || voice.micError ? (
        <div
          role={voice.micError ? "alert" : "status"}
          aria-live="polite"
          className="absolute inset-x-4 bottom-[64px] z-20 rounded-[14px] border border-hairline bg-white px-3.5 py-2 text-[12px] text-ink shadow-md"
        >
          {voice.micError ? (
            <span className="text-danger">{voice.micError}</span>
          ) : (
            <>
              <span className="font-semibold text-rose-deep">{t("🎙️ Mình đang nghe…", "🎙️ Listening…")}</span>{" "}
              {voice.heard ? <span>“{voice.heard}”</span> : <span className="text-muted">{t("bạn cứ nói đi", "go ahead and speak")}</span>}
            </>
          )}
        </div>
      ) : null}
      <button
        type="button"
        onClick={voice.listening ? voice.stop : voice.start}
        disabled={disabled || unsupported}
        aria-label={voice.listening ? "Dừng nghe" : "Nói để hỏi Alune"}
        aria-pressed={voice.listening}
        title={unsupported ? "Trình duyệt chưa hỗ trợ giọng nói" : "Nói để hỏi Alune"}
        className={`inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-full border text-white transition-colors disabled:opacity-40 ${
          voice.listening
            ? "border-rose-deep bg-rose-deep motion-safe:animate-pulse"
            : "border-rose bg-rose"
        }`}
      >
        <IconMic className="h-5 w-5" />
      </button>
    </>
  );
}
