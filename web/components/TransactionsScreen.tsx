"use client";

import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import { VoiceRecord } from "@/components/VoiceRecord";
import { ScreenHeader } from "@/components/ScreenHeader";
import { Badge, ErrorNote, SkeletonBlock } from "@/components/ui";
import { TransactionRow } from "@/components/wallet/TransactionRow";
import { scanReceipt, type ReceiptScanResponse } from "@/lib/api";
import { CATEGORY_LABEL, TX_FILTERS, type FilterId } from "@/lib/categories";
import { isServerUser, loadTransactions } from "@/lib/data";
import { dayLabel, formatVND } from "@/lib/format";
import { t, useLanguage } from "@/lib/i18n";
import { changeRecord, removeRecord, saveRecord } from "@/lib/records";
import { usePersona } from "@/lib/session";
import type { Category, Transaction } from "@/lib/types";
import { useResource } from "@/lib/useResource";

import { serverText } from "@/lib/serverText";
const EXPENSE_CATS: Category[] = [
  "food",
  "shopping",
  "transport",
  "entertainment",
  "bill_utility",
  "bill_phone",
  "tuition",
  "p2p_out",
  "other",
];

const INCOME_CATS: Category[] = [
  "income_parttime",
  "income_family",
  "p2p_in",
];

/** Nén nhẹ ảnh trước khi gửi lên backend (tối đa 1280px, JPEG 0.82) để quét nhanh trên mobile. */
async function compressImageFile(
  file: File,
): Promise<{ dataUrl: string; mimeType: string }> {
  const rawUrl = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new Error(t("Không đọc được ảnh.", "Could not read the image.")));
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
      resolve({ dataUrl: canvas.toDataURL("image/jpeg", 0.82), mimeType: "image/jpeg" });
    };
    img.onerror = () =>
      resolve({ dataUrl: rawUrl, mimeType: file.type || "image/jpeg" });
    img.src = rawUrl;
  });
}

type PendingConfirm =
  | {
      kind: "delete";
      tx: Transaction;
    }
  | {
      kind: "edit";
      txId: string;
      counterparty: string;
      amount: number;
      category: Category;
      note: string;
    };

