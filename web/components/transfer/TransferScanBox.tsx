"use client";

import { useRef, useState, type ChangeEvent, type FormEvent } from "react";

import { Badge } from "@/components/ui";
import { scanTransfer, type TransferScanResponse } from "@/lib/api";
import { formatVND } from "@/lib/format";
import { t, useLanguage } from "@/lib/i18n";
import { serverText } from "@/lib/serverText";

/** Lightly compress image (max 1280px, JPEG 0.82) for faster upload to the vision endpoint. */
async function compressImageFile(
  file: File,
): Promise<{ dataUrl: string; mimeType: string }> {
  const rawUrl = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () =>
      reject(new Error(t("Không đọc được ảnh.", "Could not read the image.")));
    reader.readAsDataURL(file);
  });

  return new Promise((resolve) => {
    const img = new Image();
    img.onload = () => {
      const maxDim = 1280;
      const scale = Math.min(1, maxDim / Math.max(img.width, img.height));
      const w = Math.max(1, Math.round(img.width * scale));
      const h = Math.max(1, Math.round(img.height * scale));
      const canvas = document.createElement("canvas");
      canvas.width = w;
      canvas.height = h;
      const ctx = canvas.getContext("2d");
      if (!ctx) {
        resolve({ dataUrl: rawUrl, mimeType: file.type || "image/jpeg" });
        return;
      }
      ctx.drawImage(img, 0, 0, w, h);
      resolve({
        dataUrl: canvas.toDataURL("image/jpeg", 0.82),
        mimeType: "image/jpeg",
      });
    };
    img.onerror = () =>
      resolve({ dataUrl: rawUrl, mimeType: file.type || "image/jpeg" });
    img.src = rawUrl;
  });
}

const SAMPLE_MSG_VI =
  "Nhờ bạn chuyển 250k tiền sách cho Nguyễn Minh Khoa, Vietcombank 0987654320 nhé";
const SAMPLE_MSG_EN =
  "Please transfer 250k for books to Nguyen Minh Khoa, Vietcombank 0987654320";
// Valid sample VietQR payload (Vietcombank · 0987654320 · 250,000 VND · tien sach, valid CRC-16).
// Do not use 0123456789: that number is on the reported accounts list, so the sample would always be blocked.
const SAMPLE_VIETQR =
  "00020101021238540010A00000072701240006970436011009876543200208QRIBFTTA530370454062500005802VN62130809tien sach630462F8";

interface BrowserBarcodeDetector {
  detect(source: ImageBitmapSource): Promise<Array<{ rawValue?: string }>>;
}

async function decodeQrFromImage(file: File): Promise<string | null> {
  const ctor = (
    globalThis as unknown as {
      BarcodeDetector?: new (opts?: { formats?: string[] }) => BrowserBarcodeDetector;
    }
  ).BarcodeDetector;
  if (!ctor) return null;
  const bitmap = await createImageBitmap(file);
  try {
    const detector = new ctor({ formats: ["qr_code"] });
    const hits = await detector.detect(bitmap);
    return hits[0]?.rawValue?.trim() || null;
  } finally {
    bitmap.close();
  }
}

interface Props {
  userId: string;
  onScanned: (result: TransferScanResponse) => void;
  /** Called when a new scan starts: the page cancels the transfer waiting from the last scan. */
  onScanStart?: () => void;
  /** The transfer the page is waiting on now; the "pending" note only shows while it is this scan's. */
  pendingActionId?: string | null;
}

/**
 * Scan a photo, VietQR code, or pasted transfer message (K2 ↔ W3 + VietQR):
 * AI/VietQR fills bank, account number, name, amount, and note with per-field confidence;
 * always goes through Scam Guard, levels B–D, and PIN — never transfers money automatically.
 */
