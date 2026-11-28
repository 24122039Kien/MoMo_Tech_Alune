import Link from "next/link";

import { TransactionRow } from "@/components/wallet/TransactionRow";
import { ErrorNote, SectionHeading, SkeletonBlock } from "@/components/ui";
import type { Transaction } from "@/lib/types";
import type { Resource } from "@/lib/useResource";

export function RecentTransactions({ state }: { state: Resource<Transaction[]> }) {
  return (
    <section aria-label="Giao dịch gần đây">
      <SectionHeading
        title="Giao dịch gần đây"
        action={
          <Link href="/transactions" className="text-sm font-semibold text-rose-deep">
            Xem tất cả
          </Link>
        }
      />

      {state.status === "loading" ? <SkeletonBlock className="h-56" /> : null}
      {state.status === "error" ? <ErrorNote /> : null}

      {state.status === "ready" ? (
        state.data.length === 0 ? (
          <p className="rounded-[20px] border border-hairline-strong p-5 text-[14px] text-body">
            Chưa có giao dịch nào.
          </p>
        ) : (
          <ul>
            {state.data.slice(0, 5).map((tx) => (
              <TransactionRow key={tx.tx_id} tx={tx} showDate />
            ))}
          </ul>
        )
      ) : null}
    </section>
  );
}
