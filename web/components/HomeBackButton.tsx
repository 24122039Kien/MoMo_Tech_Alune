"use client";

import Link from "next/link";

import { t } from "@/lib/i18n";

/**
 * Home icon button (matching the Overview tab on TabBar) for quickly returning to `/wallet`.
 */
export function HomeBackButton({ className = "" }: { className?: string }) {
  const label = t("Về trang tổng quan", "Back to Overview");
  return (
    <Link
      href="/wallet"
      aria-label={label}
      title={label}
      className={`inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-hairline bg-white text-ink shadow-sm transition-colors hover:border-rose/40 hover:text-rose-deep active:scale-95 ${className}`}
    >
      <svg
        className="h-[19px] w-[19px]"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.1"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        <path d="M3 10.5L12 3l9 7.5" />
        <path d="M5.5 9.5V19a1.5 1.5 0 0 0 1.5 1.5h3.5v-5a1.5 1.5 0 0 1 3 0v5H17a1.5 1.5 0 0 0 1.5-1.5V9.5" />
      </svg>
    </Link>
  );
}
