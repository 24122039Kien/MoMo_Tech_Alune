"use client";

import Link from "next/link";
import { useState } from "react";

import { TransactionDetailModal } from "@/components/wallet/TransactionDetailModal";
import { TransactionRow } from "@/components/wallet/TransactionRow";
import { ErrorNote, SectionHeading, SkeletonBlock } from "@/components/ui";
import { sortTransactionsNewestFirst } from "@/lib/data";
import { useLanguage } from "@/lib/i18n";
import type { Transaction } from "@/lib/types";
import type { Resource } from "@/lib/useResource";

export function RecentTransactions({ state }: { state: Resource<Transaction[]> }) {
  const en = useLanguage() === "en";
  const [selectedTx, setSelectedTx] = useState<Transaction | null>(null);
  const recent = state.status === "ready" ? sortTransactionsNewestFirst(state.data).slice(0, 5) : [];
  return (
    <section aria-label={en ? "Recent transactions" : "Giao dịch gần đây"}>
      <SectionHeading
        title={en ? "Recent transactions" : "Giao dịch gần đây"}
        action={
          <Link href="/transactions" className="text-sm font-semibold text-rose-deep">
            {en ? "View all" : "Xem tất cả"}
          </Link>
        }
      />

      {state.status === "loading" ? <SkeletonBlock className="h-56" /> : null}
      {state.status === "error" ? <ErrorNote /> : null}

      {state.status === "ready" ? (
        recent.length === 0 ? (
          <p className="rounded-[20px] border border-hairline-strong p-5 text-[14px] text-body">
            {en ? "No transactions yet." : "Chưa có giao dịch nào."}
          </p>
        ) : (
          <ul>
            {recent.map((tx) => (
              <TransactionRow key={tx.tx_id} tx={tx} showDate onSelect={setSelectedTx} />
            ))}
          </ul>
        )
      ) : null}

      <TransactionDetailModal tx={selectedTx} onClose={() => setSelectedTx(null)} />
    </section>
  );
}
