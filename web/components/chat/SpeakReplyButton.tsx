"use client";

import { t } from "@/lib/i18n";
import { useEffect, useRef, useState } from "react";

import { fetchSpeech } from "@/lib/api";

interface Props {
  userId: string;
  text: string;
}

/** Small button below each Alune reply to read it aloud in Vietnamese (VieNeu-TTS or browser voice). */
// Server accepts at most 300 chars per request: take the leading sentences to fit without cutting mid-sentence
const SERVER_MAX = 300;
function forServer(text: string): string {
  if (text.length <= SERVER_MAX) return text;
  const head = text.slice(0, SERVER_MAX);
  const end = Math.max(head.lastIndexOf(". "), head.lastIndexOf("! "), head.lastIndexOf("? "));
  if (end > 60) return head.slice(0, end + 1);
  const space = head.lastIndexOf(" ");
  return space > 0 ? head.slice(0, space) : head;
}

export function SpeakReplyButton({ userId, text }: Props) {
  const [playing, setPlaying] = useState(false);
  const audioRef = useRef<{ el: HTMLAudioElement; url: string } | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  function stop() {
    abortRef.current?.abort();
    abortRef.current = null;
    if (audioRef.current) {
      audioRef.current.el.pause();
      URL.revokeObjectURL(audioRef.current.url);
      audioRef.current = null;
    }
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    setPlaying(false);
  }

  useEffect(() => stop, []);

  async function handleToggle() {
    if (playing) {
      stop();
      return;
    }
    const clean = text.replace(/[✨📎⚠️⛔🎉👍💡]/g, "").trim();
    if (!clean) return;
    setPlaying(true);

    // Try server voice (VieNeu-TTS) first if enabled; otherwise (503) fall back to browser speech synthesis
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      const blob = await fetchSpeech(userId, forServer(clean), controller.signal);
      if (controller.signal.aborted) return;
      const url = URL.createObjectURL(blob);
      const el = new Audio(url);
      audioRef.current = { el, url };
      el.onended = () => stop();
      el.onerror = () => stop();
      await el.play();
      return;
    } catch {
      if (controller.signal.aborted) return;
    }

    if (typeof window === "undefined" || !("speechSynthesis" in window)) {
      setPlaying(false);
      return;
    }
    window.speechSynthesis.cancel();
    const viVoice = window.speechSynthesis
      .getVoices()
      .find((v) => v.lang.toLowerCase().replace("_", "-").startsWith("vi"));
    if (!viVoice) {
      // Do not speak if no Vietnamese voice is available: an English voice reading Vietnamese sounds completely wrong
      setPlaying(false);
      return;
    }
    const utt = new SpeechSynthesisUtterance(clean);
    utt.voice = viVoice;
    utt.lang = viVoice.lang;
    utt.onend = () => setPlaying(false);
    utt.onerror = () => setPlaying(false);
    window.speechSynthesis.speak(utt);
  }

  return (
    <button
      type="button"
      onClick={() => void handleToggle()}
      className="inline-flex items-center gap-1 rounded-full border border-hairline bg-canvas px-2.5 py-0.5 text-[11px] font-medium text-muted hover:text-rose-deep"
    >
      <span aria-hidden>{playing ? "⏹️" : "🔊"}</span>
      <span>{playing ? t("Dừng", "Stop") : t("Nghe", "Listen")}</span>
    </button>
  );
}
