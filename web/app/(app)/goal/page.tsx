"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import { NotificationBell } from "@/components/NotificationBell";
import { PinPad } from "@/components/PinPad";
import { Badge, ProgressBar, SkeletonBlock } from "@/components/ui";
import {
  addReminder,
  addSimulatedPiggy,
  completePiggy,
  deletePiggyGoal,
  deleteReminder,
  loadOverlay,
  removeSimulatedPiggy,
  resetOverlay,
  toggleReminder,
  topupPiggy,
  updateSimulatedPiggy,
  withdrawPiggy,
  type ReminderRepeat,
  type SessionOverlay,
} from "@/lib/actions";
import {
  ApiError,
  cancelAction,
  confirmAction,
  createPiggyDeposit,
  getPinStatus,
  resetSession,
  setPin,
  undoAction,
  type PendingAction,
} from "@/lib/api";
import { loadWallet } from "@/lib/data";
import { formatVND } from "@/lib/format";
import { useLanguage } from "@/lib/i18n";
import { saveRecord } from "@/lib/records";
import { usePersona } from "@/lib/session";
import type { Persona } from "@/lib/types";
import { useResource } from "@/lib/useResource";

interface UndoAction {
  kind: "create" | "topup";
  piggyId: string;
  delta?: number;
  serverActionId?: string;
  label: string;
  secondsLeft: number;
}

const PIN_ERRORS = new Set(["wrong_pin", "pin_locked", "pin_format", "pin_too_easy", "pin_not_set"]);
const ACTION_ENDED = new Set(["expired", "blocked", "already_used", "needs_strong_confirm", "not_found"]);

const WEEKDAY_ITEMS = [
  { value: 1, label: "T2" },
  { value: 2, label: "T3" },
  { value: 3, label: "T4" },
  { value: 4, label: "T5" },
  { value: 5, label: "T6" },
  { value: 6, label: "T7" },
  { value: 0, label: "CN" },
] as const;

const MONTH_DAYS = Array.from({ length: 31 }, (_, i) => i + 1);

