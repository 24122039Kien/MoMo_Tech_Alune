"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { ScreenHeader } from "@/components/ScreenHeader";
import { TransactionRow } from "@/components/wallet/TransactionRow";
import { ErrorNote, SkeletonBlock } from "@/components/ui";
import { TX_FILTERS, type FilterId } from "@/lib/categories";
import { loadTransactions } from "@/lib/data";
import { dayLabel, formatVND } from "@/lib/format";
import { usePersona } from "@/lib/session";
import type { Transaction } from "@/lib/types";
import { useResource } from "@/lib/useResource";

export function TransactionsScreen() {
  const session = usePersona();
  const router = useRouter();
  const [active, setActive] = useState<FilterId>("all");

  useEffect(() => {
    if (session.status === "none") router.replace("/");
  }, [session.status, router]);

  const userId = session.status === "ready" ? session.persona.user_id : null;
  const txs = useResource(userId, loadTransactions);

  return (
    <div className="pb-8 pt-6">
      <div className="px-5">
        <ScreenHeader
          title="Lịch sử giao dịch"
          backHref="/wallet"
          backLabel="Ví"
        />
      </div>

      <div
        role="group"
        aria-label="Lọc giao dịch"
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
              {filter.label}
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
          <TransactionList all={txs.data} active={active} />
        ) : null}
      </div>
    </div>
  );
}

function TransactionList({ all, active }: { all: Transaction[]; active: FilterId }) {
  const filter = TX_FILTERS.find((f) => f.id === active) ?? TX_FILTERS[0];
  const items = all.filter(
    (t) => !filter.categories || filter.categories.includes(t.category),
  );

  const moneyIn = items.filter((t) => t.amount > 0).reduce((s, t) => s + t.amount, 0);
  const moneyOut = items.filter((t) => t.amount < 0).reduce((s, t) => s - t.amount, 0);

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
          <dt className="text-[13px] text-muted">Tiền vào</dt>
          <dd className="mt-1 font-display text-[24px] tabular-nums text-success">
            {formatVND(moneyIn)}
          </dd>
        </div>
        <div className="border-l border-hairline-strong px-5">
          <dt className="text-[13px] text-muted">Tiền ra</dt>
          <dd className="mt-1 font-display text-[24px] tabular-nums text-ink">
            {formatVND(moneyOut)}
          </dd>
        </div>
      </dl>

      {groups.length === 0 ? (
        <div className="mt-6 rounded-[20px] border border-hairline-strong p-5">
          <p className="text-[15px] font-medium text-ink">
            Chưa có giao dịch trong mục này
          </p>
          <p className="mt-1 text-[14px] text-body">
            Chọn mục khác ở phía trên để xem thêm.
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
                <TransactionRow key={tx.tx_id} tx={tx} />
              ))}
            </ul>
          </section>
        ))
      )}
    </>
  );
}