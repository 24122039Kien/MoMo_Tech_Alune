"use client";

import { t } from "@/lib/i18n";
import { useEffect, useRef, useState } from "react";

import { fetchSpeech } from "@/lib/api";

interface Props {
  userId: string;
  text: string;
}

/** Nút nhỏ dưới mỗi câu trả lời của Alune để nghe đọc bằng tiếng Việt (VieNeu-TTS hoặc giọng trình duyệt). */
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

    // Thử giọng server (VieNeu-TTS) trước nếu server đang bật; nếu không (503) tự chuyển sang giọng trình duyệt
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      const blob = await fetchSpeech(userId, clean.slice(0, 600), controller.signal);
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
    const utt = new SpeechSynthesisUtterance(clean);
    utt.lang = "vi-VN";
    const viVoice = window.speechSynthesis
      .getVoices()
      .find((v) => v.lang.toLowerCase().replace("_", "-").startsWith("vi"));
    if (viVoice) utt.voice = viVoice;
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
