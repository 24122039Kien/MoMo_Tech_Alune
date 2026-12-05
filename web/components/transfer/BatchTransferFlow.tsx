"use client";

import { useCallback, useEffect, useState } from "react";

import { PinPad } from "@/components/PinPad";
import { Badge, ErrorNote } from "@/components/ui";
import {
  computeBatchTotal,
  draftsToEditableItems,
  validateBatchItems,
  type EditableBatchItem,
} from "@/features/transfer/batchLogic";
import { recordTransfer } from "@/lib/actions";
import {
  ApiError,
  cancelAction,
  confirmAction,
  createTransferBatch,
  getPinStatus,
  setPin,
  type PendingAction,
  type TransferRequest,
  type VoiceBatchDraft,
} from "@/lib/api";
import { formatVND } from "@/lib/format";
import { t } from "@/lib/i18n";
import { serverText } from "@/lib/serverText";

const PIN_ERRORS = new Set(["wrong_pin", "pin_locked", "pin_format", "pin_too_easy", "pin_not_set"]);

interface ActionStepState {
  action: PendingAction;
  request: TransferRequest;
  status: "pending" | "scanning" | "confirmed" | "blocked" | "error";
  message?: string;
  reasonC: string;
  codeC: string;
  countdown: number;
}

interface Props {
  userId: string;
  batch: VoiceBatchDraft;
  availableBalance: number | null;
  onCompletedAny: () => void;
  onClose: () => void;
}

/**
 * Multi-recipient transfer flow for 2–5 recipients from a single voice utterance (T3 ↔ W3):
 * 1. Review & edit each recipient, then call POST /api/actions/batch.
 * 2. Enter PIN once (kept only in page memory state, cleared immediately when done — never stored in localStorage).
 * 3. Confirm each recipient with the simulated fingerprint button -> call POST /api/actions/{id}/confirm individually.
 */
