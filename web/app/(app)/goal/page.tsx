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
  createPiggyWithdraw,
  getPinStatus,
  resetSession,
  setPin,
  undoAction,
  type PendingAction,
} from "@/lib/api";
import { isServerUser, loadWallet } from "@/lib/data";
import { formatVND } from "@/lib/format";
import { t, useLanguage } from "@/lib/i18n";
import { usePersona } from "@/lib/session";
import type { Persona } from "@/lib/types";
import { useResource } from "@/lib/useResource";

import { serverText } from "@/lib/serverText";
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
  { value: 1, label: "T2", en: "Mon" },
  { value: 2, label: "T3", en: "Tue" },
  { value: 3, label: "T4", en: "Wed" },
  { value: 4, label: "T5", en: "Thu" },
  { value: 5, label: "T6", en: "Fri" },
  { value: 6, label: "T7", en: "Sat" },
  { value: 0, label: "CN", en: "Sun" },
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
  const [undo, setUndo] = useState<UndoAction | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [balanceErr, setBalanceErr] = useState<string | null>(null);

  // Reminder form state (visual picker: once / daily / weekly / monthly)
  const [remTitle, setRemTitle] = useState("");
  const [remRepeat, setRemRepeat] = useState<ReminderRepeat>("weekly");
  const [remTime, setRemTime] = useState("20:00");
  const [remWeekdays, setRemWeekdays] = useState<number[]>([0]); // Default Sunday
  const [remMonthDays, setRemMonthDays] = useState<number[]>([1]); // Default day 1
  const [remOnceDate, setRemOnceDate] = useState<string>(() => todayLocalIso());

  // Confirm dialog state
  const [confirmActionState, setConfirmActionState] = useState<
    | { kind: "save_goal"; piggyId: string; name: string; amount: number }
    | { kind: "complete_goal"; piggyId: string; name: string; savedAmount: number }
    | { kind: "withdraw_goal"; piggyId: string; name: string; amount: number }
    | { kind: "delete_goal"; piggyId: string; name: string }
    | { kind: "delete_reminder"; id: string; title: string }
    | { kind: "reset_all" }
    | null
  >(null);

  // Server-side PIN confirmation for Level B actions: piggy deposit > 200k, piggy withdrawal, or breaking piggy
  const [pendingTopup, setPendingTopup] = useState<{
    kind: "topup" | "withdraw" | "partial_withdraw";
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
        t(`Số dư khả dụng của bạn không đủ. Bạn hiện có ${formatVND(currentBalance)}.`, `Your available balance is not enough. You have ${formatVND(currentBalance)}.`),
      );
      return;
    }
    setBalanceErr(null);
    try {
      // Call /api/actions so server classifies Level A (≤ 200k, 10s Undo) or Level B (> 200k, PIN required)
      const action = await createPiggyDeposit(persona.user_id, { amount });
      if (action.status === "done") {
        topupPiggy(persona.user_id, piggyId, amount, name);
        syncAfterMutation();
        setUndo({
          kind: "topup",
          piggyId,
          delta: amount,
          serverActionId: action.action_id,
          label: t(`Đã nạp ${formatVND(amount)} vào "${name}" (Mức A)`, `Added ${formatVND(amount)} to "${name}" (Level A)`),
          secondsLeft: 10,
        });
        return;
      }
      const status = await getPinStatus(persona.user_id);
      setPendingTopup({ kind: "topup", piggyId, name, amount, action });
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
      if (pendingTopup.kind === "withdraw") {
        finishSmash(pendingTopup.piggyId, pendingTopup.name, pendingTopup.amount);
      } else if (pendingTopup.kind === "partial_withdraw") {
        finishPartialWithdraw(pendingTopup.piggyId, pendingTopup.name, pendingTopup.amount);
      } else {
        topupPiggy(persona.user_id, pendingTopup.piggyId, pendingTopup.amount, pendingTopup.name);
        syncAfterMutation();
        setNotice(
          serverText(res.message_vi) ||
            t(`Đã xác thực PIN và nạp ${formatVND(pendingTopup.amount)} vào "${pendingTopup.name}" (Mức B).`, `PIN verified, added ${formatVND(pendingTopup.amount)} to "${pendingTopup.name}" (Level B).`),
        );
        setTimeout(() => setNotice(null), 4000);
      }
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
    setNotice(t("Đã hoàn tác hành động vừa thực hiện.", "The last action was undone."));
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
    if (remRepeat === "daily") return t(`Hàng ngày · ${remTime}`, `Daily · ${remTime}`);
    if (remRepeat === "once") {
      const [y, m, d] = remOnceDate.split("-");
      return t(`Ngày ${d}/${m}/${y} · ${remTime}`, `On ${d}/${m}/${y} · ${remTime}`);
    }
    if (remRepeat === "weekly") {
      const names = WEEKDAY_ITEMS.filter((w) => remWeekdays.includes(w.value)).map(
        (w) => t(w.label, w.en),
      );
      return t(`Hàng tuần (${names.join(", ")}) · ${remTime}`, `Weekly (${names.join(", ")}) · ${remTime}`);
    }
    return t(`Hàng tháng (Ngày ${remMonthDays.join(", ")}) · ${remTime}`, `Monthly (day ${remMonthDays.join(", ")}) · ${remTime}`);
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
    setNotice(t(`Đã đặt nhắc nhở: ${label}`, `Reminder set: ${label}`));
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
      setNotice(t(`Đã cập nhật mục tiêu "${confirmActionState.name}".`, `Goal "${confirmActionState.name}" updated.`));
    } else if (confirmActionState.kind === "complete_goal") {
      const { piggyId, name, savedAmount } = confirmActionState;
      setConfirmActionState(null);
      if (savedAmount > 0 && isServerUser(persona.user_id)) {
        // Withdrawal is a monetary action: server classifies Level B (PIN required) and records a piggy withdrawal
        try {
          const action = await createPiggyWithdraw(persona.user_id, savedAmount);
          const status = await getPinStatus(persona.user_id);
          setPendingTopup({ kind: "withdraw", piggyId, name, amount: savedAmount, action });
          setPinError(null);
          setPinMode(status.pin_set ? "verify" : "set");
        } catch (err) {
          setBalanceErr(err instanceof Error ? err.message : "Không kết nối được máy chủ.");
        }
        return;
      }
      finishSmash(piggyId, name, savedAmount);
      return;
    } else if (confirmActionState.kind === "withdraw_goal") {
      const { piggyId, name, amount } = confirmActionState;
      setConfirmActionState(null);
      if (amount > 0 && isServerUser(persona.user_id)) {
        try {
          const action = await createPiggyWithdraw(persona.user_id, amount);
          const status = await getPinStatus(persona.user_id);
          setPendingTopup({ kind: "partial_withdraw", piggyId, name, amount, action });
          setPinError(null);
          setPinMode(status.pin_set ? "verify" : "set");
        } catch (err) {
          setBalanceErr(err instanceof Error ? err.message : "Không kết nối được máy chủ.");
        }
        return;
      }
      finishPartialWithdraw(piggyId, name, amount);
      return;
    } else if (confirmActionState.kind === "delete_goal") {
      deletePiggyGoal(persona.user_id, confirmActionState.piggyId);
      syncAfterMutation();
      setNotice(t(`Đã xóa mục tiêu "${confirmActionState.name}".`, `Goal "${confirmActionState.name}" deleted.`));
    } else if (confirmActionState.kind === "delete_reminder") {
      deleteReminder(persona.user_id, confirmActionState.id);
      syncAfterMutation();
      setNotice(t(`Đã xóa nhắc nhở "${confirmActionState.title}".`, `Reminder "${confirmActionState.title}" deleted.`));
    } else if (confirmActionState.kind === "reset_all") {
      resetOverlay(persona.user_id);
      resetSession(persona.user_id).catch(() => undefined);
      syncAfterMutation();
      setEditingId(null);
      setBalanceErr(null);
      setUndo(null);
      setNotice(t("Đã đặt lại toàn bộ dữ liệu mô phỏng về trạng thái gốc.", "All simulated data was reset to the original state."));
    }
    setConfirmActionState(null);
    setTimeout(() => setNotice(null), 3500);
  }

  /** After withdrawal: record browser-created piggy portion and mark goal as completed. */
  function finishSmash(piggyId: string, name: string, amount: number) {
    // Server piggies are already deducted by server; browser-created piggies (and custom accounts) are recorded here
    if (amount > 0 && (!isServerUser(persona.user_id) || piggyId.startsWith("pg_sim_"))) {
      withdrawPiggy(persona.user_id, piggyId, amount, name);
    }
    completePiggy(persona.user_id, piggyId);
    // Previous top-up can no longer be undone: funds have been withdrawn from piggy
    setUndo(null);
    syncAfterMutation();
    setNotice(
      t(
        `🎉 Chúc mừng! Đã đập heo "${name}" và chuyển ${formatVND(amount)} về ví khả dụng!`,
        `🎉 Congrats! Piggy bank "${name}" broken and ${formatVND(amount)} moved to your wallet!`,
      ),
    );
    setTimeout(() => setNotice(null), 4000);
  }

  /** Withdraw part or all funds from an active piggy bank back to available wallet. */
  function finishPartialWithdraw(piggyId: string, name: string, amount: number) {
    if (amount > 0 && (!isServerUser(persona.user_id) || piggyId.startsWith("pg_sim_"))) {
      withdrawPiggy(persona.user_id, piggyId, amount, name);
    }
    setUndo(null);
    setCustomTopups((prev) => ({ ...prev, [piggyId]: "" }));
    syncAfterMutation();
    setNotice(
      t(
        `Đã rút ${formatVND(amount)} từ "${name}" về ví khả dụng!`,
        `Withdrew ${formatVND(amount)} from "${name}" to your available wallet!`,
      ),
    );
    setTimeout(() => setNotice(null), 4000);
  }

  function handleRequestWithdraw(piggyId: string, name: string, savedAmount: number, rawAmount?: number) {
    const amt = Math.round(rawAmount ?? Number(customTopups[piggyId] ?? ""));
    if (!Number.isFinite(amt) || amt < 1000) {
      setBalanceErr(
        t("Số tiền rút tối thiểu là 1.000đ.", "Minimum withdrawal amount is 1,000đ."),
      );
      return;
    }
    if (amt > savedAmount) {
      setBalanceErr(
        t(
          `Số tiền rút vượt quá số tiền hiện có trong "${name}" (${formatVND(savedAmount)}).`,
          `Withdrawal exceeds saved balance in "${name}" (${formatVND(savedAmount)}).`,
        ),
      );
      return;
    }
    setBalanceErr(null);
    setConfirmActionState({ kind: "withdraw_goal", piggyId, name, amount: amt });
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
        <div className="mb-3 flex items-center justify-between gap-2 rounded-[14px] border border-hairline bg-plum px-3.5 py-2.5 text-[12px] text-white shadow">
          <span className="truncate">{undo.label}</span>
          <button
            type="button"
            onClick={handleUndo}
            className="shrink-0 rounded-full bg-rose px-3 py-1 text-[11px] font-semibold text-white"
          >
            {t("Hoàn tác", "Undo")} ({undo.secondsLeft}s)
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
            const reached = piggy.saved_amount > 0 && piggy.saved_amount >= piggy.goal_amount;
            const remaining = Math.max(0, piggy.goal_amount - piggy.saved_amount);
            const pct = reached
              ? 100
              : Math.min(
                  99,
                  Math.floor((piggy.saved_amount / Math.max(piggy.goal_amount, 1)) * 100),
                );
            // A broken piggy that receives a new deposit (e.g. from AI Chat) returns to active saving state
            const completed =
              overlay.completedPiggies.includes(piggy.piggy_id) && piggy.saved_amount === 0;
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
                    {completed ? "🏆" : reached ? "🎉" : "🐷"} {serverText(piggy.goal_name)}
                  </p>
                  <div className="flex items-center gap-1.5">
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
                      placeholder={t("Tên mục tiêu", "Goal name")}
                      className="h-9 rounded-[10px] border border-hairline-strong bg-white px-3 text-[13px] text-ink outline-none focus:border-rose"
                    />
                    <input
                      type="number"
                      min={10000}
                      step={1}
                      value={editAmount}
                      onChange={(e) => setEditAmount(e.target.value)}
                      placeholder={t("Số tiền mục tiêu (VND)", "Goal amount (VND)")}
                      className="h-9 rounded-[10px] border border-hairline-strong bg-white px-3 text-[13px] text-ink outline-none focus:border-rose"
                    />
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => setEditingId(null)}
                        className="h-8 flex-1 rounded-full border border-hairline-strong bg-white text-[12px] font-semibold text-muted"
                      >
                        {t("Hủy", "Cancel")}
                      </button>
                      <button
                        type="button"
                        onClick={() => handleSaveEdit(piggy.piggy_id)}
                        className="h-8 flex-1 rounded-full bg-rose text-[12px] font-semibold text-white"
                      >
                        {t("Lưu mục tiêu", "Save goal")}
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
                  label={serverText(piggy.goal_name)}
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
                        className="h-9 shrink-0 rounded-full bg-rose px-3.5 text-[12px] font-semibold text-white disabled:opacity-40"
                      >
                        {en ? "Deposit" : "Nạp"}
                      </button>
                      {piggy.saved_amount > 0 ? (
                        <button
                          type="button"
                          disabled={
                            !customTopups[piggy.piggy_id] ||
                            Number(customTopups[piggy.piggy_id]) < 1000
                          }
                          onClick={() =>
                            handleRequestWithdraw(
                              piggy.piggy_id,
                              piggy.goal_name,
                              piggy.saved_amount,
                            )
                          }
                          className="h-9 shrink-0 rounded-full border border-hairline-strong bg-canvas px-3.5 text-[12px] font-semibold text-ink transition-colors hover:border-rose/60 hover:text-rose-deep disabled:opacity-40"
                        >
                          {en ? "Withdraw" : "Rút"}
                        </button>
                      ) : null}
                    </div>
                  </div>
                )}
              </section>
            );
          })
        )}

        {/* Reminder setup */}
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

            {/* Repeat mode selector */}
            <div className="grid grid-cols-4 gap-1 rounded-[12px] border border-hairline bg-canvas p-1">
              {(
                [
                  ["once", en ? "Once" : "Một lần"],
                  ["daily", en ? "Daily" : "Hàng ngày"],
                  ["weekly", en ? "Weekly" : "Hàng tuần"],
                  ["monthly", en ? "Monthly" : "Hàng tháng"],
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

            {/* Visual date picker by repeat mode */}
            {remRepeat === "once" ? (
              <div className="flex items-center justify-between gap-2 rounded-[12px] bg-canvas px-3 py-2 text-[12px]">
                <span className="font-medium text-muted">{t("Chọn ngày:", "Pick a date:")}</span>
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
                  {t("Chọn các ngày trong tuần (chọn nhiều):", "Pick weekdays (multiple):")}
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
                        {t(w.label, w.en)}
                      </button>
                    );
                  })}
                </div>
              </div>
            ) : remRepeat === "monthly" ? (
              <div className="rounded-[12px] bg-canvas p-2.5">
                <p className="mb-1.5 text-[11px] font-medium text-muted">
                  {t("Chọn ngày trong tháng (chọn nhiều):", "Pick days of the month (multiple):")}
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

            {/* Time picker + Add button */}
            <div className="flex items-center gap-2">
              <label className="text-[12px] font-medium text-muted">{t("Giờ:", "Time:")}</label>
              <input
                type="time"
                value={remTime}
                onChange={(e) => setRemTime(e.target.value)}
                aria-label={t("Giờ nhắc nhở", "Reminder time")}
                className="h-9 w-28 shrink-0 rounded-[10px] border border-hairline-strong bg-canvas px-2 text-[12px] font-semibold text-ink outline-none focus:border-rose"
              />
              <button
                type="submit"
                disabled={!remTitle.trim()}
                className="h-9 flex-1 rounded-full bg-rose px-3.5 text-[12px] font-semibold text-white disabled:opacity-50"
              >
                {t("+ Đặt lịch nhắc", "+ Add reminder")}
              </button>
            </div>
            <p className="text-[11px] text-muted">
              {t("Lịch đã chọn:", "Schedule:")}{" "}
              <strong className="text-rose-deep">{buildScheduleLabel()}</strong>
            </p>
          </form>

          {overlay.reminders.length === 0 ? (
            <p className="text-[12px] text-muted">{t("Chưa có lịch nhắc nào.", "No reminders yet.")}</p>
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
                      {serverText(rem.title)}
                    </p>
                    <p className="text-[11px] text-muted">{serverText(rem.schedule)}</p>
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
                      {rem.enabled ? t("Bật", "On") : t("Tắt", "Off")}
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
                      {t("Xóa", "Delete")}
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
              {t("Kế hoạch trả góp đã ghi nhận (mô phỏng)", "Recorded installment plans (simulated)")}
            </h2>
            <ul className="flex flex-col gap-2">
              {overlay.installments.map((ins) => (
                <li
                  key={ins.id}
                  className="rounded-[12px] bg-canvas p-3 text-[12px]"
                >
                  <p className="font-semibold text-ink">{serverText(ins.title)}</p>
                  <p className="text-muted">
                    {formatVND(ins.monthlyPayment)}/{t("tháng", "mo")} × {ins.months} {t("tháng", "months")}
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
            ? t("Xác nhận xóa nhắc nhở?", "Delete this reminder?")
            : confirmActionState?.kind === "reset_all"
              ? t("Xác nhận đặt lại dữ liệu?", "Reset all data?")
              : confirmActionState?.kind === "complete_goal"
                ? t("Xác nhận đập heo đất?", "Break this piggy bank?")
                : confirmActionState?.kind === "withdraw_goal"
                  ? t("Xác nhận rút tiền về ví?", "Withdraw to wallet?")
                  : confirmActionState?.kind === "delete_goal"
                    ? t("Xác nhận xóa mục tiêu?", "Delete this goal?")
                    : t("Xác nhận thay đổi mục tiêu?", "Save goal changes?")
        }
        description={
          confirmActionState?.kind === "delete_reminder"
            ? t(`Bạn có chắc muốn xóa lịch nhắc "${confirmActionState.title}"?`, `Delete the reminder "${confirmActionState.title}"?`)
            : confirmActionState?.kind === "reset_all"
              ? t("Toàn bộ giao dịch tự ghi, heo đất tạo thêm và chuyển khoản mô phỏng sẽ trở về trạng thái ban đầu.", "All recorded transactions, extra piggy banks and simulated transfers go back to the original state.")
              : confirmActionState?.kind === "complete_goal"
                ? t(`Đập heo "${confirmActionState.name}" và chuyển toàn bộ ${formatVND(confirmActionState.savedAmount)} về số dư ví khả dụng? Sau khi hoàn thành bạn có thể xóa mục tiêu này.`, `Break "${confirmActionState.name}" and move all ${formatVND(confirmActionState.savedAmount)} to your wallet? You can delete the goal afterwards.`)
                : confirmActionState?.kind === "withdraw_goal"
                  ? t(`Rút ${formatVND(confirmActionState.amount)} từ heo đất "${confirmActionState.name}" về số dư ví khả dụng?`, `Withdraw ${formatVND(confirmActionState.amount)} from "${confirmActionState.name}" to your available wallet?`)
                  : confirmActionState?.kind === "delete_goal"
                    ? t(`Xóa mục tiêu "${confirmActionState.name}" khỏi danh sách heo đất?`, `Remove the goal "${confirmActionState.name}" from your piggy banks?`)
                    : confirmActionState
                      ? t(`Cập nhật mục tiêu "${confirmActionState.name}" thành ${formatVND(confirmActionState.amount)}?`, `Change "${confirmActionState.name}" to ${formatVND(confirmActionState.amount)}?`)
                      : ""
        }
        confirmLabel={
          confirmActionState?.kind === "save_goal"
            ? t("Lưu thay đổi", "Save changes")
            : confirmActionState?.kind === "complete_goal"
              ? t("Đập heo", "Break piggy")
              : confirmActionState?.kind === "withdraw_goal"
                ? t("Rút tiền", "Withdraw")
                : confirmActionState?.kind === "delete_goal"
                  ? t("Xóa mục tiêu", "Delete goal")
                  : t("Xác nhận", "Confirm")
        }
        tone={
          confirmActionState?.kind === "save_goal" ||
          confirmActionState?.kind === "complete_goal" ||
          confirmActionState?.kind === "withdraw_goal"
            ? "primary"
            : "danger"
        }
        onConfirm={() => void executeConfirm()}
        onCancel={() => setConfirmActionState(null)}
      />

      {pinMode && pendingTopup ? (
        <PinPad
          mode={pinMode}
          summary={
            pendingTopup.kind === "withdraw"
              ? t(`Đập heo "${pendingTopup.name}": rút ${formatVND(pendingTopup.amount)} về ví`, `Break "${pendingTopup.name}": move ${formatVND(pendingTopup.amount)} to the wallet`)
              : pendingTopup.kind === "partial_withdraw"
                ? t(`Rút ${formatVND(pendingTopup.amount)} từ "${pendingTopup.name}" về ví`, `Withdraw ${formatVND(pendingTopup.amount)} from "${pendingTopup.name}" to the wallet`)
                : t(`Nạp ${formatVND(pendingTopup.amount)} vào "${pendingTopup.name}"`, `Add ${formatVND(pendingTopup.amount)} to "${pendingTopup.name}"`)
          }
          busy={pinBusy}
          error={pinError}
          onSubmit={(pin) => void handleConfirmPin(pin)}
          onCancel={closePin}
        />
      ) : null}
    </div>
  );
}
