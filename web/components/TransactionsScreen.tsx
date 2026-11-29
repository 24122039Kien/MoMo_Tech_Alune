"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import { ScreenHeader } from "@/components/ScreenHeader";
import { ErrorNote, SkeletonBlock } from "@/components/ui";
import { TransactionRow } from "@/components/wallet/TransactionRow";
import {
  addManualTransaction,
  deleteTransaction,
  editTransaction,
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
  "p2p_out",
  "other",
];

const INCOME_CATS: Category[] = [
  "income_parttime",
  "income_family",
  "p2p_in",
];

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

  function executePending() {
    if (!pending || !userId) return;
    if (pending.kind === "delete") {
      deleteTransaction(userId, pending.tx.tx_id);
      if (editingTx?.tx_id === pending.tx.tx_id) setEditingTx(null);
      setRefreshTick((t) => t + 1);
      showSuccess(`Đã xóa giao dịch "${pending.tx.counterparty}".`);
    } else {
      editTransaction(userId, pending.txId, {
        counterparty: pending.counterparty,
        amount: pending.amount,
        category: pending.category,
        note: pending.note,
      });
      setEditingTx(null);
      setRefreshTick((t) => t + 1);
      showSuccess(`Đã cập nhật giao dịch "${pending.counterparty}".`);
    }
    setPending(null);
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
          onClick={() => {
            setEditingTx(null);
            setShowAdd((v) => !v);
          }}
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
          <p className="text-[14px] font-bold text-ink">Tạo giao dịch mới</p>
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

      {/* Form chỉnh sửa giao dịch */}
      {editingTx ? (
        <form
          onSubmit={requestSaveEdit}
          className="mx-5 mb-4 flex flex-col gap-3 rounded-[20px] border border-rose/40 bg-white p-4 shadow-sm"
        >
          <div className="flex items-center justify-between">
            <p className="text-[14px] font-bold text-rose-deep">
              Chỉnh sửa giao dịch
            </p>
            <button
              type="button"
              onClick={() => setEditingTx(null)}
              className="text-[12px] font-semibold text-muted"
            >
              Hủy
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
              Chi tiêu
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
              Thu nhập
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
                  {CATEGORY_LABEL[c]}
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
            placeholder="Ghi chú"
            className="h-10 rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
          />

          <button
            type="submit"
            disabled={!editCounterparty.trim() || Number(editAmount) < 1000}
            className="h-10 w-full rounded-full bg-rose text-[13px] font-semibold text-white disabled:opacity-50"
          >
            Lưu thay đổi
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
            ? "Xác nhận xóa giao dịch?"
            : "Xác nhận chỉnh sửa giao dịch?"
        }
        description={
          pending?.kind === "delete"
            ? `Giao dịch "${pending.tx.counterparty}" (${formatVND(Math.abs(pending.tx.amount))}) sẽ bị xóa khỏi lịch sử và thống kê của bạn.`
            : pending
              ? `Lưu thay đổi cho "${pending.counterparty}" với số tiền ${formatVND(Math.abs(pending.amount))}?`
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
                      Sửa
                    </button>
                    <button
                      type="button"
                      onClick={() => onRequestDelete(tx)}
                      className="font-semibold text-danger"
                    >
                      Xóa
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