export function TransferScanBox({ userId, onScanned, onScanStart, pendingActionId }: Props) {
  const en = useLanguage() === "en";
  const [mode, setMode] = useState<"image" | "text" | "qr">("image");
  const [pastedText, setPastedText] = useState("");
  const [qrPayload, setQrPayload] = useState("");
  const [preview, setPreview] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<TransferScanResponse | null>(null);

  const cameraRef = useRef<HTMLInputElement | null>(null);
  const galleryRef = useRef<HTMLInputElement | null>(null);
  const qrImageRef = useRef<HTMLInputElement | null>(null);

  async function handleImageFile(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;

    setError(null);
    setResult(null);
    onScanStart?.(); // a scan that fails must not leave the previous pending transfer behind
    setBusy(true);
    try {
      const { dataUrl, mimeType } = await compressImageFile(file);
      setPreview(dataUrl);
      const res = await scanTransfer({ imageBase64: dataUrl, mimeType }, userId);
      setResult(res);
      onScanned(res);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : t(
              "Không đọc được thông tin chuyển khoản từ ảnh này.",
              "Could not read transfer details from this photo.",
            ),
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleTextSubmit(e: FormEvent) {
    e.preventDefault();
    const cleaned = pastedText.trim();
    if (!cleaned || busy) return;

    setError(null);
    setResult(null);
    onScanStart?.(); // a scan that fails must not leave the previous pending transfer behind
    setPreview(null);
    setBusy(true);
    try {
      const res = await scanTransfer({ text: cleaned }, userId);
      setResult(res);
      onScanned(res);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : t(
              "Không đọc được thông tin chuyển khoản từ tin nhắn này.",
              "Could not read transfer details from this message.",
            ),
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleQrSubmit(e: FormEvent) {
    e.preventDefault();
    const cleaned = qrPayload.trim();
    if (!cleaned || busy) return;

    setError(null);
    setResult(null);
    onScanStart?.(); // a scan that fails must not leave the previous pending transfer behind
    setPreview(null);
    setBusy(true);
    try {
      const res = await scanTransfer({ qrText: cleaned }, userId);
      setResult(res);
      onScanned(res);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : t(
              "Không đọc được mã VietQR này. Hãy kiểm tra lại chuỗi QR.",
              "Could not parse this VietQR code. Please check the payload.",
            ),
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleQrImageFile(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;

    setError(null);
    setResult(null);
    onScanStart?.(); // a scan that fails must not leave the previous pending transfer behind
    setBusy(true);
    try {
      const decoded = await decodeQrFromImage(file);
      if (!decoded) {
        setError(
          t(
            "Trình duyệt này chưa hỗ trợ đọc mã QR trực tiếp từ ảnh (hoặc ảnh không có mã QR rõ nét). Bạn có thể dán chuỗi VietQR bên dưới hoặc dùng tab Tải ảnh.",
            "This browser could not decode a QR code from the image. Paste the VietQR string below or use the Photo tab.",
          ),
        );
        return;
      }
      setQrPayload(decoded);
      const { dataUrl } = await compressImageFile(file);
      setPreview(dataUrl);
      const res = await scanTransfer({ qrText: decoded }, userId);
      setResult(res);
      onScanned(res);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : t("Không đọc được mã VietQR từ ảnh.", "Could not read VietQR from the photo."),
      );
    } finally {
      setBusy(false);
    }
  }

  const fields = result
    ? [
        {
          key: "bank" as const,
          label: t("Ngân hàng", "Bank"),
          value: result.bank,
          conf: result.confidence.bank,
        },
        {
          key: "recipient_name" as const,
          label: t("Người nhận", "Recipient"),
          value: result.recipient_name,
          conf: result.confidence.recipient_name,
        },
        {
          key: "recipient_account" as const,
          label: t("Số tài khoản", "Account"),
          value: result.recipient_account,
          conf: result.confidence.recipient_account,
        },
        {
          key: "amount" as const,
          label: t("Số tiền", "Amount"),
          value: result.amount != null ? formatVND(result.amount) : null,
          conf: result.confidence.amount,
        },
        {
          key: "note" as const,
          label: t("Nội dung", "Note"),
          value: result.note,
          conf: result.confidence.note,
        },
      ]
    : [];

  return (
    <section
      aria-label={t("Chuyển tiền từ ảnh hoặc tin nhắn", "Transfer from photo or message")}
      className="mb-4 rounded-[20px] border border-hairline bg-white p-4 shadow-sm"
    >
      <div className="mb-3 flex items-start justify-between gap-2">
        <div>
          <p className="text-[14px] font-bold text-ink">
            {t("📷 Chuyển tiền từ ảnh, QR hoặc tin nhắn", "📷 Transfer from photo, QR or message")}
          </p>
          <p className="mt-0.5 text-[11.5px] text-muted">
            {t(
              "Tự điền ngân hàng, STK, số tiền và kiểm tra Scam Guard — bạn luôn kiểm tra và nhập PIN trước khi chuyển.",
              "Auto-fills bank, account, and amount and runs Scam Guard — you always verify and enter your PIN first.",
            )}
          </p>
        </div>
      </div>

      {/* Select Photo / Message / VietQR mode */}
      <div className="mb-3 grid grid-cols-3 gap-1 rounded-full border border-hairline bg-canvas p-1">
        <button
          type="button"
          onClick={() => setMode("image")}
          className={`rounded-full py-1.5 text-[11.5px] font-semibold transition-colors ${
            mode === "image" ? "bg-rose text-white" : "text-muted hover:text-ink"
          }`}
        >
          {t("🖼️ Ảnh", "🖼️ Photo")}
        </button>
        <button
          type="button"
          onClick={() => setMode("qr")}
          className={`rounded-full py-1.5 text-[11.5px] font-semibold transition-colors ${
            mode === "qr" ? "bg-rose text-white" : "text-muted hover:text-ink"
          }`}
        >
          {t("📱 Quét QR", "📱 VietQR")}
        </button>
        <button
          type="button"
          onClick={() => setMode("text")}
          className={`rounded-full py-1.5 text-[11.5px] font-semibold transition-colors ${
            mode === "text" ? "bg-rose text-white" : "text-muted hover:text-ink"
          }`}
        >
          {t("📋 Tin nhắn", "📋 Message")}
        </button>
      </div>

      {mode === "image" ? (
        <div>
          <input
            ref={cameraRef}
            type="file"
            accept="image/*"
            capture="environment"
            onChange={(e) => void handleImageFile(e)}
            className="hidden"
          />
          <input
            ref={galleryRef}
            type="file"
            accept="image/*"
            onChange={(e) => void handleImageFile(e)}
            className="hidden"
          />
          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => cameraRef.current?.click()}
              className="h-10 rounded-full bg-rose text-[12px] font-semibold text-white disabled:opacity-60"
            >
              {t("📸 Chụp ảnh STK", "📸 Take photo")}
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => galleryRef.current?.click()}
              className="h-10 rounded-full border border-hairline-strong bg-canvas text-[12px] font-semibold text-ink disabled:opacity-60"
            >
              {t("🖼️ Chọn ảnh có sẵn", "🖼️ Choose image")}
            </button>
          </div>
        </div>
      ) : mode === "qr" ? (
        <div className="flex flex-col gap-2.5">
          <input
            ref={qrImageRef}
            type="file"
            accept="image/*"
            onChange={(e) => void handleQrImageFile(e)}
            className="hidden"
          />
          <button
            type="button"
            disabled={busy}
            onClick={() => qrImageRef.current?.click()}
            className="h-10 w-full rounded-full bg-rose text-[12px] font-semibold text-white disabled:opacity-60"
          >
            {t("📱 Chọn / Chụp ảnh mã VietQR", "📱 Scan VietQR photo")}
          </button>
          <form onSubmit={(e) => void handleQrSubmit(e)} className="flex flex-col gap-2">
            <input
              type="text"
              value={qrPayload}
              onChange={(e) => setQrPayload(e.target.value)}
              placeholder={t(
                "Hoặc dán chuỗi VietQR (bắt đầu bằng 000201...)",
                "Or paste VietQR payload (starts with 000201...)",
              )}
              className="h-9 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 font-mono text-[11.5px] text-ink outline-none focus:border-rose"
            />
            <div className="flex items-center justify-between gap-2">
              <button
                type="button"
                onClick={() => setQrPayload(SAMPLE_VIETQR)}
                className="text-[11.5px] font-semibold text-rose-deep underline"
              >
                {t("Điền mã VietQR mẫu", "Fill sample VietQR")}
              </button>
              <button
                type="submit"
                disabled={busy || !qrPayload.trim()}
                className="h-9 rounded-full border border-hairline-strong bg-canvas px-4 text-[12px] font-semibold text-ink disabled:opacity-50"
              >
                {busy ? t("Đang đọc...", "Reading...") : t("Đọc mã QR", "Parse QR")}
              </button>
            </div>
          </form>
        </div>
      ) : (
        <form onSubmit={(e) => void handleTextSubmit(e)} className="flex flex-col gap-2">
          <textarea
            rows={2}
            value={pastedText}
            onChange={(e) => setPastedText(e.target.value)}
            placeholder={
              en
                ? "Paste a message with bank, account number, recipient, and amount..."
                : "Dán tin nhắn có tên ngân hàng, số tài khoản, tên người nhận và số tiền..."
            }
            className="w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 py-2 text-[12.5px] text-ink outline-none focus:border-rose"
          />
          <div className="flex items-center justify-between gap-2">
            <button
              type="button"
              onClick={() => setPastedText(en ? SAMPLE_MSG_EN : SAMPLE_MSG_VI)}
              className="text-[11.5px] font-semibold text-rose-deep underline"
            >
              {t("Điền tin nhắn mẫu", "Fill sample message")}
            </button>
            <button
              type="submit"
              disabled={busy || !pastedText.trim()}
              className="h-9 rounded-full bg-rose px-4 text-[12px] font-semibold text-white disabled:opacity-50"
            >
              {busy ? t("Đang đọc...", "Reading...") : t("Đọc thông tin", "Extract details")}
            </button>
          </div>
        </form>
      )}

      {busy ? (
        <p className="mt-3 rounded-[12px] bg-blush-50 px-3 py-2 text-[12px] font-medium text-rose-deep">
          {t("✨ AI đang trích xuất thông tin chuyển khoản và kiểm tra an toàn...", "✨ AI is extracting transfer details and checking safety...")}
        </p>
      ) : null}

      {error ? (
        <p
          role="alert"
          className="mt-3 rounded-[12px] border border-danger/30 bg-danger-bg px-3 py-2 text-[12px] font-medium text-danger"
        >
          ⚠️ {error}
        </p>
      ) : null}

      {result ? (
        <div className="mt-3 rounded-[14px] border border-hairline bg-canvas p-3 text-[12px]">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <span className="font-bold text-ink">
              {t("Thông tin AI đọc được", "Extracted details")}
            </span>
            <Badge tone="neutral">
              {result.reader === "qr"
                ? "VietQR (EMVCo)"
                : result.reader === "model"
                  ? t("AI Vision / LLM", "AI Vision / LLM")
                  : t("Đọc nhanh theo mẫu", "Rule parser")}
            </Badge>
          </div>

          {preview ? (
            <div className="mb-2.5">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={preview}
                alt={t("Ảnh chuyển khoản đã tải lên", "Uploaded transfer photo")}
                className="h-24 rounded-[10px] border border-hairline object-cover"
              />
            </div>
          ) : null}

          <dl className="grid grid-cols-1 gap-1.5">
            {fields.map((f) => {
              const isUnsure = result.unsure.includes(f.key);
              const pct = Math.round((f.conf ?? 0) * 100);
              return (
                <div
                  key={f.key}
                  className={`flex items-center justify-between gap-2 rounded-[10px] px-2.5 py-1.5 ${
                    isUnsure
                      ? "border border-danger/40 bg-danger-bg"
                      : "bg-white"
                  }`}
                >
                  <dt className={isUnsure ? "font-semibold text-danger" : "text-muted"}>
                    {f.label}
                  </dt>
                  <dd className="flex items-center gap-1.5 text-right">
                    <span className={`font-semibold ${isUnsure ? "text-danger" : "text-ink"}`}>
                      {f.value || t("Chưa rõ", "Not found")}
                    </span>
                    {f.value ? (
                      <span
                        className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold tabular-nums ${
                          isUnsure || pct < 60
                            ? "bg-danger/15 text-danger"
                            : "bg-success-soft text-success"
                        }`}
                      >
                        {pct}%
                      </span>
                    ) : null}
                  </dd>
                </div>
              );
            })}
          </dl>

          {result.source === "qr" && !result.recipient_name ? (
            <p className="mt-2.5 rounded-[10px] border border-warning-line/45 bg-warning-soft px-2.5 py-1.5 text-[11.5px] font-medium text-warning">
              ℹ️{" "}
              {t(
                `Mã VietQR không chứa tên người nhận — hãy đối chiếu kỹ tên ngân hàng (${result.bank ?? "đã hiển thị"}) và số tài khoản trước khi xác nhận.`,
                `VietQR does not include the recipient's name — double-check the bank (${result.bank ?? "shown above"}) and account number before confirming.`,
              )}
            </p>
          ) : null}

          {/* Scam Guard on the message, shown even when no transfer was proposed (the page's
              own card only exists when there is an action) */}
          {!result.action && result.scam.risk !== "low" ? (
            <div
              role="alert"
              className="mt-2.5 rounded-[10px] border border-danger/40 bg-danger-bg px-2.5 py-2 text-[11.5px] text-danger"
            >
              <p className="font-bold">
                {result.scam.risk === "high"
                  ? t("⛔ Tin nhắn có dấu hiệu lừa đảo", "⛔ This message looks like a scam")
                  : t("⚠️ Nội dung cần cảnh giác", "⚠️ Be careful with this message")}
              </p>
              <p className="mt-0.5 text-body">{serverText(result.scam.advice_vi)}</p>
              {result.scam.signals.length > 0 ? (
                <ul className="mt-1 flex flex-col gap-0.5">
                  {result.scam.signals.map((sig, i) => (
                    <li key={`${sig.code}_${i}`}>
                      <span className="font-semibold">“{sig.quote}”</span>{" "}
                      <span className="text-body">{serverText(sig.reason_vi)}</span>
                    </li>
                  ))}
                </ul>
              ) : null}
            </div>
          ) : null}

          {result.issue_vi ? (
            <p className="mt-2.5 rounded-[10px] border border-warning-line/45 bg-warning-soft px-2.5 py-1.5 text-[11.5px] font-medium text-warning">
              ⚠️ {serverText(result.issue_vi)}
            </p>
          ) : result.action && result.action.action_id === pendingActionId ? (
            <p className="mt-2 text-[11.5px] font-medium text-success">
              ✓{" "}
              {t(
                "Đã điền sẵn vào form và tạo lệnh chờ xác nhận bên dưới. Nếu bạn sửa bất kỳ trường nào, hãy bấm “Kiểm tra & Chuyển tiền” lại.",
                "Form filled and pending review created below. If you edit any field, tap “Check & Transfer” again.",
              )}
            </p>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