export function TransactionsScreen() {
  const en = useLanguage() === "en";
  const session = usePersona();
  const router = useRouter();
  const [active, setActive] = useState<FilterId>("all");
  const [query, setQuery] = useState("");
  const [showAdd, setShowAdd] = useState(false);
  const [refreshTick, setRefreshTick] = useState(0);

  // Add transaction form state
  const [kind, setKind] = useState<"expense" | "income">("expense");
  const [amount, setAmount] = useState("");
  const [counterparty, setCounterparty] = useState("");
  const [category, setCategory] = useState<Category>("food");
  const [note, setNote] = useState("");
  const [fromWallet, setFromWallet] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // AI Receipt Scanner state
  const [showScanner, setShowScanner] = useState(false);
  const [scanPreview, setScanPreview] = useState<string | null>(null);
  const [scanning, setScanning] = useState(false);
  const [scanError, setScanError] = useState<string | null>(null);
  const [scanResult, setScanResult] = useState<ReceiptScanResponse | null>(null);
  const cameraInputRef = useRef<HTMLInputElement | null>(null);
  const galleryInputRef = useRef<HTMLInputElement | null>(null);

  // Edit transaction state
  const [editingTx, setEditingTx] = useState<Transaction | null>(null);
  const [editKind, setEditKind] = useState<"expense" | "income">("expense");
  const [editAmount, setEditAmount] = useState("");
  const [editCounterparty, setEditCounterparty] = useState("");
  const [editCategory, setEditCategory] = useState<Category>("food");
  const [editNote, setEditNote] = useState("");

  // Confirm dialog state
  const [pending, setPending] = useState<PendingConfirm | null>(null);

  useEffect(() => {
    if (session.status === "none") router.replace("/");
  }, [session.status, router]);

  const userId = session.status === "ready" ? session.persona.user_id : null;
  const txs = useResource(
    userId ? `${userId}:${refreshTick}` : null,
    () => loadTransactions(userId!),
  );

  function showSuccess(msg: string) {
    setNotice(msg);
    setTimeout(() => setNotice(null), 3500);
  }

  function switchKind(next: "expense" | "income") {
    setKind(next);
    setCategory(next === "expense" ? "food" : "income_parttime");
  }

  async function handleReceiptFile(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;

    setScanError(null);
    setScanResult(null);
    setScanning(true);
    try {
      const { dataUrl, mimeType } = await compressImageFile(file);
      setScanPreview(dataUrl);
      const res = await scanReceipt(dataUrl, mimeType, file.name);
      setScanResult(res);

      // Điền sẵn kết quả AI đọc được vào form tạo giao dịch để người dùng kiểm tra/sửa rồi lưu
      setKind(res.kind);
      setAmount(res.amount > 0 ? String(res.amount) : "");
      setCounterparty(res.counterparty);
      const validCats = res.kind === "income" ? INCOME_CATS : EXPENSE_CATS;
      setCategory(
        validCats.includes(res.category as Category)
          ? (res.category as Category)
          : res.kind === "income"
            ? "income_parttime"
            : "other",
      );
      setNote(res.note);
      setShowAdd(true);
    } catch (err) {
      setScanError(
        err instanceof Error
          ? err.message
          : "Không thể quét ảnh hóa đơn. Hãy đảm bảo backend đang chạy.",
      );
    } finally {
      setScanning(false);
    }
  }

  async function handleAddSubmit(e: FormEvent) {
    e.preventDefault();
    if (!userId) return;
    const numeric = Number(amount);
    if (!counterparty.trim() || !Number.isFinite(numeric) || numeric < 1000) return;

    const signed = kind === "income" ? Math.round(numeric) : -Math.round(numeric);
    setSaveError(null);
    try {
      await saveRecord(userId, {
        amount: signed,
        category,
        counterparty: counterparty.trim(),
        note: note.trim(),
        source: fromWallet ? "wallet" : "cash",
      });
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Không lưu được giao dịch.");
      return;
    }

    setAmount("");
    setCounterparty("");
    setNote("");
    setShowAdd(false);
    setShowScanner(false);
    setScanPreview(null);
    setScanResult(null);
    setRefreshTick((t) => t + 1);
    showSuccess(
      `Đã tạo giao dịch ${kind === "income" ? "thu nhập" : "chi tiêu"} ${formatVND(Math.abs(signed))}.`,
    );
  }

  function startEdit(tx: Transaction) {
    setShowAdd(false);
    setEditingTx(tx);
    const isInc = tx.amount > 0;
    setEditKind(isInc ? "income" : "expense");
    setEditAmount(String(Math.abs(tx.amount)));
    setEditCounterparty(tx.counterparty);
    setEditCategory(tx.category);
    setEditNote(tx.note ?? "");
  }

  function requestSaveEdit(e: FormEvent) {
    e.preventDefault();
    if (!editingTx) return;
    const numeric = Number(editAmount);
    if (!editCounterparty.trim() || !Number.isFinite(numeric) || numeric < 1000) return;
    const signed = editKind === "income" ? Math.round(numeric) : -Math.round(numeric);
    setPending({
      kind: "edit",
      txId: editingTx.tx_id,
      counterparty: editCounterparty.trim(),
      amount: signed,
      category: editCategory,
      note: editNote.trim(),
    });
  }

  async function executePending() {
    if (!pending || !userId) return;
    const current = pending;
    setPending(null);
    setSaveError(null);
    try {
      if (current.kind === "delete") {
        await removeRecord(userId, current.tx.tx_id);
        if (editingTx?.tx_id === current.tx.tx_id) setEditingTx(null);
        showSuccess(t(`Đã xóa giao dịch "${current.tx.counterparty}".`, `Transaction "${serverText(current.tx.counterparty)}" deleted.`));
      } else {
        await changeRecord(userId, current.txId, {
          counterparty: current.counterparty,
          amount: current.amount,
          category: current.category,
          note: current.note,
        });
        setEditingTx(null);
        showSuccess(t(`Đã cập nhật giao dịch "${current.counterparty}".`, `Transaction "${serverText(current.counterparty)}" updated.`));
      }
      setRefreshTick((t) => t + 1);
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Không thực hiện được.");
    }
  }

  return (
    <div className="pb-8 pt-6">
      <div className="flex items-start justify-between gap-2 px-5">
        <ScreenHeader
          title={en ? "Transaction History" : "Lịch sử giao dịch"}
          backHref="/wallet"
          backLabel={en ? "Wallet" : "Ví"}
        />
        <div className="mt-1 flex shrink-0 items-center gap-1.5">
          <button
            type="button"
            onClick={() => {
              setEditingTx(null);
              setShowScanner((v) => !v);
            }}
            className="inline-flex h-9 items-center gap-1 rounded-full border border-rose bg-blush-50 px-3 text-[12px] font-semibold text-rose-deep"
          >
            <span>📷</span>
            <span>{en ? "Scan" : "Quét"}</span>
          </button>
          <button
            type="button"
            onClick={() => {
              setEditingTx(null);
              setShowAdd((v) => !v);
            }}
            className="inline-flex h-9 items-center rounded-full bg-rose px-3 text-[12px] font-semibold text-white"
          >
            {showAdd ? (en ? "Close" : "Đóng") : en ? "+ Add" : "+ Ghi"}
          </button>
        </div>
      </div>

      {userId && isServerUser(userId) ? (
        <VoiceRecord
          key={userId}
          userId={userId}
          onSaved={(message) => {
            setRefreshTick((t) => t + 1);
            showSuccess(message);
          }}
        />
      ) : null}

      {saveError ? (
        <p role="alert" className="mx-5 mb-3 rounded-[14px] bg-danger-bg px-3.5 py-2 text-[12px] text-ink">
          {saveError}
        </p>
      ) : null}

      {/* Khu vực AI Scan hóa đơn / ảnh giao dịch */}
      {showScanner ? (
        <section className="mx-5 mb-4 rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
          <div className="mb-2 flex items-center justify-between gap-2">
            <div>
              <p className="text-[14px] font-bold text-ink">
                {t("📷 AI Quét hóa đơn & Ảnh giao dịch", "📷 AI receipt & transfer screenshot scan")}
              </p>
              <p className="text-[11px] text-muted">
                {t("Chụp hóa đơn hoặc chọn ảnh chuyển khoản để tự động điền giao dịch", "Take a photo of a receipt or pick a transfer screenshot to fill the form")}
              </p>
            </div>
            <button
              type="button"
              onClick={() => {
                setShowScanner(false);
                setScanError(null);
              }}
              className="text-[12px] font-semibold text-muted"
            >
              {t("Đóng", "Close")}
            </button>
          </div>

          <input
            ref={cameraInputRef}
            type="file"
            accept="image/*"
            capture="environment"
            onChange={(e) => void handleReceiptFile(e)}
            className="hidden"
          />
          <input
            ref={galleryInputRef}
            type="file"
            accept="image/*"
            onChange={(e) => void handleReceiptFile(e)}
            className="hidden"
          />

          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              disabled={scanning}
              onClick={() => cameraInputRef.current?.click()}
              className="h-10 rounded-full bg-rose text-[12px] font-semibold text-white disabled:opacity-60"
            >
              {t("📸 Chụp bằng Camera", "📸 Use camera")}
            </button>
            <button
              type="button"
              disabled={scanning}
              onClick={() => galleryInputRef.current?.click()}
              className="h-10 rounded-full border border-hairline-strong bg-canvas text-[12px] font-semibold text-ink disabled:opacity-60"
            >
              {t("🖼️ Chọn ảnh có sẵn", "🖼️ Pick an image")}
            </button>
          </div>

          {scanning ? (
            <p className="mt-3 rounded-[12px] bg-blush-50 px-3 py-2 text-[12px] font-medium text-rose-deep">
              {t("✨ AI đang đọc thông tin từ ảnh hóa đơn…", "✨ AI is reading the receipt…")}
            </p>
          ) : null}

          {scanError ? (
            <p className="mt-3 rounded-[12px] bg-blush-50 px-3 py-2 text-[12px] text-danger">
              {scanError}
            </p>
          ) : null}

          {scanPreview ? (
            <div className="mt-3 flex items-start gap-3 rounded-[14px] border border-hairline bg-canvas p-2.5">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={scanPreview}
                alt={t("Ảnh hóa đơn đã chọn", "Selected receipt image")}
                className="h-20 w-16 shrink-0 rounded-[10px] object-cover border border-hairline"
              />
              <div className="min-w-0 flex-1 text-[12px]">
                {scanResult ? (
                  <>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge
                        tone={
                          scanResult.source === "gemini_vision"
                            ? "success"
                            : "warning"
                        }
                      >
                        {scanResult.source === "gemini_vision"
                          ? `Gemini Vision · ${Math.round(scanResult.confidence * 100)}%`
                          : t("Mô phỏng OCR (demo_ocr)", "Simulated OCR (demo_ocr)")}
                      </Badge>
                    </div>
                    {scanResult.source !== "gemini_vision" ? (
                      <p
                        role="alert"
                        className="mt-1.5 rounded-[10px] border border-warning/40 bg-warning-soft px-2.5 py-1.5 text-[11px] leading-snug text-warning"
                      >
                        ⚠️{" "}
                        {t(
                          "Không đọc được ảnh hóa đơn thật — số liệu tự điền bên dưới là dữ liệu mô phỏng (demo_ocr). Vui lòng kiểm tra và chỉnh lại trước khi lưu.",
                          "Could not read text clearly from this image — the pre-filled figures below are simulated (demo_ocr). Please edit before saving.",
                        )}
                      </p>
                    ) : null}
                    {scanResult.items.length > 0 ? (
                      <ul className="mt-1.5 flex flex-col gap-0.5 text-[11px] text-body">
                        {scanResult.items.map((it, idx) => (
                          <li key={idx} className="truncate">
                            • {it}
                          </li>
                        ))}
                      </ul>
                    ) : null}
                    <p className="mt-1 text-[11px] font-medium text-rose-deep">
                      {t("Đã điền sẵn vào form bên dưới — kiểm tra lại rồi bấm Lưu!", "Filled in the form below — check it, then tap Save!")}
                    </p>
                  </>
                ) : (
                  <p className="text-muted">{t("Đang xử lý ảnh...", "Processing image...")}</p>
                )}
              </div>
            </div>
          ) : null}
        </section>
      ) : null}

      {notice ? (
        <p className="mx-5 mb-3 rounded-[14px] bg-success-soft px-3.5 py-2 text-[12px] font-medium text-success">
          ✓ {notice}
        </p>
      ) : null}

      {/* Form ghi nhận thu / chi mới */}
      {showAdd ? (
        <form
          onSubmit={handleAddSubmit}
          className="mx-5 mb-4 flex flex-col gap-3 rounded-[20px] border border-hairline bg-white p-4 shadow-sm"
        >
          <p className="text-[14px] font-bold text-ink">{t("Tạo giao dịch mới", "New transaction")}</p>
          <div className="grid grid-cols-2 gap-1.5 rounded-full border border-hairline bg-canvas p-1">
            <button
              type="button"
              onClick={() => switchKind("expense")}
              className={`rounded-full py-1.5 text-[12px] font-semibold ${
                kind === "expense" ? "bg-rose text-white" : "text-muted"
              }`}
            >
              {t("Chi tiêu", "Expense")}
            </button>
            <button
              type="button"
              onClick={() => switchKind("income")}
              className={`rounded-full py-1.5 text-[12px] font-semibold ${
                kind === "income" ? "bg-[#22a65a] text-white" : "text-muted"
              }`}
            >
              {t("Thu nhập", "Income")}
            </button>
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <input
              type="number"
              min={1000}
              step={1}
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              placeholder={t("Số tiền (VND)", "Amount (VND)")}
              className="h-10 rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
            />
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value as Category)}
              className="h-10 rounded-[12px] border border-hairline-strong bg-canvas px-2.5 text-[13px] text-ink outline-none focus:border-rose"
            >
              {(kind === "expense" ? EXPENSE_CATS : INCOME_CATS).map((c) => (
                <option key={c} value={c}>
                  {serverText(CATEGORY_LABEL[c])}
                </option>
              ))}
            </select>
          </div>

          <input
            type="text"
            value={counterparty}
            onChange={(e) => setCounterparty(e.target.value)}
            placeholder={
              kind === "expense"
                ? t("Tên quán / khoản chi (vd: Cà phê, Ăn trưa)", "Shop / expense (e.g. Coffee, Lunch)")
                : t("Nguồn thu (vd: Lương part-time, Mẹ gửi)", "Income source (e.g. Part-time pay, From mom)")
            }
            className="h-10 rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
          />

          <input
            type="text"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder={t("Ghi chú (không bắt buộc)", "Note (optional)")}
            className="h-10 rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
          />

          {userId && isServerUser(userId) ? (
            <label className="flex items-center gap-2 text-[12px] text-body">
              <input
                type="checkbox"
                checked={fromWallet}
                onChange={(e) => setFromWallet(e.target.checked)}
                className="accent-rose"
              />
              {t("Tính vào số dư ví (bỏ chọn nếu là tiền mặt)", "Counts toward the wallet balance (untick for cash)")}
            </label>
          ) : null}

          <button
            type="submit"
            disabled={!counterparty.trim() || Number(amount) < 1000}
            className="h-10 w-full rounded-full bg-rose text-[13px] font-semibold text-white disabled:opacity-50"
          >
            {t("Lưu giao dịch", "Save transaction")}
          </button>
        </form>
      ) : null}

      {/* Form chỉnh sửa giao dịch */}
      {editingTx ? (
        <form
          onSubmit={requestSaveEdit}
          className="mx-5 mb-4 flex flex-col gap-3 rounded-[20px] border border-rose/40 bg-white p-4 shadow-sm"
        >
          <div className="flex items-center justify-between">
            <p className="text-[14px] font-bold text-rose-deep">
              {t("Chỉnh sửa giao dịch", "Edit transaction")}
            </p>
            <button
              type="button"
              onClick={() => setEditingTx(null)}
              className="text-[12px] font-semibold text-muted"
            >
              {t("Hủy", "Cancel")}
            </button>
          </div>

          <div className="grid grid-cols-2 gap-1.5 rounded-full border border-hairline bg-canvas p-1">
            <button
              type="button"
              onClick={() => {
                setEditKind("expense");
                if (!EXPENSE_CATS.includes(editCategory)) setEditCategory("food");
              }}
              className={`rounded-full py-1.5 text-[12px] font-semibold ${
                editKind === "expense" ? "bg-rose text-white" : "text-muted"
              }`}
            >
              {t("Chi tiêu", "Expense")}
            </button>
            <button
              type="button"
              onClick={() => {
                setEditKind("income");
                if (!INCOME_CATS.includes(editCategory))
                  setEditCategory("income_parttime");
              }}
              className={`rounded-full py-1.5 text-[12px] font-semibold ${
                editKind === "income" ? "bg-[#22a65a] text-white" : "text-muted"
              }`}
            >
              {t("Thu nhập", "Income")}
            </button>
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <input
              type="number"
              min={1000}
              step={1}
              value={editAmount}
              onChange={(e) => setEditAmount(e.target.value)}
              className="h-10 rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
            />
            <select
              value={editCategory}
              onChange={(e) => setEditCategory(e.target.value as Category)}
              className="h-10 rounded-[12px] border border-hairline-strong bg-canvas px-2.5 text-[13px] text-ink outline-none focus:border-rose"
            >
              {(editKind === "expense" ? EXPENSE_CATS : INCOME_CATS).map((c) => (
                <option key={c} value={c}>
                  {serverText(CATEGORY_LABEL[c])}
                </option>
              ))}
            </select>
          </div>

          <input
            type="text"
            value={editCounterparty}
            onChange={(e) => setEditCounterparty(e.target.value)}
            className="h-10 rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
          />

          <input
            type="text"
            value={editNote}
            onChange={(e) => setEditNote(e.target.value)}
            placeholder={t("Ghi chú", "Note")}
            className="h-10 rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
          />

          <button
            type="submit"
            disabled={!editCounterparty.trim() || Number(editAmount) < 1000}
            className="h-10 w-full rounded-full bg-rose text-[13px] font-semibold text-white disabled:opacity-50"
          >
            {t("Lưu thay đổi", "Save changes")}
          </button>
        </form>
      ) : null}

      {/* Thanh tìm kiếm nhanh */}
      <div className="mb-3 px-5">
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={
            en
              ? "Search by merchant, category, or note..."
              : "Tìm theo tên quán, danh mục hoặc ghi chú..."
          }
          className="h-10 w-full rounded-full border border-hairline-strong bg-white px-4 text-[13px] text-ink outline-none focus:border-rose"
        />
      </div>

      {/* Bộ lọc danh mục */}
      <div
        role="group"
        aria-label={en ? "Filter transactions" : "Lọc giao dịch"}
        className="flex gap-2 overflow-x-auto px-5 pb-1 [scrollbar-width:none]"
      >
        {TX_FILTERS.map((filter) => {
          const selected = filter.id === active;
          return (
            <button
              key={filter.id}
              type="button"
              aria-pressed={selected}
              onClick={() => setActive(filter.id)}
              className={`h-10 shrink-0 rounded-full px-4 text-sm font-semibold ${
                selected ? "bg-rose text-white" : "bg-blush-50 text-ink"
              }`}
            >
              {en ? filter.labelEn : filter.label}
            </button>
          );
        })}
      </div>

      <div className="mt-5 px-5">
        {txs.status === "loading" ? (
          <div className="flex flex-col gap-3">
            <SkeletonBlock className="h-20" />
            <SkeletonBlock className="h-56" />
          </div>
        ) : null}

        {txs.status === "error" ? <ErrorNote /> : null}

        {txs.status === "ready" ? (
          <TransactionList
            all={txs.data}
            active={active}
            query={query}
            onEdit={startEdit}
            onRequestDelete={(tx) => setPending({ kind: "delete", tx })}
          />
        ) : null}
      </div>

      {/* Hộp thoại xác nhận trước khi sửa / xóa */}
      <ConfirmDialog
        open={pending !== null}
        title={
          pending?.kind === "delete"
            ? t("Xác nhận xóa giao dịch?", "Delete this transaction?")
            : "Xác nhận chỉnh sửa giao dịch?"
        }
        description={
          pending?.kind === "delete"
            ? t(`Giao dịch "${pending.tx.counterparty}" (${formatVND(Math.abs(pending.tx.amount))}) sẽ bị xóa khỏi lịch sử và thống kê của bạn.`, `"${serverText(pending.tx.counterparty)}" (${formatVND(Math.abs(pending.tx.amount))}) will be removed from your history and stats.`)
            : pending
              ? t(`Lưu thay đổi cho "${pending.counterparty}" với số tiền ${formatVND(Math.abs(pending.amount))}?`, `Save changes to "${serverText(pending.counterparty)}" for ${formatVND(Math.abs(pending.amount))}?`)
              : ""
        }
        confirmLabel={pending?.kind === "delete" ? "Xóa giao dịch" : "Lưu thay đổi"}
        tone={pending?.kind === "delete" ? "danger" : "primary"}
        onConfirm={executePending}
        onCancel={() => setPending(null)}
      />
    </div>
  );
}

