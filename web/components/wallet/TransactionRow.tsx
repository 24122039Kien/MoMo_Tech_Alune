"use client";

import { IconArrowDown, IconArrowUp } from "@/components/icons";
import { getCategoryLabel } from "@/lib/categories";
import { dayLabel, formatSignedVND } from "@/lib/format";
import { useLanguage } from "@/lib/i18n";
import type { Transaction } from "@/lib/types";

import { serverText } from "@/lib/serverText";
export function TransactionRow({
  tx,
  showDate = false,
  onSelect,
}: {
  tx: Transaction;
  showDate?: boolean;
  onSelect?: (tx: Transaction) => void;
}) {
  const lang = useLanguage();
  const incoming = tx.amount > 0;
  const detail = [
    getCategoryLabel(tx.category, lang),
    tx.cash ? (lang === "en" ? "Cash" : "Tiền mặt") : null,
    tx.note ? serverText(tx.note) : null,
  ]
    .filter(Boolean)
    .join(", ");

  const content = (
    <>
      <span
        aria-hidden="true"
        className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full ${
          incoming ? "bg-success-soft text-success" : "bg-blush-50 text-rose-deep"
        }`}
      >
        {incoming ? (
          <IconArrowDown className="h-5 w-5" />
        ) : (
          <IconArrowUp className="h-5 w-5" />
        )}
      </span>

      <div className="min-w-0 flex-1 text-left">
        <p className="truncate text-[15px] font-medium text-ink">{serverText(tx.counterparty)}</p>
        <p className="truncate text-[13px] text-muted">{detail}</p>
      </div>

      <div className="text-right">
        <p
          className={`text-[15px] font-semibold tabular-nums ${
            incoming ? "text-success" : "text-ink"
          }`}
        >
          {formatSignedVND(tx.amount)}
        </p>
        {showDate ? (
          <p className="text-[12px] text-muted">{dayLabel(tx.ts)}</p>
        ) : null}
      </div>
    </>
  );

  return (
    <li className="border-b border-hairline last:border-b-0">
      {onSelect ? (
        <button
          type="button"
          onClick={() => onSelect(tx)}
          className="flex w-full items-center gap-3 rounded-[12px] px-1 py-3.5 transition-colors hover:bg-blush-50/50 active:bg-blush-50"
        >
          {content}
        </button>
      ) : (
        <div className="flex items-center gap-3 py-3.5">{content}</div>
      )}
    </li>
  );
}