function todayLocalIso(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export default function GoalPage() {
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

  return <GoalContent key={session.persona.user_id} persona={session.persona} />;
}

function GoalContent({ persona }: { persona: Persona }) {
  const en = useLanguage() === "en";
  const [refreshTick, setRefreshTick] = useState(0);
  const wallet = useResource(`${persona.user_id}:${refreshTick}`, () =>
    loadWallet(persona.user_id),
  );
  const [overlay, setOverlay] = useState<SessionOverlay>(() =>
    loadOverlay(persona.user_id),
  );
  const [goalName, setGoalName] = useState("");
  const [goalAmount, setGoalAmount] = useState("2000000");
  const [customTopups, setCustomTopups] = useState<Record<string, string>>({});
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");
  const [editAmount, setEditAmount] = useState("");
  const [withdrawingId, setWithdrawingId] = useState<string | null>(null);
  const [withdrawAmt, setWithdrawAmt] = useState("");
  const [undo, setUndo] = useState<UndoAction | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [balanceErr, setBalanceErr] = useState<string | null>(null);

  // Reminder form state (visual picker: once / daily / weekly / monthly)
  const [remTitle, setRemTitle] = useState("");
  const [remRepeat, setRemRepeat] = useState<ReminderRepeat>("weekly");
  const [remTime, setRemTime] = useState("20:00");
  const [remWeekdays, setRemWeekdays] = useState<number[]>([0]); // Mặc định Chủ nhật
  const [remMonthDays, setRemMonthDays] = useState<number[]>([1]); // Mặc định ngày 1
  const [remOnceDate, setRemOnceDate] = useState<string>(() => todayLocalIso());

  // Confirm dialog state
  const [confirmActionState, setConfirmActionState] = useState<
    | { kind: "save_goal"; piggyId: string; name: string; amount: number }
    | { kind: "complete_goal"; piggyId: string; name: string; savedAmount: number }
    | { kind: "withdraw_piggy"; piggyId: string; name: string; amount: number }
    | { kind: "delete_goal"; piggyId: string; name: string }
    | { kind: "delete_reminder"; id: string; title: string }
    | { kind: "reset_all" }
    | null
  >(null);

  // Server PIN confirmation state for Level B piggy deposit (> 200k)
  const [pendingTopup, setPendingTopup] = useState<{
    piggyId: string;
    name: string;
    amount: number;
    action: PendingAction;
  } | null>(null);
  const [pinMode, setPinMode] = useState<"set" | "verify" | null>(null);
  const [pinBusy, setPinBusy] = useState(false);
  const [pinError, setPinError] = useState<string | null>(null);

  const closePin = useCallback(() => {
    setPinMode(null);
    setPinError(null);
    setPendingTopup((prev) => {
      if (prev && prev.action.status === "pending") {
        cancelAction(persona.user_id, prev.action.action_id).catch(() => undefined);
      }
      return null;
    });
  }, [persona.user_id]);

  useEffect(() => {
    if (!undo) return;
    if (undo.secondsLeft <= 0) {
      const t = setTimeout(() => setUndo(null), 0);
      return () => clearTimeout(t);
    }
    const timer = setTimeout(() => {
      setUndo((prev) =>
        prev ? { ...prev, secondsLeft: prev.secondsLeft - 1 } : null,
      );
    }, 1000);
    return () => clearTimeout(timer);
  }, [undo]);

  const allPiggies = wallet.status === "ready" ? wallet.data.piggybanks : [];
  const currentBalance = wallet.status === "ready" ? wallet.data.balance : 0;

  function syncAfterMutation() {
    setOverlay(loadOverlay(persona.user_id));
    setRefreshTick((t) => t + 1);
  }

  function handleCreate(e: FormEvent) {
    e.preventDefault();
    const amt = Number(goalAmount);
    if (!goalName.trim() || !Number.isFinite(amt) || amt < 10_000) return;

    setBalanceErr(null);
    const created = addSimulatedPiggy(persona.user_id, goalName.trim(), amt);
    syncAfterMutation();
    setGoalName("");
    setUndo({
      kind: "create",
      piggyId: created.piggy_id,
      label: `Đã tạo heo đất "${created.goal_name}" (Mức A)`,
      secondsLeft: 10,
    });
  }

  async function handleTopup(piggyId: string, name: string, amount = 100_000) {
    if (wallet.status !== "ready" || amount > currentBalance) {
      setBalanceErr(
        `Số dư khả dụng của bạn không đủ. Bạn hiện có ${formatVND(currentBalance)}. Hãy rút tiền từ heo đất để tiếp tục.`,
      );
      return;
    }
    setBalanceErr(null);
    try {
      // Gọi /api/actions để server phân mức A (≤ 200k, có Hoàn tác 10s) hoặc mức B (> 200k, cần PIN)
      const action = await createPiggyDeposit(persona.user_id, { amount });
      if (action.status === "done") {
        topupPiggy(persona.user_id, piggyId, amount, name);
        syncAfterMutation();
        setUndo({
          kind: "topup",
          piggyId,
          delta: amount,
          serverActionId: action.action_id,
          label: `Đã nạp ${formatVND(amount)} vào "${name}" (Mức A)`,
          secondsLeft: 10,
        });
        return;
      }
      const status = await getPinStatus(persona.user_id);
      setPendingTopup({ piggyId, name, amount, action });
      setPinError(null);
      setPinMode(status.pin_set ? "verify" : "set");
    } catch (err) {
      setBalanceErr(
        err instanceof Error ? err.message : "Không kết nối được máy chủ nạp heo đất.",
      );
    }
  }

  async function handleConfirmPin(pin: string) {
    if (!pendingTopup) return;
    setPinBusy(true);
    setPinError(null);
    let pinIsSet = pinMode === "verify";
    try {
      if (!pinIsSet) {
        await setPin(persona.user_id, pin);
        pinIsSet = true;
      }
      const res = await confirmAction(persona.user_id, pendingTopup.action.action_id, { pin });
      topupPiggy(persona.user_id, pendingTopup.piggyId, pendingTopup.amount, pendingTopup.name);
      syncAfterMutation();
      setNotice(
        res.message_vi ||
          `Đã xác thực PIN và nạp ${formatVND(pendingTopup.amount)} vào "${pendingTopup.name}" (Mức B).`,
      );
      setTimeout(() => setNotice(null), 4000);
      setPendingTopup(null);
      setPinMode(null);
      setPinError(null);
    } catch (err) {
      const code = err instanceof ApiError ? err.code : undefined;
      const message = err instanceof Error ? err.message : "Không kết nối được máy chủ.";
      if (code && PIN_ERRORS.has(code)) {
        setPinMode(pinIsSet ? "verify" : "set");
        setPinError(message);
      } else {
        setPinMode(null);
        setPinError(null);
        setBalanceErr(message);
        if (code && ACTION_ENDED.has(code)) setPendingTopup(null);
      }
    } finally {
      setPinBusy(false);
    }
  }

  function handleUndo() {
    if (!undo) return;
    if (undo.kind === "create") {
      removeSimulatedPiggy(persona.user_id, undo.piggyId);
    } else if (undo.kind === "topup" && undo.delta) {
      if (undo.serverActionId) {
        undoAction(persona.user_id, undo.serverActionId).catch(() => undefined);
      }
      topupPiggy(persona.user_id, undo.piggyId, -undo.delta);
    }
    syncAfterMutation();
    setUndo(null);
    setNotice("Đã hoàn tác hành động vừa thực hiện.");
    setTimeout(() => setNotice(null), 3000);
  }

  function handleStartEdit(piggyId: string, name: string, amount: number) {
    setEditingId(piggyId);
    setEditName(name);
    setEditAmount(String(amount));
  }

  function handleSaveEdit(piggyId: string) {
    const amt = Number(editAmount);
    if (!editName.trim() || !Number.isFinite(amt) || amt < 10_000) return;
    setConfirmActionState({
      kind: "save_goal",
      piggyId,
      name: editName.trim(),
      amount: Math.round(amt),
    });
  }

  function toggleWeekday(day: number) {
    setRemWeekdays((prev) =>
      prev.includes(day)
        ? prev.length > 1
          ? prev.filter((d) => d !== day)
          : prev
        : [...prev, day],
    );
  }

  function toggleMonthDay(day: number) {
    setRemMonthDays((prev) =>
      prev.includes(day)
        ? prev.length > 1
          ? prev.filter((d) => d !== day)
          : prev
        : [...prev, day].sort((a, b) => a - b),
    );
  }

  function buildScheduleLabel(): string {
    if (remRepeat === "daily") return `Hàng ngày · ${remTime}`;
    if (remRepeat === "once") {
      const [y, m, d] = remOnceDate.split("-");
      return `Ngày ${d}/${m}/${y} · ${remTime}`;
    }
    if (remRepeat === "weekly") {
      const names = WEEKDAY_ITEMS.filter((w) => remWeekdays.includes(w.value)).map(
        (w) => w.label,
      );
      return `Hàng tuần (${names.join(", ")}) · ${remTime}`;
    }
    return `Hàng tháng (Ngày ${remMonthDays.join(", ")}) · ${remTime}`;
  }

  function handleAddReminder(e: FormEvent) {
    e.preventDefault();
    if (!remTitle.trim()) return;
    const label = buildScheduleLabel();
    addReminder(persona.user_id, remTitle.trim(), label, {
      time: remTime,
      repeatType: remRepeat,
      weekdays: remRepeat === "weekly" ? remWeekdays : undefined,
      monthDays: remRepeat === "monthly" ? remMonthDays : undefined,
      onceDate: remRepeat === "once" ? remOnceDate : undefined,
    });
    syncAfterMutation();
    setRemTitle("");
    setNotice(`Đã đặt nhắc nhở: ${label}`);
    setTimeout(() => setNotice(null), 4000);
  }

  async function executeConfirm() {
    if (!confirmActionState) return;
    if (confirmActionState.kind === "save_goal") {
      updateSimulatedPiggy(
        persona.user_id,
        confirmActionState.piggyId,
        confirmActionState.name,
        confirmActionState.amount,
      );
      syncAfterMutation();
      setEditingId(null);
      setNotice(`Đã cập nhật mục tiêu "${confirmActionState.name}".`);
    } else if (confirmActionState.kind === "complete_goal") {
      if (confirmActionState.savedAmount > 0) {
        try {
          await saveRecord(persona.user_id, {
            amount: confirmActionState.savedAmount,
            category: "other",
            counterparty: `Đập heo: ${confirmActionState.name}`,
            note: "Chuyển tiền từ heo đất hoàn thành về ví khả dụng",
            source: "wallet",
          });
        } catch {
          // nếu offline vẫn cập nhật cục bộ
        }
        withdrawPiggy(
          persona.user_id,
          confirmActionState.piggyId,
          confirmActionState.savedAmount,
          confirmActionState.name,
        );
      }
      completePiggy(persona.user_id, confirmActionState.piggyId);
      syncAfterMutation();
      setNotice(
        `🎉 Chúc mừng! Đã đập heo "${confirmActionState.name}" và chuyển ${formatVND(confirmActionState.savedAmount)} về ví khả dụng!`,
      );
    } else if (confirmActionState.kind === "withdraw_piggy") {
      try {
        await saveRecord(persona.user_id, {
          amount: confirmActionState.amount,
          category: "other",
          counterparty: `Rút heo đất: ${confirmActionState.name}`,
          note: "Rút tiền từ heo đất về ví khả dụng",
          source: "wallet",
        });
      } catch {
        // nếu offline vẫn cập nhật cục bộ
      }
      withdrawPiggy(
        persona.user_id,
        confirmActionState.piggyId,
        confirmActionState.amount,
        confirmActionState.name,
      );
      syncAfterMutation();
      setWithdrawingId(null);
      setWithdrawAmt("");
      setNotice(
        `Đã rút ${formatVND(confirmActionState.amount)} từ heo đất "${confirmActionState.name}" về ví khả dụng.`,
      );
    } else if (confirmActionState.kind === "delete_goal") {
      deletePiggyGoal(persona.user_id, confirmActionState.piggyId);
      syncAfterMutation();
      setNotice(`Đã xóa mục tiêu "${confirmActionState.name}".`);
    } else if (confirmActionState.kind === "delete_reminder") {
      deleteReminder(persona.user_id, confirmActionState.id);
      syncAfterMutation();
      setNotice(`Đã xóa nhắc nhở "${confirmActionState.title}".`);
    } else if (confirmActionState.kind === "reset_all") {
      resetOverlay(persona.user_id);
      resetSession(persona.user_id).catch(() => undefined);
      syncAfterMutation();
      setEditingId(null);
      setBalanceErr(null);
      setUndo(null);
      setNotice("Đã đặt lại toàn bộ dữ liệu mô phỏng về trạng thái gốc.");
    }
    setConfirmActionState(null);
    setTimeout(() => setNotice(null), 3500);
  }

  function handleCustomTopup(piggyId: string, name: string) {
    const raw = customTopups[piggyId] ?? "";
    const amt = Number(raw);
    if (!Number.isFinite(amt) || amt < 1000) return;
    void handleTopup(piggyId, name, Math.round(amt));
    setCustomTopups((prev) => ({ ...prev, [piggyId]: "" }));
  }

  function handleCompleteGoal(piggyId: string, name: string, savedAmount: number) {
    setConfirmActionState({ kind: "complete_goal", piggyId, name, savedAmount });
  }

  function handleRequestWithdraw(piggyId: string, name: string, maxSaved: number) {
    const num = Math.round(Number(withdrawAmt));
    if (!Number.isFinite(num) || num < 1000) {
      setBalanceErr("Vui lòng nhập số tiền rút hợp lệ (tối thiểu 1.000đ).");
      return;
    }
    if (num > maxSaved) {
      setBalanceErr(
        `Heo đất "${name}" hiện chỉ có ${formatVND(maxSaved)}, không thể rút quá số dư heo.`,
      );
      return;
    }
    setBalanceErr(null);
    setConfirmActionState({ kind: "withdraw_piggy", piggyId, name, amount: num });
  }

  function handleReset() {
    setConfirmActionState({ kind: "reset_all" });
  }

  return (
    <div className="flex-1 overflow-y-auto bg-canvas px-4 pb-8 pt-6">
      <div className="mb-4 flex items-center justify-between gap-2">
        <div>
          <h1 className="font-display text-[22px] font-bold text-ink">
            {en ? "Goals & Piggy Banks" : "Mục tiêu & Heo đất"}
          </h1>
          <p className="text-[12px] text-muted">
            {en
              ? "Level A actions: instant with 10-second Undo"
              : "Hành động Mức A: thực hiện ngay, cho phép Hoàn tác trong 10 giây"}
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <NotificationBell />
          <button
            type="button"
            onClick={handleReset}
            className="shrink-0 rounded-full border border-hairline-strong bg-white px-3 py-1.5 text-[11px] font-semibold text-muted"
          >
            {en ? "Reset" : "Đặt lại"}
          </button>
        </div>
      </div>

      {undo ? (
        <div className="mb-3 flex items-center justify-between gap-2 rounded-[14px] bg-ink px-3.5 py-2.5 text-[12px] text-white shadow">
          <span className="truncate">{undo.label}</span>
          <button
            type="button"
            onClick={handleUndo}
            className="shrink-0 rounded-full bg-rose px-3 py-1 text-[11px] font-semibold text-white"
          >
            Hoàn tác ({undo.secondsLeft}s)
          </button>
        </div>
      ) : null}

      {notice ? (
        <p className="mb-3 rounded-[14px] bg-success-soft px-3.5 py-2 text-[12px] font-medium text-success">
          ✓ {notice}
        </p>
      ) : null}

      {balanceErr ? (
        <p
          role="alert"
          className="mb-3 rounded-[14px] bg-blush-50 px-3.5 py-2 text-[12px] font-medium text-danger"
        >
          ⚠️ {balanceErr}
        </p>
      ) : null}

      <p className="mb-3 text-[12px] text-muted">
        {en ? "Available wallet balance:" : "Số dư ví khả dụng:"}{" "}
        <strong className="text-ink">{formatVND(currentBalance)}</strong>
      </p>

      {/* Create Piggy form */}
      <form
        onSubmit={handleCreate}
        className="mb-4 flex flex-col gap-3 rounded-[20px] border border-hairline bg-white p-4 shadow-sm"
      >
        <p className="text-[14px] font-bold text-ink">
          {en ? "Create new piggy bank" : "Tạo heo đất mới"}
        </p>
        <div className="grid grid-cols-2 gap-2.5">
          <input
            type="text"
            value={goalName}
            onChange={(e) => setGoalName(e.target.value)}
            placeholder={en ? "Goal name (e.g. Laptop)" : "Tên mục tiêu (vd: Laptop)"}
            className="h-10 rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
          />
          <input
            type="number"
            min={10000}
            step={1}
            value={goalAmount}
            onChange={(e) => setGoalAmount(e.target.value)}
            placeholder={en ? "Target amount (VND)" : "Mục tiêu (VND)"}
            className="h-10 rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
          />
        </div>
        <button
          type="submit"
          disabled={!goalName.trim()}
          className="inline-flex h-10 w-full items-center justify-center rounded-full bg-rose text-[13px] font-semibold text-white disabled:opacity-50"
        >
          {en ? "Create Piggy Bank (Level A)" : "Tạo heo đất (Mức A)"}
        </button>
      </form>

      {/* Piggy List */}
      <div className="flex flex-col gap-3">
        {allPiggies.length === 0 ? (
          <p className="rounded-[18px] border border-hairline bg-white p-5 text-center text-[13px] text-muted">
            {en
              ? "No goals yet. Create your first piggy bank above!"
              : "Chưa có mục tiêu nào. Hãy tạo heo đất đầu tiên ở trên!"}
          </p>
        ) : (
          allPiggies.map((piggy) => {
            const reached = piggy.saved_amount >= piggy.goal_amount;
            const remaining = Math.max(0, piggy.goal_amount - piggy.saved_amount);
            const pct = reached
              ? 100
              : Math.min(
                  99,
                  Math.floor((piggy.saved_amount / Math.max(piggy.goal_amount, 1)) * 100),
                );
            const completed = overlay.completedPiggies.includes(piggy.piggy_id);
            return (
              <section
                key={piggy.piggy_id}
                className={`rounded-[18px] border p-4 shadow-sm ${
                  reached
                    ? "border-success/40 bg-success-soft/35"
                    : "border-hairline bg-white"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <p className="text-[15px] font-bold text-ink">
                    {completed ? "🏆" : reached ? "🎉" : "🐷"} {piggy.goal_name}
                  </p>
                  <div className="flex items-center gap-1.5">
                    {!completed && piggy.saved_amount > 0 && withdrawingId !== piggy.piggy_id ? (
                      <button
                        type="button"
                        onClick={() => {
                          setEditingId(null);
                          setWithdrawingId(piggy.piggy_id);
                          setWithdrawAmt(String(piggy.saved_amount));
                          setBalanceErr(null);
                        }}
                        className="rounded-full border border-rose/40 bg-blush-50 px-2.5 py-0.5 text-[11px] font-semibold text-rose-deep"
                      >
                        {en ? "Withdraw" : "Rút tiền"}
                      </button>
                    ) : null}
                    {!completed && editingId !== piggy.piggy_id ? (
                      <button
                        type="button"
                        onClick={() =>
                          handleStartEdit(
                            piggy.piggy_id,
                            piggy.goal_name,
                            piggy.goal_amount,
                          )
                        }
                        className="rounded-full border border-hairline bg-canvas px-2.5 py-0.5 text-[11px] font-semibold text-muted"
                      >
                        {en ? "Edit" : "Sửa"}
                      </button>
                    ) : null}
                    <Badge tone={reached ? "success" : "neutral"}>
                      {completed ? (en ? "Completed" : "Đã hoàn thành") : `${pct}%`}
                    </Badge>
                  </div>
                </div>

                {editingId === piggy.piggy_id ? (
                  <div className="mt-2.5 flex flex-col gap-2 rounded-[14px] border border-hairline bg-canvas p-3">
                    <input
                      type="text"
                      value={editName}
                      onChange={(e) => setEditName(e.target.value)}
                      placeholder="Tên mục tiêu"
                      className="h-9 rounded-[10px] border border-hairline-strong bg-white px-3 text-[13px] text-ink outline-none focus:border-rose"
                    />
                    <input
                      type="number"
                      min={10000}
                      step={1}
                      value={editAmount}
                      onChange={(e) => setEditAmount(e.target.value)}
                      placeholder="Số tiền mục tiêu (VND)"
                      className="h-9 rounded-[10px] border border-hairline-strong bg-white px-3 text-[13px] text-ink outline-none focus:border-rose"
                    />
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => setEditingId(null)}
                        className="h-8 flex-1 rounded-full border border-hairline-strong bg-white text-[12px] font-semibold text-muted"
                      >
                        Hủy
                      </button>
                      <button
                        type="button"
                        onClick={() => handleSaveEdit(piggy.piggy_id)}
                        className="h-8 flex-1 rounded-full bg-rose text-[12px] font-semibold text-white"
                      >
                        Lưu mục tiêu
                      </button>
                    </div>
                  </div>
                ) : null}

                {withdrawingId === piggy.piggy_id ? (
                  <div className="mt-2.5 flex flex-col gap-2 rounded-[14px] border border-rose/30 bg-blush-50/60 p-3">
                    <div className="flex items-center justify-between text-[12px]">
                      <span className="font-semibold text-ink">
                        Rút về ví khả dụng (tối đa {formatVND(piggy.saved_amount)})
                      </span>
                      <button
                        type="button"
                        onClick={() => setWithdrawAmt(String(piggy.saved_amount))}
                        className="text-[11px] font-semibold text-rose-deep underline"
                      >
                        Rút hết
                      </button>
                    </div>
                    <input
                      type="number"
                      min={1000}
                      max={piggy.saved_amount}
                      step={1}
                      value={withdrawAmt}
                      onChange={(e) => setWithdrawAmt(e.target.value)}
                      placeholder="Nhập số tiền muốn rút (VND)"
                      className="h-9 rounded-[10px] border border-hairline-strong bg-white px-3 text-[13px] text-ink outline-none focus:border-rose"
                    />
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          setWithdrawingId(null);
                          setWithdrawAmt("");
                        }}
                        className="h-8 flex-1 rounded-full border border-hairline-strong bg-white text-[12px] font-semibold text-muted"
                      >
                        Hủy
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          handleRequestWithdraw(
                            piggy.piggy_id,
                            piggy.goal_name,
                            piggy.saved_amount,
                          )
                        }
                        className="h-8 flex-1 rounded-full bg-rose text-[12px] font-semibold text-white"
                      >
                        Xác nhận rút
                      </button>
                    </div>
                  </div>
                ) : null}

                <p className="mt-1 text-[12px] text-muted">
                  {en ? "Saved" : "Đã tiết kiệm"}{" "}
                  <span className="font-semibold text-ink">
                    {formatVND(piggy.saved_amount)}
                  </span>{" "}
                  / {formatVND(piggy.goal_amount)}
                  {!reached && remaining > 0 ? (
                    <span className="ml-1 text-[11px] text-muted">
                      ({en ? "remaining" : "còn thiếu"} {formatVND(remaining)})
                    </span>
                  ) : null}
                </p>
                <ProgressBar
                  value={pct}
                  label={piggy.goal_name}
                  className="mt-2.5"
                />
                {completed ? (
                  <div className="mt-3 flex flex-col gap-2">
                    <p className="rounded-[12px] bg-white px-3 py-2 text-[12px] font-semibold text-success">
                      {en
                        ? "🏆 Awesome! Goal completed and funds returned to your available wallet."
                        : "🏆 Tuyệt vời! Bạn đã hoàn thành mục tiêu này và chuyển tiền về ví khả dụng."}
                    </p>
                    <button
                      type="button"
                      onClick={() =>
                        setConfirmActionState({
                          kind: "delete_goal",
                          piggyId: piggy.piggy_id,
                          name: piggy.goal_name,
                        })
                      }
                      className="h-9 w-full rounded-full border border-danger/30 bg-white text-[12px] font-semibold text-danger"
                    >
                      🗑️ {en ? "Delete completed goal" : "Xóa mục tiêu đã hoàn thành"}
                    </button>
                  </div>
                ) : reached ? (
                  <div className="mt-3 flex flex-col gap-2">
                    <p className="text-[12px] font-semibold text-success">
                      {en
                        ? "🎉 Congrats! Your piggy bank reached 100%!"
                        : "🎉 Chúc mừng! Heo đất đã đạt đủ 100% mục tiêu!"}
                    </p>
                    <button
                      type="button"
                      onClick={() =>
                        handleCompleteGoal(
                          piggy.piggy_id,
                          piggy.goal_name,
                          piggy.saved_amount,
                        )
                      }
                      className="h-10 w-full rounded-full bg-success text-[13px] font-semibold text-white"
                    >
                      🎉 {en ? "Break piggy & move to wallet" : "Đập heo & Chuyển tiền về ví"}
                    </button>
                  </div>
                ) : (
                  <div className="mt-3 flex flex-col gap-2">
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          void handleTopup(piggy.piggy_id, piggy.goal_name, 50_000)
                        }
                        className="h-9 flex-1 rounded-full border border-hairline-strong bg-blush-50 text-[12px] font-semibold text-rose-deep"
                      >
                        + {en ? "Add" : "Nạp"} {formatVND(50_000)}
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          void handleTopup(piggy.piggy_id, piggy.goal_name, 100_000)
                        }
                        className="h-9 flex-1 rounded-full bg-rose text-[12px] font-semibold text-white"
                      >
                        + {en ? "Add" : "Nạp"} {formatVND(100_000)}
                      </button>
                    </div>
                    <div className="flex gap-2">
                      <input
                        type="number"
                        min={1000}
                        step={1}
                        value={customTopups[piggy.piggy_id] ?? ""}
                        onChange={(e) =>
                          setCustomTopups((prev) => ({
                            ...prev,
                            [piggy.piggy_id]: e.target.value,
                          }))
                        }
                        placeholder={
                          en ? "Custom amount (VND)" : "Nhập số tiền khác (VND)"
                        }
                        className="h-9 flex-1 rounded-full border border-hairline-strong bg-canvas px-3.5 text-[12px] text-ink outline-none focus:border-rose"
                      />
                      <button
                        type="button"
                        disabled={
                          !customTopups[piggy.piggy_id] ||
                          Number(customTopups[piggy.piggy_id]) < 1000
                        }
                        onClick={() =>
                          handleCustomTopup(piggy.piggy_id, piggy.goal_name)
                        }
                        className="h-9 shrink-0 rounded-full bg-ink px-4 text-[12px] font-semibold text-white disabled:opacity-40"
                      >
                        {en ? "Deposit" : "Nạp"}
                      </button>
                    </div>
                  </div>
                )}
              </section>
            );
          })
        )}

        {/* Thiết lập nhắc nhở */}
        <section className="mt-2 rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
          <h2 className="mb-2.5 text-[15px] font-bold text-ink">
            🔔 {en ? "Savings Reminders" : "Thiết lập nhắc nhở"}
          </h2>
          <form onSubmit={handleAddReminder} className="mb-3 flex flex-col gap-2.5">
            <input
              type="text"
              value={remTitle}
              onChange={(e) => setRemTitle(e.target.value)}
              placeholder={
                en
                  ? "Reminder note (e.g. Top up piggy bank, Pay electricity...)"
                  : "Nội dung nhắc (vd: Nạp heo đất, Đóng tiền điện...)"
              }
              className="h-9 rounded-[10px] border border-hairline-strong bg-canvas px-3 text-[12px] text-ink outline-none focus:border-rose"
            />

            {/* Chọn kiểu lặp lại */}
            <div className="grid grid-cols-4 gap-1 rounded-[12px] border border-hairline bg-canvas p-1">
              {(
                [
                  ["once", en ? "Once" : "Một lần"],
                  ["daily", en ? "Daily" : "Hàng ngày"],
                  ["weekly", "Hàng tuần"],
                  ["monthly", "Hàng tháng"],
                ] as const
              ).map(([type, label]) => (
                <button
                  key={type}
                  type="button"
                  onClick={() => setRemRepeat(type)}
                  className={`rounded-[8px] py-1.5 text-[11px] font-semibold transition-colors ${
                    remRepeat === type
                      ? "bg-rose text-white"
                      : "text-muted hover:text-ink"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            {/* Bộ chọn ngày trực quan theo kiểu lặp */}
            {remRepeat === "once" ? (
              <div className="flex items-center justify-between gap-2 rounded-[12px] bg-canvas px-3 py-2 text-[12px]">
                <span className="font-medium text-muted">Chọn ngày:</span>
                <input
                  type="date"
                  value={remOnceDate}
                  onChange={(e) => setRemOnceDate(e.target.value)}
                  className="h-8 rounded-[8px] border border-hairline-strong bg-white px-2 text-[12px] font-semibold text-ink outline-none focus:border-rose"
                />
              </div>
            ) : remRepeat === "weekly" ? (
              <div className="rounded-[12px] bg-canvas p-2.5">
                <p className="mb-1.5 text-[11px] font-medium text-muted">
                  Chọn các ngày trong tuần (chọn nhiều):
                </p>
                <div className="grid grid-cols-7 gap-1">
                  {WEEKDAY_ITEMS.map((w) => {
                    const active = remWeekdays.includes(w.value);
                    return (
                      <button
                        key={w.value}
                        type="button"
                        onClick={() => toggleWeekday(w.value)}
                        className={`h-8 rounded-full text-[11px] font-bold transition-colors ${
                          active
                            ? "bg-rose text-white shadow-sm"
                            : "border border-hairline bg-white text-ink"
                        }`}
                      >
                        {w.label}
                      </button>
                    );
                  })}
                </div>
              </div>
            ) : remRepeat === "monthly" ? (
              <div className="rounded-[12px] bg-canvas p-2.5">
                <p className="mb-1.5 text-[11px] font-medium text-muted">
                  Chọn ngày trong tháng (chọn nhiều):
                </p>
                <div className="grid grid-cols-7 gap-1">
                  {MONTH_DAYS.map((day) => {
                    const active = remMonthDays.includes(day);
                    return (
                      <button
                        key={day}
                        type="button"
                        onClick={() => toggleMonthDay(day)}
                        className={`h-7 rounded-[8px] text-[11px] font-semibold transition-colors ${
                          active
                            ? "bg-rose text-white shadow-sm"
                            : "border border-hairline bg-white text-ink"
                        }`}
                      >
                        {day}
                      </button>
                    );
                  })}
                </div>
              </div>
            ) : null}

            {/* Chọn giờ + Nút thêm */}
            <div className="flex items-center gap-2">
              <label className="text-[12px] font-medium text-muted">Giờ:</label>
              <input
                type="time"
                value={remTime}
                onChange={(e) => setRemTime(e.target.value)}
                aria-label="Giờ nhắc nhở"
                className="h-9 w-28 shrink-0 rounded-[10px] border border-hairline-strong bg-canvas px-2 text-[12px] font-semibold text-ink outline-none focus:border-rose"
              />
              <button
                type="submit"
                disabled={!remTitle.trim()}
                className="h-9 flex-1 rounded-full bg-rose px-3.5 text-[12px] font-semibold text-white disabled:opacity-50"
              >
                + Đặt lịch nhắc
              </button>
            </div>
            <p className="text-[11px] text-muted">
              Lịch đã chọn:{" "}
              <strong className="text-rose-deep">{buildScheduleLabel()}</strong>
            </p>
          </form>

          {overlay.reminders.length === 0 ? (
            <p className="text-[12px] text-muted">Chưa có lịch nhắc nào.</p>
          ) : (
            <ul className="flex flex-col gap-2">
              {overlay.reminders.map((rem) => (
                <li
                  key={rem.id}
                  className="flex items-center justify-between gap-2 rounded-[12px] bg-canvas px-3 py-2.5 text-[12px]"
                >
                  <div className="min-w-0 flex-1">
                    <p
                      className={`truncate font-semibold ${
                        rem.enabled ? "text-ink" : "text-muted line-through"
                      }`}
                    >
                      {rem.title}
                    </p>
                    <p className="text-[11px] text-muted">{rem.schedule}</p>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        toggleReminder(persona.user_id, rem.id);
                        syncAfterMutation();
                      }}
                      className={`rounded-full px-2.5 py-1 text-[11px] font-semibold ${
                        rem.enabled
                          ? "bg-success-soft text-success"
                          : "bg-blush-50 text-muted"
                      }`}
                    >
                      {rem.enabled ? "Bật" : "Tắt"}
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        setConfirmActionState({
                          kind: "delete_reminder",
                          id: rem.id,
                          title: rem.title,
                        })
                      }
                      className="text-[11px] font-semibold text-danger"
                    >
                      Xóa
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* Simulated Installments recorded from Level B */}
        {overlay.installments.length > 0 ? (
          <section className="mt-2 rounded-[18px] border border-hairline bg-white p-4 shadow-sm">
            <h2 className="mb-2 text-[14px] font-bold text-ink">
              Kế hoạch trả góp đã ghi nhận (mô phỏng)
            </h2>
            <ul className="flex flex-col gap-2">
              {overlay.installments.map((ins) => (
                <li
                  key={ins.id}
                  className="rounded-[12px] bg-canvas p-3 text-[12px]"
                >
                  <p className="font-semibold text-ink">{ins.title}</p>
                  <p className="text-muted">
                    {formatVND(ins.monthlyPayment)}/tháng × {ins.months} tháng
                  </p>
                </li>
              ))}
            </ul>
          </section>
        ) : null}
      </div>

      <ConfirmDialog
        open={confirmActionState !== null}
        title={
          confirmActionState?.kind === "delete_reminder"
            ? "Xác nhận xóa nhắc nhở?"
            : confirmActionState?.kind === "reset_all"
              ? "Xác nhận đặt lại dữ liệu?"
              : confirmActionState?.kind === "complete_goal"
                ? "Xác nhận đập heo đất?"
                : confirmActionState?.kind === "withdraw_piggy"
                  ? "Xác nhận rút tiền từ heo đất?"
                  : confirmActionState?.kind === "delete_goal"
                    ? "Xác nhận xóa mục tiêu?"
                    : "Xác nhận thay đổi mục tiêu?"
        }
        description={
          confirmActionState?.kind === "delete_reminder"
            ? `Bạn có chắc muốn xóa lịch nhắc "${confirmActionState.title}"?`
            : confirmActionState?.kind === "reset_all"
              ? "Toàn bộ giao dịch tự ghi, heo đất tạo thêm và chuyển khoản mô phỏng sẽ trở về trạng thái ban đầu."
              : confirmActionState?.kind === "complete_goal"
                ? `Đập heo "${confirmActionState.name}" và chuyển toàn bộ ${formatVND(confirmActionState.savedAmount)} về số dư ví khả dụng? Sau khi hoàn thành bạn có thể xóa mục tiêu này.`
                : confirmActionState?.kind === "withdraw_piggy"
                  ? `Rút ${formatVND(confirmActionState.amount)} từ heo đất "${confirmActionState.name}" về số dư ví khả dụng? Lưu ý: rút tiền sớm có thể làm chậm tiến độ mục tiêu.`
                  : confirmActionState?.kind === "delete_goal"
                    ? `Xóa mục tiêu "${confirmActionState.name}" khỏi danh sách heo đất?`
                    : confirmActionState
                      ? `Cập nhật mục tiêu "${confirmActionState.name}" thành ${formatVND(confirmActionState.amount)}?`
                      : ""
        }
        confirmLabel={
          confirmActionState?.kind === "save_goal"
            ? "Lưu thay đổi"
            : confirmActionState?.kind === "complete_goal"
              ? "Đập heo"
              : confirmActionState?.kind === "withdraw_piggy"
                ? "Rút về ví"
                : confirmActionState?.kind === "delete_goal"
                  ? "Xóa mục tiêu"
                  : "Xác nhận"
        }
        tone={
          confirmActionState?.kind === "save_goal" ||
          confirmActionState?.kind === "complete_goal" ||
          confirmActionState?.kind === "withdraw_piggy"
            ? "primary"
            : "danger"
        }
        onConfirm={() => void executeConfirm()}
        onCancel={() => setConfirmActionState(null)}
      />

      {pinMode && pendingTopup ? (
        <PinPad
          mode={pinMode}
          summary={`Nạp ${formatVND(pendingTopup.amount)} vào "${pendingTopup.name}"`}
          busy={pinBusy}
          error={pinError}
          onSubmit={(pin) => void handleConfirmPin(pin)}
          onCancel={closePin}
        />
      ) : null}
    </div>
  );
}
