"use client";

import { useRef, useState, type ChangeEvent, type FormEvent } from "react";

import { Badge } from "@/components/ui";
import { scanTransfer, type TransferScanResponse } from "@/lib/api";
import { formatVND } from "@/lib/format";
import { t, useLanguage } from "@/lib/i18n";
import { serverText } from "@/lib/serverText";

/** Nén ảnh nhẹ (tối đa 1280px, JPEG 0.82) để gửi lên endpoint vision nhanh hơn. */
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
  "Nhờ bạn chuyển 250k tiền sách cho Nguyễn Minh Khoa, Vietcombank 0123456789 nhé";
const SAMPLE_MSG_EN =
  "Please transfer 250k for books to Nguyen Minh Khoa, Vietcombank 0123456789";

interface Props {
  userId: string;
  onScanned: (result: TransferScanResponse) => void;
}

/**
 * Quét ảnh hoặc dán tin nhắn chuyển khoản (K2 ↔ W3):
 * AI điền ngân hàng, số tài khoản, tên, số tiền, nội dung kèm độ tin cậy từng trường;
 * luôn qua Scam Guard, mức B–D và PIN — không bao giờ tự chuyển tiền.
 */
export function TransferScanBox({ userId, onScanned }: Props) {
  const en = useLanguage() === "en";
  const [mode, setMode] = useState<"image" | "text">("image");
  const [pastedText, setPastedText] = useState("");
  const [preview, setPreview] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<TransferScanResponse | null>(null);

  const cameraRef = useRef<HTMLInputElement | null>(null);
  const galleryRef = useRef<HTMLInputElement | null>(null);

  async function handleImageFile(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;

    setError(null);
    setResult(null);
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
            {t("📷 Chuyển tiền từ ảnh hoặc tin nhắn", "📷 Transfer from photo or message")}
          </p>
          <p className="mt-0.5 text-[11.5px] text-muted">
            {t(
              "AI tự điền ngân hàng, STK, số tiền và kiểm tra Scam Guard — bạn luôn kiểm tra và nhập PIN trước khi chuyển.",
              "AI fills bank, account, and amount and runs Scam Guard — you always verify and enter your PIN first.",
            )}
          </p>
        </div>
      </div>

      {/* Chọn chế độ Ảnh / Tin nhắn */}
      <div className="mb-3 grid grid-cols-2 gap-1.5 rounded-full border border-hairline bg-canvas p-1">
        <button
          type="button"
          onClick={() => setMode("image")}
          className={`rounded-full py-1.5 text-[12px] font-semibold transition-colors ${
            mode === "image" ? "bg-rose text-white" : "text-muted hover:text-ink"
          }`}
        >
          {t("🖼️ Tải / Chụp ảnh", "🖼️ Photo")}
        </button>
        <button
          type="button"
          onClick={() => setMode("text")}
          className={`rounded-full py-1.5 text-[12px] font-semibold transition-colors ${
            mode === "text" ? "bg-rose text-white" : "text-muted hover:text-ink"
          }`}
        >
          {t("📋 Dán tin nhắn", "📋 Paste message")}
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
              {result.reader === "model"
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
                  className="flex items-center justify-between gap-2 rounded-[10px] bg-white px-2.5 py-1.5"
                >
                  <dt className="text-muted">{f.label}</dt>
                  <dd className="flex items-center gap-1.5 text-right">
                    <span className="font-semibold text-ink">
                      {f.value || t("Chưa rõ", "Not found")}
                    </span>
                    {f.value ? (
                      <span
                        className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold tabular-nums ${
                          isUnsure || pct < 60
                            ? "bg-warning-soft text-warning"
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

          {result.issue_vi ? (
            <p className="mt-2.5 rounded-[10px] border border-warning-line/45 bg-warning-soft px-2.5 py-1.5 text-[11.5px] font-medium text-warning">
              ⚠️ {serverText(result.issue_vi)}
            </p>
          ) : (
            <p className="mt-2 text-[11.5px] font-medium text-success">
              ✓{" "}
              {t(
                "Đã điền sẵn vào form và tạo lệnh chờ xác nhận bên dưới. Nếu bạn sửa bất kỳ trường nào, hãy bấm “Kiểm tra & Chuyển tiền” lại.",
                "Form filled and pending review created below. If you edit any field, tap “Check & Transfer” again.",
              )}
            </p>
          )}
        </div>
      ) : null}
    </section>
  );
}
