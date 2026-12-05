"use client";

import { Badge } from "@/components/ui";
import { getCategoryLabel } from "@/lib/categories";
import { dayLabel, formatSignedVND } from "@/lib/format";
import { t, useLanguage } from "@/lib/i18n";
import { serverText } from "@/lib/serverText";
import type { Transaction } from "@/lib/types";

function formatDateTime(ts: string): string {
  const datePart = dayLabel(ts);
  const timeMatch = ts.match(/T(\d{2}:\d{2})/);
  return timeMatch ? `${datePart} · ${timeMatch[1]}` : datePart;
}

export function TransactionDetailModal({
  tx,
  onClose,
}: {
  tx: Transaction | null;
  onClose: () => void;
}) {
  const lang = useLanguage();
  const en = lang === "en";
  if (!tx) return null;

  const incoming = tx.amount > 0;
  const sourceLabel = tx.cash
    ? t("Tiền mặt", "Cash")
    : t("Ví Alune", "Alune Wallet");

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/45 md:items-center md:p-6"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label={en ? "Transaction details" : "Chi tiết giao dịch"}
    >
      <div
        className="w-full max-w-[430px] rounded-t-[24px] bg-white p-5 shadow-xl md:max-w-[480px] md:rounded-[24px]"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-3 flex items-center justify-between gap-2">
          <h2 className="font-display text-[17px] font-bold text-ink">
            {en ? "Transaction Details" : "Chi tiết giao dịch"}
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="rounded-full bg-canvas px-3 py-1 text-[12px] font-semibold text-muted"
          >
            {en ? "Close" : "Đóng"}
          </button>
        </div>

        {/* Highlighted amount + status */}
        <div className="rounded-[16px] border border-hairline bg-canvas p-4 text-center">
          <Badge tone={incoming ? "success" : "neutral"}>
            {incoming
              ? t("Tiền vào · Thành công", "Money in · Completed")
              : t("Tiền ra · Thành công", "Money out · Completed")}
          </Badge>
          <p
            className={`mt-2 font-display text-[28px] font-bold tabular-nums ${
              incoming ? "text-success" : "text-ink"
            }`}
          >
            {formatSignedVND(tx.amount)}
          </p>
          <p className="mt-0.5 text-[14px] font-semibold text-ink">
            {serverText(tx.counterparty)}
          </p>
        </div>

        {/* Read-only transaction details */}
        <dl className="mt-4 flex flex-col gap-2.5 rounded-[16px] border border-hairline bg-white p-4 text-[13px]">
          <div className="flex items-center justify-between gap-3">
            <dt className="text-muted">{t("Thời gian", "Time")}</dt>
            <dd className="text-right font-medium text-ink tabular-nums">
              {formatDateTime(tx.ts)}
            </dd>
          </div>
          <div className="flex items-center justify-between gap-3 border-t border-hairline pt-2.5">
            <dt className="text-muted">{t("Danh mục", "Category")}</dt>
            <dd className="text-right font-medium text-ink">
              {getCategoryLabel(tx.category, lang)}
            </dd>
          </div>
          <div className="flex items-center justify-between gap-3 border-t border-hairline pt-2.5">
            <dt className="text-muted">{t("Nguồn tiền", "Source")}</dt>
            <dd className="text-right font-medium text-ink">{sourceLabel}</dd>
          </div>
          <div className="flex items-start justify-between gap-3 border-t border-hairline pt-2.5">
            <dt className="shrink-0 text-muted">{t("Ghi chú", "Note")}</dt>
            <dd className="text-right font-medium text-ink">
              {tx.note?.trim()
                ? serverText(tx.note)
                : t("Không có ghi chú", "No note")}
            </dd>
          </div>
          <div className="flex items-center justify-between gap-3 border-t border-hairline pt-2.5">
            <dt className="text-muted">{t("Mã giao dịch", "Transaction ID")}</dt>
            <dd className="text-right font-mono text-[12px] text-muted">
              {tx.tx_id}
            </dd>
          </div>
        </dl>

        <button
          type="button"
          onClick={onClose}
          className="mt-4 h-11 w-full rounded-full bg-rose text-[13.5px] font-semibold text-white"
        >
          {en ? "Done" : "Đóng"}
        </button>
      </div>
    </div>
  );
}