export function BatchTransferFlow({
  userId,
  batch,
  availableBalance,
  onCompletedAny,
  onClose,
}: Props) {
  const [items, setItems] = useState<EditableBatchItem[]>(() =>
    draftsToEditableItems(batch.transfers),
  );
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [steps, setSteps] = useState<ActionStepState[] | null>(null);

  // PIN is kept only in temporary page memory for this confirmation batch, cleared immediately on completion/close
  const [sessionPin, setSessionPin] = useState<string | null>(null);
  const [pinMode, setPinMode] = useState<"set" | "verify" | null>(null);
  const [pinBusy, setPinBusy] = useState(false);
  const [pinError, setPinError] = useState<string | null>(null);
  const [queuedActionId, setQueuedActionId] = useState<string | null>(null);

  // Countdown timer for level-C transfers in the batch
  useEffect(() => {
    if (!steps || !steps.some((s) => s.status === "pending" && s.countdown > 0)) return;
    const timer = setTimeout(() => {
      setSteps((prev) =>
        prev
          ? prev.map((s) =>
              s.countdown > 0 ? { ...s, countdown: s.countdown - 1 } : s,
            )
          : null,
      );
    }, 1000);
    return () => clearTimeout(timer);
  }, [steps]);

  const closePin = useCallback(() => {
    setPinMode(null);
    setPinError(null);
    setQueuedActionId(null);
  }, []);

  function updateItem(id: string, patch: Partial<EditableBatchItem>) {
    setItems((prev) => prev.map((it) => (it.id === id ? { ...it, ...patch } : it)));
  }

  function removeItem(id: string) {
    setItems((prev) => prev.filter((it) => it.id !== id));
  }

  async function handleCreateBatch() {
    const check = validateBatchItems(items, availableBalance);
    if (!check.ok) {
      setError(check.error);
      return;
    }
    setError(null);
    setCreating(true);
    try {
      const actions = await createTransferBatch(userId, check.requests);
      const nextSteps: ActionStepState[] = actions.map((action, i) => {
        const req = check.requests[i] ?? {
          recipient_name: action.recipient ?? "",
          recipient_account: "",
          amount: action.amount,
          note: null,
        };
        const waitMs = action.confirm_after ? Date.parse(action.confirm_after) - Date.now() : 0;
        const isBlocked = action.level === "D" || action.status === "blocked";
        return {
          action,
          request: req,
          status: isBlocked ? "blocked" : "pending",
          message: isBlocked
            ? t("Bị chặn bởi Scam Guard / chính sách an toàn.", "Blocked by Scam Guard / safety policy.")
            : undefined,
          reasonC: "",
          codeC: "",
          countdown: action.level === "C" ? Math.max(0, Math.ceil(waitMs / 1000)) : 0,
        };
      });
      setSteps(nextSteps);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : t("Không tạo được lượt chuyển tiền.", "Could not create batch transfer."),
      );
    } finally {
      setCreating(false);
    }
  }

  async function executeFingerprintConfirm(actionId: string, pinToUse: string) {
    const target = steps?.find((s) => s.action.action_id === actionId);
    if (!target || target.status !== "pending") return;

    // Simulated fingerprint scan effect (~550ms) before sending PIN confirmation to the server
    setSteps((prev) =>
      prev
        ? prev.map((s) =>
            s.action.action_id === actionId ? { ...s, status: "scanning", message: undefined } : s,
          )
        : null,
    );
    await new Promise((r) => setTimeout(r, 550));

    try {
      const res = await confirmAction(userId, actionId, {
        pin: pinToUse,
        reason_vi: target.action.level === "C" ? target.reasonC.trim() : undefined,
        confirm_code: target.action.level === "C" ? target.codeC.trim() : undefined,
      });
      recordTransfer(userId, {
        recipientName: target.request.recipient_name ?? target.action.recipient ?? "",
        recipientAccount: target.request.recipient_account ?? "",
        amount: target.action.amount,
        note: target.request.note ?? "",
        level: target.action.level === "C" ? "C" : "B",
      });
      setSteps((prev) => {
        if (!prev) return null;
        const next = prev.map((s) =>
          s.action.action_id === actionId
            ? {
                ...s,
                status: "confirmed" as const,
                message:
                  serverText(res.message_vi) || t("Đã chuyển thành công.", "Transfer completed."),
              }
            : s,
        );
        if (!next.some((s) => s.status === "pending" || s.status === "scanning")) {
          setSessionPin(null);
        }
        return next;
      });
      onCompletedAny();
    } catch (err) {
      const code = err instanceof ApiError ? err.code : undefined;
      const msg = err instanceof Error ? err.message : t("Không xác nhận được giao dịch.", "Could not confirm transfer.");
      if (code && PIN_ERRORS.has(code)) {
        // Wrong PIN -> clear temporary PIN and prompt again
        setSessionPin(null);
        setSteps((prev) =>
          prev
            ? prev.map((s) =>
                s.action.action_id === actionId ? { ...s, status: "pending" } : s,
              )
            : null,
        );
        setQueuedActionId(actionId);
        setPinError(msg);
        setPinMode("verify");
      } else {
        setSteps((prev) => {
          if (!prev) return null;
          const next = prev.map((s) =>
            s.action.action_id === actionId ? { ...s, status: "error" as const, message: msg } : s,
          );
          if (!next.some((s) => s.status === "pending" || s.status === "scanning")) {
            setSessionPin(null);
          }
          return next;
        });
      }
    }
  }

  async function handleFingerprintTap(actionId: string) {
    if (!steps) return;
    const target = steps.find((s) => s.action.action_id === actionId);
    if (!target || target.status !== "pending") return;

    if (target.action.level === "C") {
      if (target.countdown > 0) return;
      if (!target.reasonC.trim() || target.codeC.trim() !== (target.action.confirm_code ?? "")) {
        return;
      }
    }

    if (sessionPin) {
      await executeFingerprintConfirm(actionId, sessionPin);
      return;
    }

    setError(null);
    try {
      const status = await getPinStatus(userId);
      setQueuedActionId(actionId);
      setPinError(null);
      setPinMode(status.pin_set ? "verify" : "set");
    } catch (err) {
      setError(err instanceof Error ? err.message : t("Không kiểm tra được PIN.", "Could not check PIN."));
    }
  }

  async function handlePinSubmit(pin: string) {
    setPinBusy(true);
    setPinError(null);
    try {
      if (pinMode === "set") {
        await setPin(userId, pin);
      }
      setSessionPin(pin);
      const nextAction = queuedActionId;
      setPinMode(null);
      setQueuedActionId(null);
      if (nextAction) {
        await executeFingerprintConfirm(nextAction, pin);
      }
    } catch (err) {
      setPinError(err instanceof Error ? err.message : t("PIN chưa hợp lệ.", "Invalid PIN."));
    } finally {
      setPinBusy(false);
    }
  }

  function handleCancelAll() {
    setSessionPin(null);
    if (steps) {
      steps
        .filter((s) => s.status === "pending")
        .forEach((s) => {
          cancelAction(userId, s.action.action_id).catch(() => undefined);
        });
    }
    onClose();
  }

  const totalDraft = computeBatchTotal(items);
  const confirmedCount = steps ? steps.filter((s) => s.status === "confirmed").length : 0;
  const pendingCount = steps ? steps.filter((s) => s.status === "pending").length : 0;

  return (
    <section className="mb-4 rounded-[20px] border border-rose/35 bg-white p-4 shadow-sm">
      <div className="mb-3 flex items-start justify-between gap-2">
        <div>
          <p className="text-[15px] font-bold text-ink">
            {t(`Chuyển tiền cho nhiều người (${steps ? steps.length : items.length})`, `Multi-recipient transfer (${steps ? steps.length : items.length})`)}
          </p>
          <p className="text-[11.5px] text-muted">
            {steps
              ? t(
                  "Mỗi người nhận là một giao dịch độc lập — xác nhận riêng từng người bằng vân tay mô phỏng.",
                  "Each recipient is an independent transaction — confirm each one with simulated fingerprint.",
                )
              : t(
                  "Kiểm tra và chỉnh sửa thông tin từng người trước khi tạo lệnh.",
                  "Review and edit each recipient before creating the batch.",
                )}
          </p>
        </div>
        <button
          type="button"
          onClick={handleCancelAll}
          className="shrink-0 rounded-full bg-canvas px-3 py-1 text-[11px] font-semibold text-muted"
        >
          {t("Đóng", "Close")}
        </button>
      </div>

      {error ? (
        <div className="mb-3">
          <ErrorNote message={error} />
        </div>
      ) : null}

      {/* Step 1: Edit recipient list before creating the batch */}
      {!steps ? (
        <div className="flex flex-col gap-3">
          {items.map((item, idx) => (
            <div
              key={item.id}
              className="rounded-[14px] border border-hairline bg-canvas p-3 text-[12px]"
            >
              <div className="mb-2 flex items-center justify-between gap-2">
                <span className="font-bold text-ink">
                  {t(`Người nhận #${idx + 1}`, `Recipient #${idx + 1}`)}
                </span>
                <div className="flex items-center gap-2">
                  {item.knownContact ? (
                    <Badge tone="success">{t("Danh bạ quen", "Known contact")}</Badge>
                  ) : (
                    <Badge tone="warning">{t("Người mới", "New recipient")}</Badge>
                  )}
                  {items.length > 2 ? (
                    <button
                      type="button"
                      onClick={() => removeItem(item.id)}
                      className="text-[11px] font-semibold text-danger"
                    >
                      {t("Bỏ", "Remove")}
                    </button>
                  ) : null}
                </div>
              </div>

              {item.candidates.length > 0 ? (
                <div className="mb-2 flex flex-wrap gap-1.5">
                  {item.candidates.map((c) => (
                    <button
                      key={c.account}
                      type="button"
                      onClick={() =>
                        updateItem(item.id, {
                          recipientName: c.name,
                          recipientAccount: c.account,
                          knownContact: true,
                          candidates: [],
                        })
                      }
                      className="rounded-full border border-rose/40 bg-white px-2.5 py-1 text-[11px] font-semibold text-rose-deep"
                    >
                      {c.name} · {c.account}
                    </button>
                  ))}
                </div>
              ) : null}

              <div className="grid grid-cols-2 gap-2">
                <input
                  type="text"
                  value={item.recipientName}
                  onChange={(e) => updateItem(item.id, { recipientName: e.target.value })}
                  placeholder={t("Tên người nhận", "Recipient name")}
                  className="h-9 rounded-[10px] border border-hairline-strong bg-white px-2.5 text-[12px] text-ink outline-none focus:border-rose"
                />
                <input
                  type="text"
                  value={item.recipientAccount}
                  onChange={(e) => updateItem(item.id, { recipientAccount: e.target.value })}
                  placeholder={t("Số tài khoản", "Account number")}
                  className="h-9 rounded-[10px] border border-hairline-strong bg-white px-2.5 text-[12px] text-ink outline-none focus:border-rose"
                />
                <input
                  type="number"
                  min={1000}
                  value={item.amount}
                  onChange={(e) => updateItem(item.id, { amount: e.target.value })}
                  placeholder={t("Số tiền (VND)", "Amount (VND)")}
                  className="h-9 rounded-[10px] border border-hairline-strong bg-white px-2.5 text-[12px] text-ink outline-none focus:border-rose"
                />
                <input
                  type="text"
                  value={item.note}
                  onChange={(e) => updateItem(item.id, { note: e.target.value })}
                  placeholder={t("Nội dung (tùy chọn)", "Note (optional)")}
                  className="h-9 rounded-[10px] border border-hairline-strong bg-white px-2.5 text-[12px] text-ink outline-none focus:border-rose"
                />
              </div>
            </div>
          ))}

          <div className="flex items-center justify-between rounded-[12px] bg-blush-50 px-3 py-2 text-[12px]">
            <span className="text-muted">{t("Tổng số tiền lượt này:", "Total for this batch:")}</span>
            <strong className="text-[14px] text-ink tabular-nums">{formatVND(totalDraft)}</strong>
          </div>

          <button
            type="button"
            disabled={creating}
            onClick={() => void handleCreateBatch()}
            className="inline-flex h-11 w-full items-center justify-center rounded-full bg-rose text-[13.5px] font-semibold text-white disabled:opacity-60"
          >
            {creating
              ? t("Đang kiểm tra an toàn...", "Checking safety...")
              : t(`Kiểm tra & Tạo lệnh cho ${items.length} người`, `Check & Create ${items.length} transfers`)}
          </button>
        </div>
      ) : (
        /* Step 2: Confirm each recipient individually with simulated fingerprint */
        <div className="flex flex-col gap-3">
          <div className="flex items-center justify-between rounded-[12px] bg-canvas px-3 py-2 text-[11.5px]">
            <span className="text-muted">
              {t("Tiến độ xác nhận:", "Confirmation progress:")}{" "}
              <strong className="text-ink">
                {confirmedCount}/{steps.length}
              </strong>
            </span>
            <span className="text-[11px] font-semibold text-rose-deep">
              {sessionPin
                ? t("✓ PIN đã sẵn sàng cho lượt này", "✓ PIN ready for this batch")
                : t("Chạm vân tay để nhập PIN 1 lần", "Tap fingerprint to enter PIN once")}
            </span>
          </div>

          {steps.map((s, idx) => {
            const isC = s.action.level === "C";
            const expectedCode = s.action.confirm_code ?? "";
            const cReady =
              !isC ||
              (s.countdown === 0 &&
                Boolean(s.reasonC.trim()) &&
                s.codeC.trim() === expectedCode);

            return (
              <div
                key={s.action.action_id}
                className={`rounded-[14px] border p-3.5 text-[12px] ${
                  s.status === "confirmed"
                    ? "border-success/35 bg-success-soft/40"
                    : s.status === "blocked" || s.status === "error"
                      ? "border-danger/35 bg-danger-bg"
                      : "border-hairline bg-canvas"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <p className="font-bold text-ink">
                      #{idx + 1} · {s.request.recipient_name || s.action.recipient}
                    </p>
                    <p className="text-[11px] text-muted">
                      {s.request.recipient_account}
                      {s.request.note ? ` · ${s.request.note}` : ""}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="text-[14px] font-bold text-ink tabular-nums">
                      {formatVND(s.action.amount)}
                    </p>
                    <Badge
                      tone={
                        s.status === "confirmed"
                          ? "success"
                          : s.status === "blocked" || s.status === "error"
                            ? "rose"
                            : isC
                              ? "warning"
                              : "neutral"
                      }
                    >
                      {s.status === "confirmed"
                        ? t("Đã chuyển", "Sent")
                        : s.status === "blocked"
                          ? t("Bị chặn", "Blocked")
                          : s.status === "error"
                            ? t("Thất bại", "Failed")
                            : isC
                              ? t("Xác nhận kỹ", "Extra check")
                              : t("Chờ xác nhận", "Pending")}
                    </Badge>
                  </div>
                </div>

                {s.status === "pending" && isC ? (
                  <div className="mt-2.5 flex flex-col gap-2 rounded-[10px] border border-warning/30 bg-warning-soft/50 p-2.5 text-[11.5px]">
                    <p className="font-semibold text-ink">
                      ⚠️ {t("Người nhận mới / khoản lớn — cần xác nhận bổ sung:", "New recipient / larger amount — extra check:")}
                    </p>
                    <input
                      type="text"
                      value={s.reasonC}
                      onChange={(e) =>
                        setSteps((prev) =>
                          prev
                            ? prev.map((it) =>
                                it.action.action_id === s.action.action_id
                                  ? { ...it, reasonC: e.target.value }
                                  : it,
                              )
                            : null,
                        )
                      }
                      placeholder={t("Lý do chuyển tiền (bắt buộc)", "Reason for transfer (required)")}
                      className="h-9 rounded-[8px] border border-hairline-strong bg-white px-2.5 text-[12px] text-ink outline-none focus:border-rose"
                    />
                    <div className="flex items-center gap-2">
                      <span className="shrink-0 text-muted">
                        {t("Nhập mã", "Enter code")}{" "}
                        <strong className="font-mono text-rose-deep">{expectedCode}</strong>:
                      </span>
                      <input
                        type="text"
                        value={s.codeC}
                        onChange={(e) =>
                          setSteps((prev) =>
                            prev
                              ? prev.map((it) =>
                                  it.action.action_id === s.action.action_id
                                    ? { ...it, codeC: e.target.value }
                                    : it,
                                )
                              : null,
                          )
                        }
                        placeholder={expectedCode}
                        className="h-8 min-w-0 flex-1 rounded-[8px] border border-hairline-strong bg-white px-2 font-mono text-[12px] text-ink outline-none focus:border-rose"
                      />
                    </div>
                  </div>
                ) : null}

                {s.message ? (
                  <p
                    className={`mt-2 text-[11.5px] font-medium ${
                      s.status === "confirmed" ? "text-success" : "text-danger"
                    }`}
                  >
                    {s.status === "confirmed" ? "✓ " : "⚠️ "}
                    {s.message}
                  </p>
                ) : null}

                {s.status === "pending" || s.status === "scanning" ? (
                  <button
                    type="button"
                    disabled={s.status === "scanning" || !cReady}
                    onClick={() => void handleFingerprintTap(s.action.action_id)}
                    className="mt-2.5 flex h-10 w-full items-center justify-center gap-2 rounded-full bg-rose px-4 text-[12.5px] font-semibold text-white transition-transform active:scale-[0.98] disabled:opacity-50"
                  >
                    <span aria-hidden className="text-[16px]">
                      {s.status === "scanning" ? "⏳" : "👆"}
                    </span>
                    <span>
                      {s.status === "scanning"
                        ? t("Đang xác thực vân tay mô phỏng...", "Verifying simulated fingerprint...")
                        : s.countdown > 0
                          ? t(`Chờ ${s.countdown} giây để xác nhận`, `Wait ${s.countdown}s to confirm`)
                          : t(
                              `Chạm vân tay xác nhận chuyển ${formatVND(s.action.amount)}`,
                              `Tap fingerprint to confirm ${formatVND(s.action.amount)}`,
                            )}
                    </span>
                  </button>
                ) : null}
              </div>
            );
          })}

          <p className="text-[10.5px] text-muted">
            {t(
              "Lưu ý: Bước vân tay trên web là mô phỏng; máy chủ xác thực bằng mã PIN bạn đã nhập (chỉ giữ tạm trong bộ nhớ và xóa ngay sau lượt này).",
              "Note: Fingerprint on web is simulated; the server verifies using your PIN (kept only in memory and cleared right after this batch).",
            )}
          </p>

          {pendingCount === 0 ? (
            <button
              type="button"
              onClick={handleCancelAll}
              className="h-10 w-full rounded-full border border-hairline-strong bg-white text-[13px] font-semibold text-ink"
            >
              {t("Hoàn tất & Quay lại chuyển tiền", "Done & Back to transfers")}
            </button>
          ) : null}
        </div>
      )}

      {pinMode ? (
        <PinPad
          mode={pinMode}
          summary={t(
            `Xác thực PIN 1 lần cho lượt chuyển ${steps?.length ?? items.length} người`,
            `Enter PIN once for this ${steps?.length ?? items.length}-recipient batch`,
          )}
          busy={pinBusy}
          error={pinError}
          onSubmit={(pin) => void handlePinSubmit(pin)}
          onCancel={closePin}
        />
      ) : null}
    </section>
  );
}
