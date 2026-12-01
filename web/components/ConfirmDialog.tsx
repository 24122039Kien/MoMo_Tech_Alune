"use client";

import { useEffect } from "react";

import { t } from "@/lib/i18n";
export interface ConfirmDialogProps {
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  cancelLabel?: string;
  tone?: "danger" | "primary";
  onConfirm: () => void;
  onCancel: () => void;
}

/** Hộp thoại xác nhận dùng chung trước mọi thao tác chỉnh sửa hoặc xóa dữ liệu. */
export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel,
  cancelLabel,
  tone = "primary",
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCancel();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onCancel]);

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dialog-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 px-5"
      onClick={onCancel}
    >
      <div
        className="w-full max-w-[360px] rounded-[24px] border border-hairline bg-white p-5 shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <h2
          id="confirm-dialog-title"
          className="font-display text-[17px] font-bold text-ink"
        >
          {title}
        </h2>
        <p className="mt-2 text-[13px] leading-relaxed text-body">
          {description}
        </p>
        <div className="mt-5 grid grid-cols-2 gap-2.5">
          <button
            type="button"
            onClick={onCancel}
            className="h-10 rounded-full border border-hairline-strong bg-white text-[13px] font-semibold text-ink"
          >
            {cancelLabel ?? t("Huỷ", "Cancel")}
          </button>
          <button
            type="button"
            onClick={onConfirm}
            className={`h-10 rounded-full text-[13px] font-semibold text-white ${
              tone === "danger" ? "bg-danger" : "bg-rose"
            }`}
          >
            {confirmLabel ?? t("Xác nhận", "Confirm")}
          </button>
        </div>
      </div>
    </div>
  );
}
