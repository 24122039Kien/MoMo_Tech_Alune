"use client";

import Link from "next/link";
import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import { NotificationBell } from "@/components/NotificationBell";
import { Badge, SkeletonBlock } from "@/components/ui";
import {
  addSubscription,
  deleteSubscription,
  dismissDetectedSubscription,
  loadOverlay,
  paySubscription,
  updateSubscriptionStatus,
  type SessionOverlay,
  type SubscriptionCycle,
  type SubscriptionItem,
} from "@/lib/actions";
import { createRecord } from "@/lib/api";
import { isServerUser, loadTransactions, loadWallet } from "@/lib/data";
import { dayDiff, formatDayMonth, formatVND, SIM_TODAY } from "@/lib/format";
import { useLanguage } from "@/lib/i18n";
import {
  detectRecurringSubscriptions,
  type DetectedSubscription,
} from "@/lib/insights";
import { usePersona } from "@/lib/session";
import type { Persona } from "@/lib/types";
import { useResource } from "@/lib/useResource";

const SUB_CATEGORIES = [
  "Giải trí",
  "Viễn thông",
  "Lưu trữ",
  "Học tập",
  "Tiện ích",
  "Sức khỏe",
  "Khác",
] as const;

const SUB_PRESETS = [
  { name: "Spotify Student", amount: "29500", category: "Giải trí", cycle: "monthly" as const },
  { name: "Netflix", amount: "70000", category: "Giải trí", cycle: "monthly" as const },
  { name: "iCloud+ 50GB", amount: "19000", category: "Lưu trữ", cycle: "monthly" as const },
  { name: "YouTube Premium", amount: "79000", category: "Giải trí", cycle: "monthly" as const },
  { name: "Gói 4G Viettel", amount: "90000", category: "Viễn thông", cycle: "monthly" as const },
  { name: "Thẻ Gym", amount: "300000", category: "Sức khỏe", cycle: "monthly" as const },
];

function monthlyEquivalent(sub: SubscriptionItem): number {
  return sub.cycle === "yearly" ? Math.round(sub.amount / 12) : sub.amount;
}

export default function SubscriptionsPage() {
  const session = usePersona();
  const router = useRouter();

  useEffect(() => {
    if (session.status === "none") router.replace("/");
  }, [session.status, router]);

  if (session.status !== "ready") {
    return (
      <div className="flex flex-col gap-4 px-5 pt-6" aria-busy="true">
        <SkeletonBlock className="h-12" />
        <SkeletonBlock className="h-44" />
      </div>
    );
  }

  return (
    <SubscriptionsContent
      key={session.persona.user_id}
      persona={session.persona}
    />
  );
}

