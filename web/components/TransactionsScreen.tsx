"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { ScreenHeader } from "@/components/ScreenHeader";
import { ErrorNote, SkeletonBlock } from "@/components/ui";
import { TransactionRow } from "@/components/wallet/TransactionRow";
import {
  addManualTransaction,
  removeManualTransaction,
} from "@/lib/actions";
import { CATEGORY_LABEL, TX_FILTERS, type FilterId } from "@/lib/categories";
import { loadTransactions } from "@/lib/data";
import { dayLabel, formatVND, SIM_TODAY } from "@/lib/format";
import { usePersona } from "@/lib/session";
import type { Category, Transaction } from "@/lib/types";
import { useResource } from "@/lib/useResource";

const EXPENSE_CATS: Category[] = [
  "food",
  "shopping",
  "transport",
  "entertainment",
  "bill_utility",
  "bill_phone",
  "tuition",
  "other",
];

const INCOME_CATS: Category[] = [
  "income_parttime",
  "income_family",
  "p2p_in",
];

export function TransactionsScreen() {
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
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (session.status === "none") router.replace("/");
  }, [session.status, router]);

  const userId = session.status === "ready" ? session.persona.user_id : null;
  const txs = useResource(
    userId ? `${userId}:${refreshTick}` : null,
    () => loadTransactions(userId!),
  );

  function switchKind(next: "expense" | "income") {
    setKind(next);
    setCategory(next === "expense" ? "food" : "income_parttime");
  }

  function handleAddSubmit(e: FormEvent) {
    e.preventDefault();
    if (!userId) return;
    const numeric = Number(amount);
    if (!counterparty.trim() || !Number.isFinite(numeric) || numeric < 1000) return;

    const signed = kind === "income" ? Math.round(numeric) : -Math.round(numeric);
    addManualTransaction(userId, {
      ts: `${SIM_TODAY}T12:00:00+07:00`,
      amount: signed,
      category,
      counterparty: counterparty.trim(),
      counterparty_type:
        kind === "income"
          ? category === "income_family"
            ? "family"
            : "employer"
          : category.startsWith("bill")
            ? "biller"
            : "merchant",
      note: note.trim(),
    });

    setAmount("");
    setCounterparty("");
    setNote("");
    setShowAdd(false);
    setRefreshTick((t) => t + 1);
    setNotice(
      `Đã ghi ${kind === "income" ? "thu nhập" : "chi tiêu"} ${formatVND(Math.abs(signed))}.`,
    );
    setTimeout(() => setNotice(null), 3500);
  }

  function handleDeleteManual(txId: string) {
    if (!userId) return;
    removeManualTransaction(userId, txId);
    setRefreshTick((t) => t + 1);
  }

  return (
    <div className="pb-8 pt-6">
      <div className="flex items-start justify-between gap-2 px-5">
        <ScreenHeader
          title="Lịch sử giao dịch"
          backHref="/wallet"
          backLabel="Ví"
        />
        <button
          type="button"
          onClick={() => setShowAdd((v) => !v)}
          className="mt-1 inline-flex h-9 shrink-0 items-center rounded-full bg-rose px-3.5 text-[12px] font-semibold text-white"
        >
          {showAdd ? "Đóng" : "+ Ghi thu/chi"}
        </button>
      </div>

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
          <div className="grid grid-cols-2 gap-1.5 rounded-full border border-hairline bg-canvas p-1">
            <button
              type="button"
              onClick={() => switchKind("expense")}
              className={`rounded-full py-1.5 text-[12px] font-semibold ${
                kind === "expense" ? "bg-rose text-white" : "text-muted"
              }`}
            >
              Chi tiêu
            </button>
            <button
              type="button"
              onClick={() => switchKind("income")}
              className={`rounded-full py-1.5 text-[12px] font-semibold ${
                kind === "income" ? "bg-[#22a65a] text-white" : "text-muted"
              }`}
            >
              Thu nhập
            </button>
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <input
              type="number"
              min={1000}
              step={1}
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              placeholder="Số tiền (VND)"
              className="h-10 rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
            />
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value as Category)}
              className="h-10 rounded-[12px] border border-hairline-strong bg-canvas px-2.5 text-[13px] text-ink outline-none focus:border-rose"
            >
              {(kind === "expense" ? EXPENSE_CATS : INCOME_CATS).map((c) => (
                <option key={c} value={c}>
                  {CATEGORY_LABEL[c]}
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
                ? "Tên quán / khoản chi (vd: Cà phê, Ăn trưa)"
                : "Nguồn thu (vd: Lương part-time, Mẹ gửi)"
            }
            className="h-10 rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
          />

          <input
            type="text"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Ghi chú (không bắt buộc)"
            className="h-10 rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
          />

          <button
            type="submit"
            disabled={!counterparty.trim() || Number(amount) < 1000}
            className="h-10 w-full rounded-full bg-rose text-[13px] font-semibold text-white disabled:opacity-50"
          >
            Lưu giao dịch
          </button>
        </form>
      ) : null}

      {/* Thanh tìm kiếm nhanh */}
      <div className="mb-3 px-5">
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Tìm theo tên quán, danh mục hoặc ghi chú..."
          className="h-10 w-full rounded-full border border-hairline-strong bg-white px-4 text-[13px] text-ink outline-none focus:border-rose"
        />
      </div>

      {/* Bộ lọc danh mục */}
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
          <TransactionList
            all={txs.data}
            active={active}
            query={query}
            onDeleteManual={handleDeleteManual}
          />
        ) : null}
      </div>
    </div>
  );
}

function TransactionList({
  all,
  active,
  query,
  onDeleteManual,
}: {
  all: Transaction[];
  active: FilterId;
  query: string;
  onDeleteManual: (txId: string) => void;
}) {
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
            Không tìm thấy giao dịch phù hợp
          </p>
          <p className="mt-1 text-[14px] text-body">
            Thử đổi bộ lọc, từ khóa hoặc bấm &ldquo;+ Ghi thu/chi&rdquo; ở góc trên.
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
            {group.items.some((tx) => tx.tx_id.startsWith("tx_manual_")) ? (
              <div className="mt-1 flex flex-wrap gap-2">
                {group.items
                  .filter((tx) => tx.tx_id.startsWith("tx_manual_"))
                  .map((tx) => (
                    <button
                      key={tx.tx_id}
                      type="button"
                      onClick={() => onDeleteManual(tx.tx_id)}
                      className="text-[11px] font-medium text-danger underline"
                    >
                      Xóa “{tx.counterparty}”
                    </button>
                  ))}
              </div>
            ) : null}
          </section>
        ))
      )}
    </>
  );
}
