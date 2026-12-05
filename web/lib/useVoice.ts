"use client";

import { useEffect, useRef, useState } from "react";

import { fetchSpeech, getVoiceEngine } from "@/lib/api";

import { t } from "@/lib/i18n";
// Web Speech API: available in Chrome and Edge (as webkitSpeechRecognition), not yet in Firefox.
// Minimal declarations here because TypeScript's lib.dom does not include SpeechRecognition.
interface RecognitionResultList {
  length: number;
  [index: number]: { isFinal: boolean; 0: { transcript: string } };
}
interface Recognition {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  maxAlternatives: number;
  onresult: ((event: { results: RecognitionResultList }) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}
type RecognitionCtor = new () => Recognition;

function recognitionCtor(): RecognitionCtor | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as {
    SpeechRecognition?: RecognitionCtor;
    webkitSpeechRecognition?: RecognitionCtor;
  };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

const MIC_ERRORS: Record<string, () => string> = {
  "not-allowed": () =>
    t("Trình duyệt chưa được cấp quyền micro. Bạn bật quyền micro cho trang này rồi thử lại.", "Microphone access is blocked. Allow the microphone for this page and try again."),
  "service-not-allowed": () =>
    t("Trình duyệt chưa được cấp quyền micro. Bạn bật quyền micro cho trang này rồi thử lại.", "Microphone access is blocked. Allow the microphone for this page and try again."),
  "no-speech": () => t("Mình chưa nghe thấy gì. Bạn thử nói lại nhé.", "I didn't hear anything. Please try again."),
  "audio-capture": () => t("Không tìm thấy micro trên thiết bị này.", "No microphone found on this device."),
  network: () => t("Nhận giọng nói cần có mạng. Bạn kiểm tra kết nối rồi thử lại.", "Voice input needs the internet. Check your connection and try again."),
};

/** Listen for a Vietnamese sentence and read the reply aloud; shared across voice inputs. */
export function useVoice(userId: string, onSentence: (text: string) => void) {
  const [supported, setSupported] = useState<boolean | null>(null);
  const [listening, setListening] = useState(false);
  const [heard, setHeard] = useState("");
  const [micError, setMicError] = useState<string | null>(null);
  const [readAloud, setReadAloud] = useState(true);
  const [noVietnameseVoice, setNoVietnameseVoice] = useState(false);
  // "vieneu": server-side VieNeu-TTS (enabled when running locally); defaults to browser speech
  const [serverVoice, setServerVoice] = useState(false);
  const recognition = useRef<Recognition | null>(null);
  const playing = useRef<{ audio: HTMLAudioElement; url: string } | null>(null);
  const speechRequest = useRef<AbortController | null>(null);

  useEffect(() => {
    // Check only after mounting in the browser so SSR and client HTML match
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSupported(recognitionCtor() !== null);
    // Voice list loads lazily: call once so the browser starts loading it
    if ("speechSynthesis" in window) window.speechSynthesis.getVoices();
    let alive = true;
    getVoiceEngine(userId)
      .then((r) => alive && setServerVoice(r.engine === "vieneu"))
      .catch(() => undefined); // fall back to browser voice if unavailable
    return () => {
      alive = false;
      recognition.current?.abort();
      stopSpeaking();
    };
  }, [userId]);

  function stopSpeaking() {
    speechRequest.current?.abort();
    speechRequest.current = null;
    if (playing.current) {
      playing.current.audio.pause();
      URL.revokeObjectURL(playing.current.url);
      playing.current = null;
    }
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
  }

  async function speak(text: string) {
    if (!readAloud) return;
    stopSpeaking();
    if (serverVoice) {
      const request = new AbortController();
      speechRequest.current = request;
      try {
        const blob = await fetchSpeech(userId, text, request.signal);
        if (request.signal.aborted) return;
        const url = URL.createObjectURL(blob);
        const audio = new Audio(url);
        playing.current = { audio, url };
        audio.onended = () => {
          URL.revokeObjectURL(url);
          if (playing.current?.audio === audio) playing.current = null;
        };
        await audio.play();
        return;
      } catch {
        if (request.signal.aborted) return;
        // Server error or VieNeu disabled: fall back to browser speech below
      }
    }
    speakInBrowser(text);
  }

  function speakInBrowser(text: string) {
    if (!("speechSynthesis" in window)) return;
    const voice = window.speechSynthesis
      .getVoices()
      .find((v) => v.lang.toLowerCase().replace("_", "-").startsWith("vi"));
    if (!voice) {
      // Skip if no Vietnamese voice is installed; an English voice would mispronounce everything
      setNoVietnameseVoice(true);
      return;
    }
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.voice = voice;
    utterance.lang = voice.lang;
    window.speechSynthesis.speak(utterance);
  }

  function start() {
    const Ctor = recognitionCtor();
    if (!Ctor) return;
    stopSpeaking(); // prevent the microphone from picking up the app's own speech
    const rec = new Ctor();
    rec.lang = "vi-VN";
    rec.interimResults = true;
    rec.continuous = false;
    rec.maxAlternatives = 1;
    let finalText = "";
    rec.onresult = (event) => {
      let text = "";
      for (let i = 0; i < event.results.length; i++) {
        text += event.results[i][0].transcript;
        if (event.results[i].isFinal) finalText = text;
      }
      setHeard(text);
    };
    rec.onerror = (event) => {
      if (event.error !== "aborted") {
        setMicError(MIC_ERRORS[event.error]?.() ?? t("Không nhận được giọng nói. Bạn thử lại hoặc gõ câu lệnh nhé.", "No voice input received. Try again or type instead."));
      }
    };
    rec.onend = () => {
      setListening(false);
      recognition.current = null;
      if (finalText) onSentence(finalText);
    };
    recognition.current = rec;
    setHeard("");
    setMicError(null);
    setListening(true);
    rec.start();
  }

  function stop() {
    recognition.current?.stop();
  }

  return {
    supported,
    listening,
    heard,
    setHeard,
    micError,
    readAloud,
    setReadAloud,
    noVietnameseVoice,
    serverVoice,
    start,
    stop,
    speak,
  };
}
