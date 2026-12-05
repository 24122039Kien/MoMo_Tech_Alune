"use client";

import { useEffect, useState } from "react";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import {
  checkDueReminders,
  clearNotifications,
  loadOverlay,
  markAllNotificationsRead,
  markNotificationRead,
  NOTIFY_EVENT,
  type AppNotification,
} from "@/lib/actions";
import { formatTimeInTimezone } from "@/lib/format";
import { usePersona } from "@/lib/session";
import {
  DEFAULT_APP_SETTINGS,
  loadAppSettings,
  SETTINGS_EVENT,
} from "@/lib/settings";

import { t } from "@/lib/i18n";
function maskAmounts(text: string): string {
  return text.replace(/[\d.,]+\s?(?:đ|VND|\$|€)/gi, "••••••");
}

function formatTime(iso: string): string {
  return formatTimeInTimezone(iso);
}

/**
 * Notification bell button 🔔: pulses and shows a red badge when there are unread notifications;
 * clicking opens the notification list and lets you inspect each item.
 */
export function NotificationBell() {
  const session = usePersona();
  const userId = session.status === "ready" ? session.persona.user_id : null;
  const [tick, setTick] = useState(0);
  const [open, setOpen] = useState(false);
  const [selected, setSelected] = useState<AppNotification | null>(null);
  const [confirmClear, setConfirmClear] = useState(false);

  useEffect(() => {
    const onNotify = () => setTick((t) => t + 1);
    window.addEventListener(NOTIFY_EVENT, onNotify);
    window.addEventListener(SETTINGS_EVENT, onNotify);
    window.addEventListener("storage", onNotify);
    return () => {
      window.removeEventListener(NOTIFY_EVENT, onNotify);
      window.removeEventListener(SETTINGS_EVENT, onNotify);
      window.removeEventListener("storage", onNotify);
    };
  }, []);

  void tick;
  const appSettings = userId ? loadAppSettings(userId) : DEFAULT_APP_SETTINGS;
  const hideAmt = appSettings.display.hideAmountInNotifications;
  const isEn = appSettings.general.language === "en";
  const showText = (s: string) => (hideAmt ? maskAmounts(s) : s);
  const rawNotifications = userId ? loadOverlay(userId).notifications : [];
  const notifications = rawNotifications.filter((n) => {
    const hay = `${n.title} ${n.detail}`.toLowerCase();
    if (!appSettings.notifications.billDue && (hay.includes("hóa đơn") || hay.includes("bill"))) return false;
    if (!appSettings.notifications.goalReminder && (hay.includes("heo đất") || hay.includes("mục tiêu") || hay.includes("nhắc") || hay.includes("piggy") || hay.includes("reminder"))) return false;
    if (!appSettings.notifications.budgetExceeded && (hay.includes("ngân sách") || hay.includes("budget"))) return false;
    if (!appSettings.notifications.anomalyAlert && (hay.includes("bất thường") || hay.includes("unusual"))) return false;
    if (!appSettings.notifications.newTransaction && (hay.includes("chuyển") || hay.includes("giao dịch") || hay.includes("chi tiêu") || hay.includes("sent") || hay.includes("expense") || hay.includes("transaction"))) return false;
    return true;
  });
  const unreadCount = notifications.filter((n) => !n.read).length;

  function handleOpenItem(item: AppNotification) {
    setSelected(item);
    if (userId && !item.read) {
      markNotificationRead(userId, item.id);
    }
  }

  return (
    <>
      <button
        type="button"
        aria-label={`${t("Thông báo", "Notifications")}${unreadCount > 0 ? ` (${unreadCount} ${t("chưa đọc", "unread")})` : ""}`}
        onClick={() => setOpen(true)}
        className="relative flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-hairline bg-white text-ink shadow-sm transition-transform active:scale-95"
      >
        {/* Pulsing ring animation when there are unread notifications */}
        {unreadCount > 0 ? (
          <span
            aria-hidden="true"
            className="absolute inset-0 rounded-full border-2 border-rose opacity-75 motion-safe:animate-ping"
          />
        ) : null}

        <svg
          className={`h-5 w-5 ${
            unreadCount > 0 ? "text-rose-deep" : "text-ink/80"
          }`}
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.1"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" />
          <path d="M13.73 21a2 2 0 0 1-3.46 0" />
        </svg>

        {unreadCount > 0 ? (
          <span className="absolute -right-0.5 -top-0.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-danger px-1 text-[10px] font-bold text-white shadow">
            {unreadCount > 9 ? "9+" : unreadCount}
          </span>
        ) : null}
      </button>

      {/* Notification list & detail drawer */}
      {open ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={t("Trung tâm thông báo", "Notification center")}
          className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 md:items-center md:p-6"
          onClick={() => {
            setOpen(false);
            setSelected(null);
          }}
        >
          <div
            className="flex max-h-[80dvh] w-full max-w-[430px] flex-col rounded-t-[28px] md:max-w-[520px] md:rounded-[28px] bg-white p-5 shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-3 flex items-center justify-between gap-2">
              <div>
                <h2 className="font-display text-[18px] font-bold text-ink">
                  🔔 {isEn ? "Notifications" : "Thông báo"}
                </h2>
                <p className="text-[11px] text-muted">
                  {isEn ? "Active hours" : "Khung giờ nhận"}: {appSettings.notifications.quietStart}–{appSettings.notifications.quietEnd}
                  {hideAmt ? (isEn ? " · Amounts hidden" : " · Đang ẩn số tiền") : ""}
                </p>
              </div>
              <button
                type="button"
                onClick={() => {
                  setOpen(false);
                  setSelected(null);
                }}
                className="rounded-full bg-canvas px-3 py-1.5 text-[12px] font-semibold text-muted"
              >
                {isEn ? "Close" : "Đóng"}
              </button>
            </div>

            {selected ? (
              <div className="flex flex-col gap-3">
                <button
                  type="button"
                  onClick={() => setSelected(null)}
                  className="self-start text-[12px] font-semibold text-rose-deep"
                >
                  {t("← Quay lại danh sách", "← Back to list")}
                </button>
                <div className="rounded-[18px] border border-hairline bg-canvas p-4">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-medium text-muted">
                      {t("Lúc", "At")} {formatTime(selected.createdAt)}
                    </span>
                    <span className="rounded-full bg-white px-2.5 py-0.5 text-[10px] font-semibold text-rose-deep border border-hairline">
                      {t("Chi tiết thông báo", "Notification details")}
                    </span>
                  </div>
                  <p className="mt-2 text-[15px] font-bold text-ink">
                    {showText(selected.title)}
                  </p>
                  <p className="mt-2 text-[13px] leading-relaxed text-body">
                    {showText(selected.detail)}
                  </p>
                </div>
              </div>
            ) : (
              <>
                {notifications.length > 0 ? (
                  <div className="mb-3 flex items-center justify-between text-[12px]">
                    <button
                      type="button"
                      onClick={() => userId && markAllNotificationsRead(userId)}
                      className="font-semibold text-rose-deep"
                    >
                      {t("Đánh dấu đã đọc hết", "Mark all as read")}
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmClear(true)}
                      className="font-semibold text-danger"
                    >
                      {t("Xóa tất cả", "Clear all")}
                    </button>
                  </div>
                ) : null}

                <div className="flex-1 overflow-y-auto">
                  {notifications.length === 0 ? (
                    <p className="rounded-[16px] border border-hairline bg-canvas p-5 text-center text-[13px] text-muted">
                      {t(
                        "Chưa có thông báo nào. Khi bạn chi tiêu, chuyển tiền, nạp heo đất hoặc đến giờ nhắc nhở, thông báo sẽ hiện tại đây.",
                        "No notifications yet. Spending, transfers, piggy bank deposits and reminders will show up here.",
                      )}
                    </p>
                  ) : (
                    <ul className="flex flex-col gap-2">
                      {notifications.map((n) => (
                        <li key={n.id}>
                          <button
                            type="button"
                            onClick={() => handleOpenItem(n)}
                            className={`flex w-full items-start gap-2.5 rounded-[14px] border p-3 text-left transition-colors ${
                              n.read
                                ? "border-hairline bg-white"
                                : "border-rose/30 bg-blush-50/70"
                            }`}
                          >
                            <span
                              className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${
                                n.read ? "bg-hairline-strong" : "bg-danger"
                              }`}
                            />
                            <div className="min-w-0 flex-1">
                              <div className="flex items-baseline justify-between gap-2">
                                <p className="truncate text-[13px] font-semibold text-ink">
                                  {showText(n.title)}
                                </p>
                                <span className="shrink-0 text-[10px] text-muted">
                                  {formatTime(n.createdAt)}
                                </span>
                              </div>
                              <p className="mt-0.5 line-clamp-2 text-[12px] text-muted">
                                {showText(n.detail)}
                              </p>
                            </div>
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      ) : null}

      <ConfirmDialog
        open={confirmClear}
        title={t("Xóa tất cả thông báo?", "Clear all notifications?")}
        description={t("Toàn bộ lịch sử thông báo hiện tại sẽ bị xóa khỏi trung tâm thông báo.", "All current notifications will be removed.")}
        confirmLabel={t("Xóa tất cả", "Clear all")}
        tone="danger"
        onConfirm={() => {
          if (userId) clearNotifications(userId);
          setConfirmClear(false);
        }}
        onCancel={() => setConfirmClear(false)}
      />
    </>
  );
}

/**
 * Background watcher mounted in AppLayout:
 * - Checks due reminders every 5 seconds at exact HH:mm → triggers a notification.
 * - Shows a floating toast banner at the top of the screen on each new notification (spending or due reminder).
 */
export function NotificationWatcher() {
  const session = usePersona();
  const userId = session.status === "ready" ? session.persona.user_id : null;
  const [toast, setToast] = useState<AppNotification | null>(null);
  const [detailOpen, setDetailOpen] = useState(false);

  useEffect(() => {
    if (!userId) return;
    // Check immediately on mount and every 5 seconds
    checkDueReminders(userId);
    const interval = setInterval(() => {
      checkDueReminders(userId);
    }, 5000);
    return () => clearInterval(interval);
  }, [userId]);

  useEffect(() => {
    const handler = (e: Event) => {
      const custom = e as CustomEvent<AppNotification | null>;
      if (custom.detail) {
        setToast(custom.detail);
        setDetailOpen(false);
      }
    };
    window.addEventListener(NOTIFY_EVENT, handler);
    return () => window.removeEventListener(NOTIFY_EVENT, handler);
  }, []);

  useEffect(() => {
    if (!toast || detailOpen) return;
    const timer = setTimeout(() => setToast(null), 6000);
    return () => clearTimeout(timer);
  }, [toast, detailOpen]);

  if (!toast) return null;

  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed left-1/2 top-4 z-40 w-[calc(100%-2rem)] max-w-[398px] -translate-x-1/2 rounded-[18px] border border-rose/40 bg-white p-3.5 shadow-xl"
    >
      <div className="flex items-start justify-between gap-2">
        <button
          type="button"
          onClick={() => {
            setDetailOpen((v) => !v);
            if (userId) markNotificationRead(userId, toast.id);
          }}
          className="min-w-0 flex-1 text-left"
        >
          <p className="text-[13px] font-bold text-ink">{toast.title}</p>
          <p className="mt-0.5 text-[12px] text-muted">
            {detailOpen ? toast.detail : t("Bấm để xem chi tiết thông báo ›", "Tap to see details ›")}
          </p>
        </button>
        <button
          type="button"
          aria-label={t("Đóng thông báo", "Close notification")}
          onClick={() => setToast(null)}
          className="shrink-0 rounded-full bg-canvas px-2 py-0.5 text-[11px] font-semibold text-muted"
        >
          ✕
        </button>
      </div>
    </div>
  );
}
