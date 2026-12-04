"use client";

import { t } from "@/lib/i18n";
import { useEffect, useRef, useState } from "react";

import { fetchSpeech } from "@/lib/api";

interface Props {
  userId: string;
  text: string;
}

/** Nút nhỏ dưới mỗi câu trả lời của Alune để nghe đọc bằng tiếng Việt (VieNeu-TTS hoặc giọng trình duyệt). */
// Server chỉ nhận tối đa 300 ký tự mỗi lần: lấy các câu đầu cho vừa, đừng cắt giữa câu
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

    // Thử giọng server (VieNeu-TTS) trước nếu server đang bật; nếu không (503) tự chuyển sang giọng trình duyệt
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
      // Không có giọng tiếng Việt thì không đọc: giọng tiếng Anh đọc tiếng Việt sẽ sai hết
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
