"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

import { IconMic } from "@/components/icons";
import {
  fetchSpeech,
  getVoiceEngine,
  parseVoice,
  type VoiceContact,
  type VoiceDraft,
} from "@/lib/api";

// Web Speech API: Chrome và Edge có (tên webkitSpeechRecognition), Firefox chưa có.
// Khai báo tối thiểu ở đây vì lib.dom của TypeScript chưa có SpeechRecognition.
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

const MIC_ERRORS: Record<string, string> = {
  "not-allowed": "Trình duyệt chưa được cấp quyền micro. Bạn bật quyền micro cho trang này rồi thử lại.",
  "service-not-allowed": "Trình duyệt chưa được cấp quyền micro. Bạn bật quyền micro cho trang này rồi thử lại.",
  "no-speech": "Mình chưa nghe thấy gì. Bạn thử nói lại nhé.",
  "audio-capture": "Không tìm thấy micro trên thiết bị này.",
  network: "Nhận giọng nói cần có mạng. Bạn kiểm tra kết nối rồi thử lại.",
};

interface Props {
  userId: string;
  // Bản nháp chỉ điền form; trang chuyển tiền vẫn bắt bấm Kiểm tra và nhập PIN
  onDraft: (draft: VoiceDraft) => void;
}

export function VoiceCommand({ userId, onDraft }: Props) {
  const [supported, setSupported] = useState<boolean | null>(null);
  const [listening, setListening] = useState(false);
  const [heard, setHeard] = useState("");
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [draft, setDraft] = useState<VoiceDraft | null>(null);
  const [readAloud, setReadAloud] = useState(true);
  const [noVietnameseVoice, setNoVietnameseVoice] = useState(false);
  // "vieneu": server đọc bằng VieNeu-TTS (bật khi chạy local); mặc định trình duyệt tự đọc
  const [serverVoice, setServerVoice] = useState(false);
  const recognition = useRef<Recognition | null>(null);
  const playing = useRef<{ audio: HTMLAudioElement; url: string } | null>(null);
  const speechRequest = useRef<AbortController | null>(null);

  useEffect(() => {
    // Chỉ kiểm tra sau khi vào trình duyệt, để HTML lúc render server và client giống nhau
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSupported(recognitionCtor() !== null);
    // Danh sách giọng đọc tải chậm: gọi một lần để trình duyệt bắt đầu nạp
    if ("speechSynthesis" in window) window.speechSynthesis.getVoices();
    let alive = true;
    getVoiceEngine(userId)
      .then((r) => alive && setServerVoice(r.engine === "vieneu"))
      .catch(() => undefined); // không hỏi được thì dùng giọng trình duyệt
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
        // Server lỗi hoặc tắt VieNeu: đọc bằng giọng trình duyệt bên dưới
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
      // Không có giọng tiếng Việt thì thôi, đọc bằng giọng tiếng Anh sẽ sai hết
      setNoVietnameseVoice(true);
      return;
    }
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.voice = voice;
    utterance.lang = voice.lang;
    window.speechSynthesis.speak(utterance);
  }

  async function understand(text: string) {
    const said = text.trim();
    if (!said) return;
    setBusy(true);
    setError(null);
    try {
      const result = await parseVoice(userId, said);
      setDraft(result);
      onDraft(result);
      void speak(result.spoken_vi);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không kết nối được máy chủ.");
    } finally {
      setBusy(false);
    }
  }

  function startListening() {
    const Ctor = recognitionCtor();
    if (!Ctor) return;
    stopSpeaking(); // không để micro nghe lại chính giọng đọc của app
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
        setError(MIC_ERRORS[event.error] ?? "Không nhận được giọng nói. Bạn thử lại hoặc gõ câu lệnh nhé.");
      }
    };
    rec.onend = () => {
      setListening(false);
      recognition.current = null;
      if (finalText) void understand(finalText);
    };
    recognition.current = rec;
    setHeard("");
    setError(null);
    setDraft(null);
    setListening(true);
    rec.start();
  }

  function stopListening() {
    recognition.current?.stop();
  }

  function handleTyped(e: FormEvent) {
    e.preventDefault();
    setHeard(typed);
    void understand(typed);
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
    <section
      aria-label="Chuyển tiền bằng giọng nói"
      className="mb-4 rounded-[20px] border border-hairline bg-white p-4 shadow-sm"
    >
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={listening ? stopListening : startListening}
          disabled={!supported || busy}
          aria-label={listening ? "Dừng nghe" : "Bắt đầu nói"}
          aria-pressed={listening}
          className={`inline-flex h-12 w-12 shrink-0 items-center justify-center rounded-full text-white transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand disabled:opacity-50 ${
            listening ? "bg-rose-deep motion-safe:animate-pulse" : "bg-rose"
          }`}
        >
          <IconMic className="h-6 w-6" />
        </button>
        <div className="min-w-0">
          <p className="text-[14px] font-semibold text-ink">
            {listening ? "Mình đang nghe..." : busy ? "Mình đang đọc câu bạn nói..." : "Nói để chuyển tiền"}
          </p>
          <p className="text-[12px] text-muted">
            Ví dụ: “Chuyển cho Khoa 150 nghìn tiền sách”
          </p>
        </div>
      </div>

      {supported === false ? (
        <p className="mt-3 rounded-[12px] bg-warning-soft px-3 py-2 text-[12px] text-ink">
          Trình duyệt này chưa nhận được giọng nói. Bạn dùng Chrome hoặc Edge, hoặc gõ câu lệnh
          bên dưới.
        </p>
      ) : null}

      <p aria-live="polite" className="mt-3 min-h-[1.25rem] text-[13px] text-body">
        {heard ? <>Bạn nói: “{heard}”</> : null}
      </p>

      <form onSubmit={handleTyped} className="mt-2 flex gap-2">
        <input
          type="text"
          value={typed}
          onChange={(e) => setTyped(e.target.value)}
          placeholder="Hoặc gõ câu lệnh ở đây"
          aria-label="Câu lệnh chuyển tiền"
          maxLength={300}
          className="h-10 min-w-0 flex-1 rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
        />
        <button
          type="submit"
          disabled={busy || !typed.trim()}
          className="h-10 shrink-0 rounded-full border border-hairline-strong bg-white px-4 text-[13px] font-semibold text-ink disabled:opacity-50"
        >
          Điền form
        </button>
      </form>

      {error ? (
        <p role="alert" className="mt-3 rounded-[12px] bg-danger-bg px-3 py-2 text-[12px] text-ink">
          {error}
        </p>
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

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-muted">
        <label className="inline-flex items-center gap-1.5">
          <input
            type="checkbox"
            checked={readAloud}
            onChange={(e) => setReadAloud(e.target.checked)}
            className="accent-rose"
          />
          Đọc lại bằng giọng nói
        </label>
        {serverVoice ? (
          <span>Giọng đọc: VieNeu-TTS</span>
        ) : noVietnameseVoice ? (
          <span>Thiết bị chưa có giọng đọc tiếng Việt.</span>
        ) : null}
      </div>
      <p className="mt-1 text-[11px] text-muted">
        Giọng nói chỉ điền form, không tự chuyển tiền. Chrome và Edge gửi âm thanh tới máy chủ của
        hãng để đổi thành chữ.
      </p>
    </section>
  );
}