function SubscriptionsContent({ persona }: { persona: Persona }) {
  const en = useLanguage() === "en";
  const [refreshTick, setRefreshTick] = useState(0);
  const [overlay, setOverlay] = useState<SessionOverlay>(() =>
    loadOverlay(persona.user_id),
  );
  const wallet = useResource(`${persona.user_id}:subw:${refreshTick}`, () =>
    loadWallet(persona.user_id),
  );
  const txs = useResource(`${persona.user_id}:subt:${refreshTick}`, () =>
    loadTransactions(persona.user_id),
  );

  // Add subscription form state
  const [showAddForm, setShowAddForm] = useState(false);
  const [name, setName] = useState("");
  const [amount, setAmount] = useState("70000");
  const [cycle, setCycle] = useState<SubscriptionCycle>("monthly");
  const [category, setCategory] = useState<string>("Giải trí");
  const [nextDate, setNextDate] = useState("2026-12-10");
  const [note, setNote] = useState("");

  const [notice, setNotice] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [confirmState, setConfirmState] = useState<
    | { kind: "cancel"; sub: SubscriptionItem }
    | { kind: "delete"; sub: SubscriptionItem }
    | { kind: "pay"; sub: SubscriptionItem }
    | null
  >(null);

  function sync() {
    setOverlay(loadOverlay(persona.user_id));
    setRefreshTick((t) => t + 1);
  }

  function showNotice(msg: string) {
    setNotice(msg);
    setTimeout(() => setNotice(null), 4000);
  }

  const activeSubs = useMemo(
    () => overlay.subscriptions.filter((s) => s.status === "active"),
    [overlay.subscriptions],
  );

  const monthlyTotal = useMemo(
    () => activeSubs.reduce((sum, s) => sum + monthlyEquivalent(s), 0),
    [activeSubs],
  );

  const upcomingSoon = useMemo(
    () =>
      activeSubs.filter((s) => {
        const d = dayDiff(SIM_TODAY, s.nextBillingDate);
        return d >= 0 && d <= 7;
      }),
    [activeSubs],
  );

  const detectedSuggestions = useMemo(() => {
    if (txs.status !== "ready") return [];
    const trackedNames = new Set(
      overlay.subscriptions.map((s) => s.name.trim().toLowerCase()),
    );
    const dismissed = new Set(overlay.dismissedSubKeys);
    return detectRecurringSubscriptions(txs.data).filter(
      (d) => !trackedNames.has(d.key) && !dismissed.has(d.key),
    );
  }, [txs, overlay.subscriptions, overlay.dismissedSubKeys]);

  const discretionaryAnnual = useMemo(
    () =>
      activeSubs
        .filter((s) => s.category === "Giải trí" || s.category === "Lưu trữ")
        .reduce((sum, s) => sum + monthlyEquivalent(s) * 12, 0),
    [activeSubs],
  );

  function handleAdd(e: FormEvent) {
    e.preventDefault();
    const numeric = Number(amount);
    if (!name.trim() || !Number.isFinite(numeric) || numeric < 1000) return;
    addSubscription(persona.user_id, {
      name: name.trim(),
      amount: Math.round(numeric),
      cycle,
      nextBillingDate: nextDate || SIM_TODAY,
      category,
      status: "active",
      note: note.trim() || undefined,
    });
    sync();
    setName("");
    setNote("");
    setShowAddForm(false);
    showNotice(`Đã thêm gói định kỳ "${name.trim()}".`);
  }

  function handleAcceptDetected(det: DetectedSubscription) {
    addSubscription(persona.user_id, {
      name: det.name,
      amount: det.avgAmount,
      cycle: "monthly",
      nextBillingDate: det.estimatedNextDate,
      category: det.category,
      status: "active",
      autoDetected: true,
      note: `Tự động phát hiện từ ${det.monthsCount} tháng gần đây`,
    });
    sync();
    showNotice(`Đã thêm "${det.name}" vào danh sách theo dõi.`);
  }

  function handleDismissDetected(key: string) {
    dismissDetectedSubscription(persona.user_id, key);
    sync();
  }

  async function executeConfirm() {
    if (!confirmState) return;
    setErrorMsg(null);
    const { sub } = confirmState;
    if (confirmState.kind === "cancel") {
      updateSubscriptionStatus(persona.user_id, sub.id, "cancelled");
      sync();
      showNotice(
        `Đã đánh dấu hủy "${sub.name}" — tiết kiệm ~${formatVND(monthlyEquivalent(sub) * 12)}/năm.`,
      );
    } else if (confirmState.kind === "delete") {
      deleteSubscription(persona.user_id, sub.id);
      sync();
      showNotice(`Đã xóa gói "${sub.name}" khỏi danh sách.`);
    } else if (confirmState.kind === "pay") {
      const balance = wallet.status === "ready" ? wallet.data.balance : 0;
      if (sub.amount > balance) {
        setErrorMsg(
          `Số dư ví không đủ để gia hạn "${sub.name}" (hiện còn ${formatVND(balance)}).`,
        );
        setConfirmState(null);
        return;
      }
      if (isServerUser(persona.user_id)) {
        setConfirmState(null); // đóng ngay để không bấm trả hai lần
        try {
          await createRecord(persona.user_id, {
            kind: "expense",
            amount: sub.amount,
            category: sub.category === "Viễn thông" ? "bill_phone" : sub.category === "Học tập" ? "tuition" : sub.category === "Giải trí" ? "entertainment" : "bill_utility",
            counterparty: sub.name,
            note: "Gia hạn gói định kỳ (mô phỏng)",
            source: "wallet",
          });
        } catch (err) {
          setErrorMsg(err instanceof Error ? err.message : "Không ghi được khoản gia hạn.");
          return;
        }
      }
      paySubscription(persona.user_id, sub, SIM_TODAY);
      sync();
      showNotice(
        `Đã ghi nhận gia hạn "${sub.name}" (${formatVND(sub.amount)}) và dời kỳ tiếp theo.`,
      );
    }
    setConfirmState(null);
  }

  return (
    <div className="flex-1 overflow-y-auto bg-canvas px-4 pb-8 pt-6">
      {/* Header */}
      <div className="mb-4 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <Link
            href="/wallet"
            className="inline-flex h-9 items-center rounded-full border border-hairline bg-white px-3 text-[13px] font-medium text-ink"
          >
            {en ? "← Wallet" : "← Ví"}
          </Link>
          <div>
            <h1 className="font-display text-[20px] font-bold text-ink">
              {en ? "Subscriptions" : "Đăng ký định kỳ"}
            </h1>
            <p className="text-[11px] text-muted">
              Subscription Tracker · Theo dõi & kiểm soát gia hạn
            </p>
          </div>
        </div>
        <NotificationBell />
      </div>

      {notice ? (
        <p className="mb-3 rounded-[14px] bg-success-soft px-3.5 py-2.5 text-[12px] font-semibold text-success">
          ✓ {notice}
        </p>
      ) : null}

      {errorMsg ? (
        <p
          role="alert"
          className="mb-3 rounded-[14px] bg-blush-50 px-3.5 py-2.5 text-[12px] font-medium text-danger"
        >
          ⚠️ {errorMsg}
        </p>
      ) : null}

      {/* Tổng quan chi phí định kỳ */}
      <section className="mb-4 rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
        <div className="flex items-center justify-between gap-2">
          <p className="text-[13px] font-medium text-muted">
            Tổng chi định kỳ / tháng
          </p>
          <Badge tone={upcomingSoon.length > 0 ? "warning" : "success"}>
            {activeSubs.length} gói đang bật
          </Badge>
        </div>
        <p className="mt-1 font-display text-[28px] font-bold tabular-nums text-ink">
          {formatVND(monthlyTotal)}
        </p>
        <p className="mt-0.5 text-[12px] text-muted">
          Ước tính mỗi năm:{" "}
          <strong className="text-rose-deep">{formatVND(monthlyTotal * 12)}</strong>
        </p>

        {upcomingSoon.length > 0 ? (
          <div className="mt-3 rounded-[12px] border border-warning/30 bg-warning-soft/70 px-3 py-2 text-[12px] text-warning">
            ⏰ Có <strong>{upcomingSoon.length} gói</strong> sắp gia hạn trong 7 ngày tới:{" "}
            {upcomingSoon.map((s) => s.name).join(", ")}.
          </div>
        ) : null}

        {discretionaryAnnual >= 300_000 ? (
          <p className="mt-2.5 rounded-[12px] bg-blush-50 px-3 py-2 text-[11px] text-ink">
            💡 Các gói Giải trí & Lưu trữ đang tốn khoảng{" "}
            <strong className="text-rose-deep">
              {formatVND(discretionaryAnnual)}/năm
            </strong>
            . Hãy rà soát và tạm dừng gói ít dùng để tăng tiết kiệm nhé.
          </p>
        ) : null}
      </section>

      {/* Tự động phát hiện từ lịch sử giao dịch */}
      {detectedSuggestions.length > 0 ? (
        <section className="mb-4 rounded-[20px] border border-rose/25 bg-blush-50/70 p-4 shadow-sm">
          <p className="text-[14px] font-bold text-rose-deep">
            ✨ Phát hiện từ lịch sử giao dịch ({detectedSuggestions.length})
          </p>
          <p className="mt-0.5 text-[11px] text-muted">
            Alune thấy các khoản chi này lặp lại nhiều tháng liên tiếp:
          </p>
          <ul className="mt-2.5 flex flex-col gap-2">
            {detectedSuggestions.map((det) => (
              <li
                key={det.key}
                className="flex items-center justify-between gap-2 rounded-[14px] border border-hairline bg-white px-3 py-2.5 text-[12px]"
              >
                <div className="min-w-0">
                  <p className="truncate font-semibold text-ink">{det.name}</p>
                  <p className="text-[11px] text-muted">
                    ~{formatVND(det.avgAmount)}/tháng · lặp {det.monthsCount} tháng
                  </p>
                </div>
                <div className="flex shrink-0 items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => handleAcceptDetected(det)}
                    className="rounded-full bg-rose px-3 py-1 text-[11px] font-semibold text-white"
                  >
                    + Theo dõi
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDismissDetected(det.key)}
                    className="rounded-full border border-hairline bg-canvas px-2.5 py-1 text-[11px] font-medium text-muted"
                  >
                    Bỏ qua
                  </button>
                </div>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {/* Nút & Form thêm gói định kỳ mới */}
      <div className="mb-4">
        {!showAddForm ? (
          <button
            type="button"
            onClick={() => setShowAddForm(true)}
            className="inline-flex h-11 w-full items-center justify-center rounded-full bg-rose text-[13px] font-semibold text-white shadow-sm"
          >
            + Thêm gói đăng ký định kỳ
          </button>
        ) : (
          <form
            onSubmit={handleAdd}
            className="flex flex-col gap-3 rounded-[20px] border border-hairline bg-white p-4 shadow-sm"
          >
            <div className="flex items-center justify-between">
              <p className="text-[14px] font-bold text-ink">Thêm gói định kỳ mới</p>
              <button
                type="button"
                onClick={() => setShowAddForm(false)}
                className="text-[12px] font-medium text-muted"
              >
                Đóng
              </button>
            </div>

            <div className="flex flex-wrap gap-1.5">
              {SUB_PRESETS.map((p) => (
                <button
                  key={p.name}
                  type="button"
                  onClick={() => {
                    setName(p.name);
                    setAmount(p.amount);
                    setCategory(p.category);
                    setCycle(p.cycle);
                  }}
                  className="rounded-full border border-hairline bg-blush-50 px-2.5 py-1 text-[11px] font-medium text-rose-deep"
                >
                  {p.name}
                </button>
              ))}
            </div>

            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Tên dịch vụ (vd: Netflix)"
                className="h-10 rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
              />
              <input
                type="number"
                min={1000}
                step={1}
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                placeholder="Số tiền (VND)"
                className="h-10 rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
              />
            </div>

            <div className="grid grid-cols-3 gap-2">
              <select
                value={cycle}
                onChange={(e) => setCycle(e.target.value as SubscriptionCycle)}
                className="h-9 rounded-[10px] border border-hairline-strong bg-canvas px-2 text-[12px] text-ink outline-none focus:border-rose"
              >
                <option value="monthly">Hàng tháng</option>
                <option value="yearly">Hàng năm</option>
              </select>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="h-9 rounded-[10px] border border-hairline-strong bg-canvas px-2 text-[12px] text-ink outline-none focus:border-rose"
              >
                {SUB_CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
              <input
                type="date"
                value={nextDate}
                onChange={(e) => setNextDate(e.target.value)}
                aria-label="Ngày gia hạn tiếp theo"
                className="h-9 rounded-[10px] border border-hairline-strong bg-canvas px-2 text-[11px] text-ink outline-none focus:border-rose"
              />
            </div>

            <input
              type="text"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Ghi chú (không bắt buộc)"
              className="h-9 rounded-[10px] border border-hairline-strong bg-canvas px-3 text-[12px] text-ink outline-none focus:border-rose"
            />

            <button
              type="submit"
              disabled={!name.trim()}
              className="h-10 w-full rounded-full bg-rose text-[13px] font-semibold text-white disabled:opacity-50"
            >
              Lưu gói đăng ký
            </button>
          </form>
        )}
      </div>

      {/* Danh sách gói đăng ký */}
      <section className="flex flex-col gap-2.5">
        <h2 className="text-[14px] font-bold text-ink">
          Danh sách gói đang quản lý ({overlay.subscriptions.length})
        </h2>

        {overlay.subscriptions.length === 0 ? (
          <p className="rounded-[18px] border border-hairline bg-white p-5 text-center text-[13px] text-muted">
            Chưa có gói đăng ký nào. Hãy thêm gói đầu tiên ở trên!
          </p>
        ) : (
          overlay.subscriptions.map((sub) => {
            const daysLeft = dayDiff(SIM_TODAY, sub.nextBillingDate);
            const isSoon = sub.status === "active" && daysLeft >= 0 && daysLeft <= 5;
            return (
              <div
                key={sub.id}
                className={`rounded-[18px] border p-4 shadow-sm ${
                  sub.status === "cancelled"
                    ? "border-hairline bg-white/70 opacity-75"
                    : isSoon
                      ? "border-warning/40 bg-white"
                      : "border-hairline bg-white"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p
                      className={`truncate text-[14px] font-bold ${
                        sub.status === "cancelled"
                          ? "text-muted line-through"
                          : "text-ink"
                      }`}
                    >
                      🔄 {sub.name}
                    </p>
                    <p className="mt-0.5 text-[11px] text-muted">
                      {sub.category} ·{" "}
                      {sub.cycle === "yearly" ? "Hàng năm" : "Hàng tháng"}
                      {sub.status === "active"
                        ? ` · Gia hạn ${formatDayMonth(sub.nextBillingDate)}`
                        : ""}
                    </p>
                  </div>
                  <div className="shrink-0 text-right">
                    <p className="text-[14px] font-bold tabular-nums text-ink">
                      {formatVND(sub.amount)}
                    </p>
                    <Badge
                      tone={
                        sub.status === "cancelled"
                          ? "neutral"
                          : sub.status === "paused"
                            ? "warning"
                            : isSoon
                              ? "warning"
                              : "success"
                      }
                    >
                      {sub.status === "cancelled"
                        ? "Đã hủy"
                        : sub.status === "paused"
                          ? "Tạm dừng"
                          : daysLeft < 0
                            ? "Quá hạn"
                            : daysLeft === 0
                              ? "Gia hạn hôm nay"
                              : `Còn ${daysLeft} ngày`}
                    </Badge>
                  </div>
                </div>

                {sub.note ? (
                  <p className="mt-1.5 text-[11px] text-muted">{sub.note}</p>
                ) : null}

                <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-hairline pt-2.5">
                  {sub.status === "active" ? (
                    <>
                      <button
                        type="button"
                        onClick={() => setConfirmState({ kind: "pay", sub })}
                        className="rounded-full bg-rose px-3 py-1 text-[11px] font-semibold text-white"
                      >
                        Thanh toán kỳ này
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          updateSubscriptionStatus(persona.user_id, sub.id, "paused");
                          sync();
                          showNotice(`Đã tạm dừng gói "${sub.name}".`);
                        }}
                        className="rounded-full border border-hairline-strong bg-canvas px-3 py-1 text-[11px] font-semibold text-ink"
                      >
                        Tạm dừng
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmState({ kind: "cancel", sub })}
                        className="rounded-full border border-danger/30 bg-blush-50 px-3 py-1 text-[11px] font-semibold text-danger"
                      >
                        Hủy gói
                      </button>
                    </>
                  ) : (
                    <>
                      <button
                        type="button"
                        onClick={() => {
                          updateSubscriptionStatus(persona.user_id, sub.id, "active");
                          sync();
                          showNotice(`Đã kích hoạt lại gói "${sub.name}".`);
                        }}
                        className="rounded-full bg-success-soft px-3 py-1 text-[11px] font-semibold text-success"
                      >
                        Kích hoạt lại
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmState({ kind: "delete", sub })}
                        className="text-[11px] font-semibold text-danger"
                      >
                        Xóa hẳn
                      </button>
                    </>
                  )}
                </div>
              </div>
            );
          })
        )}
      </section>

      <ConfirmDialog
        open={confirmState !== null}
        title={
          confirmState?.kind === "pay"
            ? "Xác nhận thanh toán gói định kỳ?"
            : confirmState?.kind === "cancel"
              ? "Xác nhận hủy gói định kỳ?"
              : "Xác nhận xóa gói định kỳ?"
        }
        description={
          confirmState?.kind === "pay"
            ? `Ghi nhận thanh toán ${formatVND(confirmState.sub.amount)} cho "${confirmState.sub.name}" từ số dư ví và tự động chuyển kỳ gia hạn tiếp theo?`
            : confirmState?.kind === "cancel"
              ? `Đánh dấu đã hủy "${confirmState.sub.name}" (tiết kiệm ~${formatVND(monthlyEquivalent(confirmState.sub) * 12)}/năm)?`
              : confirmState
                ? `Xóa hoàn toàn "${confirmState.sub.name}" khỏi danh sách quản lý?`
                : ""
        }
        confirmLabel={
          confirmState?.kind === "pay"
            ? "Thanh toán"
            : confirmState?.kind === "cancel"
              ? "Hủy gói"
              : "Xóa"
        }
        tone={confirmState?.kind === "pay" ? "primary" : "danger"}
        onConfirm={executeConfirm}
        onCancel={() => setConfirmState(null)}
      />
    </div>
  );
}