function TransactionList({
  all,
  active,
  query,
  onEdit,
  onRequestDelete,
}: {
  all: Transaction[];
  active: FilterId;
  query: string;
  onEdit: (tx: Transaction) => void;
  onRequestDelete: (tx: Transaction) => void;
}) {
  const en = useLanguage() === "en";
  const filter = TX_FILTERS.find((f) => f.id === active) ?? TX_FILTERS[0];
  const q = query.trim().toLowerCase();

  const items = all.filter((t) => {
    if (filter.categories && !filter.categories.includes(t.category)) {
      return false;
    }
    if (!q) return true;
    const cat = (CATEGORY_LABEL[t.category] ?? "").toLowerCase();
    return (
      t.counterparty.toLowerCase().includes(q) ||
      (t.note ?? "").toLowerCase().includes(q) ||
      cat.includes(q)
    );
  });

  const moneyIn = items
    .filter((t) => t.amount > 0)
    .reduce((s, t) => s + t.amount, 0);
  const moneyOut = items
    .filter((t) => t.amount < 0)
    .reduce((s, t) => s - t.amount, 0);

  const groups: { day: string; items: Transaction[] }[] = [];
  for (const tx of items) {
    const day = tx.ts.slice(0, 10);
    const last = groups[groups.length - 1];
    if (last && last.day === day) last.items.push(tx);
    else groups.push({ day, items: [tx] });
  }

  return (
    <>
      <dl className="grid grid-cols-2 rounded-[20px] bg-blush-50 py-4">
        <div className="px-5">
          <dt className="text-[13px] text-muted">{en ? "Money in" : "Tiền vào"}</dt>
          <dd className="mt-1 font-display text-[24px] tabular-nums text-success">
            {formatVND(moneyIn)}
          </dd>
        </div>
        <div className="border-l border-hairline-strong px-5">
          <dt className="text-[13px] text-muted">{en ? "Money out" : "Tiền ra"}</dt>
          <dd className="mt-1 font-display text-[24px] tabular-nums text-ink">
            {formatVND(moneyOut)}
          </dd>
        </div>
      </dl>

      {groups.length === 0 ? (
        <div className="mt-6 rounded-[20px] border border-hairline-strong p-5">
          <p className="text-[15px] font-medium text-ink">
            {en ? "No matching transactions" : "Không tìm thấy giao dịch phù hợp"}
          </p>
          <p className="mt-1 text-[14px] text-body">
            {en
              ? 'Try another filter or keyword, or tap "+ Add" above.'
              : 'Thử đổi bộ lọc, từ khóa hoặc bấm "+ Ghi thu/chi" ở góc trên.'}
          </p>
        </div>
      ) : (
        groups.map((group) => (
          <section key={group.day} className="mt-6">
            <h2 className="text-[13px] font-medium text-muted">
              {dayLabel(group.day)}
            </h2>
            <ul>
              {group.items.map((tx) => (
                <li key={tx.tx_id} className="border-b border-hairline last:border-b-0">
                  <ul>
                    <TransactionRow tx={tx} />
                  </ul>
                  <div className="mb-2.5 flex justify-end gap-3 text-[11px]">
                    <button
                      type="button"
                      onClick={() => onEdit(tx)}
                      className="font-semibold text-rose-deep"
                    >
                      {en ? "Edit" : "Sửa"}
                    </button>
                    <button
                      type="button"
                      onClick={() => onRequestDelete(tx)}
                      className="font-semibold text-danger"
                    >
                      {en ? "Delete" : "Xóa"}
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          </section>
        ))
      )}
    </>
  );
}
