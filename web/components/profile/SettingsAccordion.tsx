"use client";

import Link from "next/link";
import { useEffect, useState, type ReactNode } from "react";

import { pushNotification } from "@/lib/actions";
import { deleteChatSession, loadChatSessions } from "@/lib/chatSessions";
import {
  FESTIVE_EVENT,
  FESTIVE_MODE_OPTIONS,
  loadFestiveSettings,
  saveFestiveSettings,
  type FestiveMode,
  type FestiveSettings,
} from "@/lib/festive";
import { formatTimeInTimezone, formatVND } from "@/lib/format";
import { translateExpenseCategory } from "@/lib/i18n";
import {
  EXPENSE_CATEGORY_OPTIONS,
  resetAccountPassword,
} from "@/lib/profile";
import {
  addSupportTicket,
  loadSupportTickets,
  resetAppSettings,
  triggerAppLock,
  type AiAnalysisFrequency,
  type AiPriorityGoal,
  type AiProactivity,
  type AiStyle,
  type AppCurrency,
  type AppLanguage,
  type AppSettings,
  type AppTheme,
  type PrimaryBalanceView,
  type ReportFrequency,
  type SupportTicket,
  type TimezoneOption,
} from "@/lib/settings";
import type { Persona } from "@/lib/types";

import { serverText } from "@/lib/serverText";
interface SettingsAccordionProps {
  persona: Persona;
  settings: AppSettings;
  onChange: (next: AppSettings, toast?: string) => void;
  pinStatusState: "loading" | "ready" | "error";
  pinIsSet: boolean;
  onOpenSetPin: () => void;
  onOpenChangePin: () => void;
  showChangePinForm: boolean;
  pinFormSlot?: ReactNode;
  onRequestResetSession: () => void;
  onLogout: () => void;
}

type GroupKey =
  | "general"
  | "notifications"
  | "security"
  | "ai"
  | "budget"
  | "display"
  | "support";

const FAQ_ITEMS_VI = [
  {
    q: "Alune có tự động chuyển tiền hoặc sửa dữ liệu không?",
    a: "Không. Mọi hành động nhạy cảm đều tuân theo 3 mức bảo vệ: Mức A (tạo mục tiêu/nhắc nhở, hoàn tác 10s), Mức B (xác nhận PIN 6 số), Mức C (cảnh báo lừa đảo + nhập lại câu xác nhận).",
  },
  {
    q: "Nên tiêu tối đa mỗi ngày được tính thế nào?",
    a: "Mặc định lấy 80% × (Ví khả dụng − hóa đơn sắp đến hạn) ÷ ít nhất 14 ngày. Bạn có thể tùy chỉnh theo % tiết kiệm, mức tự đặt hoặc mục tiêu heo đất ngay ở màn hình Ví.",
  },
  {
    q: "Làm sao để cải thiện bậc Sẵn sàng tín dụng (T0 → T3)?",
    a: "Duy trì thu nhập đều, thanh toán hóa đơn đúng hạn, giữ tỷ lệ chi tiêu dưới 80% thu nhập và tích lũy heo đất đều đặn.",
  },
];

const FAQ_ITEMS_EN = [
  {
    q: "Does Alune automatically transfer money or edit data?",
    a: "No. Every action follows 3 protection levels: Level A (10s undo), Level B (6-digit PIN), and Level C (scam guard + typed confirmation).",
  },
  {
    q: "How is the daily spend limit calculated?",
    a: "By default: 80% × (Available balance − upcoming bills) ÷ at least 14 days. You can customize it by savings %, custom cap, or piggy goal right on the Wallet screen.",
  },
  {
    q: "How can I improve my Credit Readiness tier (T0 → T3)?",
    a: "Maintain steady income, pay bills on time, keep spending under 80% of income, and contribute regularly to your piggy bank.",
  },
];

function detectDeviceLabel(): string {
  if (typeof navigator === "undefined") return "Web Browser";
  const ua = navigator.userAgent;
  const browser = ua.includes("Edg")
    ? "Microsoft Edge"
    : ua.includes("Chrome")
      ? "Google Chrome"
      : ua.includes("Safari")
        ? "Safari"
        : ua.includes("Firefox")
          ? "Firefox"
          : "Web Browser";
  const os = ua.includes("Windows")
    ? "Windows"
    : ua.includes("Mac")
      ? "macOS"
      : ua.includes("Android")
        ? "Android"
        : ua.includes("iPhone") || ua.includes("iPad")
          ? "iOS"
          : "Linux";
  return `${browser} · ${os}`;
}

function ToggleRow({
  label,
  hint,
  checked,
  onToggle,
}: {
  label: string;
  hint?: string;
  checked: boolean;
  onToggle: (next: boolean) => void;
}) {
  return (
    <div className="flex items-center justify-between gap-3 py-2">
      <div className="min-w-0">
        <p className="text-[13px] font-medium text-ink">{label}</p>
        {hint ? <p className="text-[11px] leading-snug text-muted">{hint}</p> : null}
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        onClick={() => onToggle(!checked)}
        className={`relative h-6 w-11 shrink-0 rounded-full transition-colors ${
          checked ? "bg-rose" : "bg-hairline-strong"
        }`}
      >
        <span
          className={`absolute top-0.5 left-0.5 h-5 w-5 rounded-full bg-white shadow transition-transform ${
            checked ? "translate-x-5" : "translate-x-0"
          }`}
        />
      </button>
    </div>
  );
}

function ChipRow<T extends string>({
  label,
  options,
  value,
  onSelect,
}: {
  label: string;
  options: { value: T; label: string }[];
  value: T;
  onSelect: (val: T) => void;
}) {
  return (
    <div className="py-2">
      <p className="mb-1.5 text-[12px] font-semibold text-ink">{label}</p>
      <div className="flex flex-wrap gap-1.5">
        {options.map((opt) => (
          <button
            key={opt.value}
            type="button"
            onClick={() => onSelect(opt.value)}
            className={`rounded-full border px-3 py-1 text-[12px] font-medium transition-colors ${
              value === opt.value
                ? "border-rose bg-rose text-white"
                : "border-hairline bg-canvas text-ink hover:border-rose/40"
            }`}
          >
            {opt.label}
          </button>
        ))}
      </div>
    </div>
  );
}

function GroupCard({
  icon,
  title,
  summary,
  badge,
  highlight,
  open,
  onToggle,
  children,
}: {
  icon: string;
  title: string;
  summary: string;
  badge?: string;
  highlight?: boolean;
  open: boolean;
  onToggle: () => void;
  children: ReactNode;
}) {
  return (
    <section
      className={`rounded-[18px] border bg-white shadow-sm transition-colors ${
        highlight ? "border-rose/50 ring-1 ring-rose/15" : "border-hairline"
      }`}
    >
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        className="flex w-full items-center justify-between gap-3 px-4 py-3.5 text-left"
      >
        <div className="flex min-w-0 items-start gap-2.5">
          <span className="mt-0.5 text-[18px]" aria-hidden>
            {icon}
          </span>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-1.5">
              <h2 className="text-[14px] font-bold text-ink">{title}</h2>
              {badge ? (
                <span className="rounded-full bg-rose-tint px-2 py-0.5 text-[10px] font-bold text-rose-deep">
                  {badge}
                </span>
              ) : null}
            </div>
            <p className="mt-0.5 truncate text-[11.5px] text-muted">{summary}</p>
          </div>
        </div>
        <span className="shrink-0 text-[12px] font-semibold text-muted">
          {open ? "▲" : "▼"}
        </span>
      </button>

      {open ? (
        <div className="border-t border-hairline px-4 pb-4 pt-2">{children}</div>
      ) : null}
    </section>
  );
}

export function SettingsAccordion({
  persona,
  settings,
  onChange,
  pinStatusState,
  pinIsSet,
  onOpenSetPin,
  onOpenChangePin,
  showChangePinForm,
  pinFormSlot,
  onRequestResetSession,
  onLogout,
}: SettingsAccordionProps) {
  const en = settings.general.language === "en";
  const [openGroups, setOpenGroups] = useState<Record<GroupKey, boolean>>({
    general: true,
    notifications: false,
    security: false,
    ai: true,
    budget: false,
    display: false,
    support: false,
  });
  const [festive, setFestive] = useState<FestiveSettings>(() => loadFestiveSettings());

  useEffect(() => {
    const sync = () => setFestive(loadFestiveSettings());
    window.addEventListener(FESTIVE_EVENT, sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener(FESTIVE_EVENT, sync);
      window.removeEventListener("storage", sync);
    };
  }, []);

  function updateFestive(patch: Partial<FestiveSettings>) {
    const next: FestiveSettings = { ...festive, ...patch };
    setFestive(next);
    saveFestiveSettings(next);
  }

  // Group 3: inline change password, biometric test, device info, privacy modal
  const [showPwdForm, setShowPwdForm] = useState(false);
  const [newPwd, setNewPwd] = useState("");
  const [confirmPwd, setConfirmPwd] = useState("");
  const [pwdMsg, setPwdMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [biometricOk, setBiometricOk] = useState(false);
  const [showPrivacyModal, setShowPrivacyModal] = useState(false);
  const [devicesSignedOut, setDevicesSignedOut] = useState(false);
  const [currentDevice] = useState(() => detectDeviceLabel());

  // Group 4: chat history count
  const [chatCount, setChatCount] = useState<number>(
    () => loadChatSessions(persona.user_id).length,
  );

  // Group 7: support sub-panels & persisted tickets
  const [supportPanel, setSupportPanel] = useState<
    "help" | "faq" | "feedback" | "bug" | "terms" | "privacy" | null
  >(null);
  const [feedbackText, setFeedbackText] = useState("");
  const [bugText, setBugText] = useState("");
  const [supportNotice, setSupportNotice] = useState<string | null>(null);
  const [tickets, setTickets] = useState<SupportTicket[]>(() =>
    loadSupportTickets(persona.user_id),
  );

  function toggleGroup(key: GroupKey) {
    setOpenGroups((prev) => ({ ...prev, [key]: !prev[key] }));
  }

  function updateGeneral<K extends keyof AppSettings["general"]>(
    key: K,
    val: AppSettings["general"][K],
  ) {
    const nextEn = key === "language" ? val === "en" : en;
    onChange(
      { ...settings, general: { ...settings.general, [key]: val } },
      nextEn ? "General settings saved." : "Đã cập nhật cài đặt chung.",
    );
    if (key === "language" && val !== settings.general.language) {
      // Tự động tải lại trang để toàn bộ màn hình đồng bộ ngôn ngữ mới ngay lập tức
      setTimeout(() => window.location.reload(), 120);
    }
  }

  function updateNotifications<K extends keyof AppSettings["notifications"]>(
    key: K,
    val: AppSettings["notifications"][K],
  ) {
    onChange(
      { ...settings, notifications: { ...settings.notifications, [key]: val } },
      en ? "Notification settings saved." : "Đã cập nhật cài đặt thông báo.",
    );
  }

  function updateSecurity<K extends keyof AppSettings["security"]>(
    key: K,
    val: AppSettings["security"][K],
  ) {
    onChange(
      { ...settings, security: { ...settings.security, [key]: val } },
      en ? "Security settings saved." : "Đã cập nhật cài đặt bảo mật.",
    );
  }

  function updateAi<K extends keyof AppSettings["ai"]>(
    key: K,
    val: AppSettings["ai"][K],
  ) {
    onChange(
      { ...settings, ai: { ...settings.ai, [key]: val } },
      en ? "AI assistant settings saved." : "Đã cập nhật cài đặt trợ lý AI.",
    );
  }

  function updateBudget<K extends keyof AppSettings["budget"]>(
    key: K,
    val: AppSettings["budget"][K],
  ) {
    onChange(
      { ...settings, budget: { ...settings.budget, [key]: val } },
      en ? "Budget settings saved." : "Đã cập nhật cài đặt ngân sách.",
    );
  }

  function updateDisplay<K extends keyof AppSettings["display"]>(
    key: K,
    val: AppSettings["display"][K],
  ) {
    onChange(
      { ...settings, display: { ...settings.display, [key]: val } },
      en ? "Display settings saved." : "Đã cập nhật hiển thị tài chính.",
    );
  }

  async function handleChangePassword() {
    setPwdMsg(null);
    if (newPwd.length < 4) {
      setPwdMsg({
        ok: false,
        text: en
          ? "Password must be at least 4 characters."
          : "Mật khẩu mới cần ít nhất 4 ký tự.",
      });
      return;
    }
    if (newPwd !== confirmPwd) {
      setPwdMsg({
        ok: false,
        text: en
          ? "Confirmation password does not match."
          : "Mật khẩu xác nhận không khớp.",
      });
      return;
    }
    const res = await resetAccountPassword(persona.persona_id, newPwd);
    if (!res.ok) {
      setPwdMsg({ ok: false, text: res.error });
      return;
    }
    setNewPwd("");
    setConfirmPwd("");
    setShowPwdForm(false);
    setPwdMsg({
      ok: true,
      text: en
        ? "Password updated securely (PBKDF2-SHA256)."
        : "Đã đổi mật khẩu thành công (lưu dạng băm an toàn).",
    });
  }

  function handleSendTestNotification() {
    pushNotification(persona.user_id, {
      title: en
        ? "Test Alert · Budget check"
        : "Thông báo thử · Kiểm tra ngân sách",
      detail: en
        ? `Spending alert active (${formatVND(150_000)}). Window: ${settings.notifications.quietStart}–${settings.notifications.quietEnd}.`
        : `Kiểm tra thông báo chi tiêu ${formatVND(150_000)} trong khung giờ ${settings.notifications.quietStart}–${settings.notifications.quietEnd}.`,
      tone: "info",
    });
    onChange(
      settings,
      en
        ? "Test notification sent! Tap the bell icon to view."
        : "Đã gửi thông báo thử! Bấm biểu tượng chuông 🔔 để xem.",
    );
  }

  function handleClearAllChats() {
    const sessions = loadChatSessions(persona.user_id);
    for (const s of sessions) {
      deleteChatSession(persona.user_id, s.id);
    }
    setChatCount(0);
    onChange(
      settings,
      en
        ? "All AI chat history cleared on this device."
        : "Đã xóa toàn bộ lịch sử trò chuyện AI trên thiết bị này.",
    );
  }

  function toggleThreshold(pct: number) {
    const curr = settings.budget.alertThresholds;
    const next = curr.includes(pct)
      ? curr.filter((x) => x !== pct)
      : [...curr, pct].sort((a, b) => a - b);
    updateBudget("alertThresholds", next);
  }

  function togglePriorityCategory(cat: string) {
    const curr = settings.budget.priorityCategories;
    const next = curr.includes(cat) ? curr.filter((x) => x !== cat) : [...curr, cat];
    updateBudget("priorityCategories", next);
  }

  const aiStyleLabel =
    settings.ai.style === "friendly"
      ? en
        ? "Friendly"
        : "Thân thiện"
      : settings.ai.style === "professional"
        ? en
          ? "Professional"
          : "Chuyên nghiệp"
        : en
          ? "Concise"
          : "Ngắn gọn";

  const themeLabel =
    settings.general.theme === "dark"
      ? en
        ? "Dark"
        : "Tối"
      : en
        ? "Light"
        : "Sáng";

  const sampleTimeNow = formatTimeInTimezone("2026-11-30T09:30:00Z");
  const projectedNextMonthBudget =
    settings.budget.monthlyDefault + (settings.budget.rolloverUnused ? 450_000 : 0);

  return (
    <div className="flex flex-col gap-3">
      {/* 1. Cài đặt chung */}
      <GroupCard
        icon="⚙️"
        title={en ? "1. General Settings" : "1. Cài đặt chung"}
        summary={`${en ? "English" : "Tiếng Việt"} · ${themeLabel} · ${settings.general.currency} · ${settings.general.timezone}`}
        open={openGroups.general}
        onToggle={() => toggleGroup("general")}
      >
        <ChipRow<AppLanguage>
          label={en ? "Language" : "Ngôn ngữ"}
          value={settings.general.language}
          options={[
            { value: "vi", label: "🇻🇳 Tiếng Việt" },
            { value: "en", label: "🇬🇧 English" },
          ]}
          onSelect={(v) => updateGeneral("language", v)}
        />
        <ChipRow<AppTheme>
          label={en ? "Appearance" : "Giao diện"}
          value={settings.general.theme}
          options={[
            { value: "light", label: en ? "☀️ Light" : "☀️ Sáng" },
            { value: "dark", label: en ? "🌙 Dark" : "🌙 Tối" },
          ]}
          onSelect={(v) => updateGeneral("theme", v)}
        />

        {/* Hiệu ứng lễ hội & Ngày đặc biệt */}
        <div className="my-2 border-y border-hairline py-2.5">
          <p className="text-[12px] font-semibold text-ink">
            🎉 {en ? "Festive & Holiday Effects" : "Hiệu ứng lễ hội & Ngày đặc biệt"}
          </p>
          <p className="mt-0.5 text-[11px] text-muted">
            {en
              ? "Auto-detects Vietnamese holidays & your birthday from Profile, or pick any effect to preview."
              : "Tự động theo ngày lễ Việt Nam & ngày sinh nhật trong Hồ sơ cá nhân, hoặc chọn trực tiếp để xem ngay."}
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {FESTIVE_MODE_OPTIONS.map((opt) => {
              const active = festive.mode === opt.value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => updateFestive({ mode: opt.value as FestiveMode })}
                  className={`inline-flex items-center gap-1 rounded-full border px-3 py-1 text-[11.5px] font-semibold transition-colors ${
                    active
                      ? "border-rose bg-rose text-white"
                      : "border-hairline-strong bg-canvas text-ink hover:border-rose/60"
                  }`}
                >
                  <span aria-hidden>{opt.icon}</span>
                  <span>{en ? opt.labelEn : opt.labelVi}</span>
                </button>
              );
            })}
          </div>

          <div className="mt-2.5 rounded-[12px] bg-canvas px-3 py-1">
            <ToggleRow
              label={
                en
                  ? "Falling particles effect"
                  : "Hiệu ứng rơi xuống (tuyết, hoa, pháo giấy...)"
              }
              hint={
                en
                  ? "Turn off to keep only the festive frame and corner ornaments"
                  : "Tắt nếu chỉ muốn giữ khung viền và hoa văn trang trí"
              }
              checked={festive.fallingParticles}
              onToggle={(v) => updateFestive({ fallingParticles: v })}
            />
          </div>
        </div>

        <ChipRow<AppCurrency>
          label={en ? "Currency" : "Đơn vị tiền tệ"}
          value={settings.general.currency}
          options={[
            { value: "VND", label: "VND (đ)" },
            { value: "USD", label: "USD ($)" },
            { value: "EUR", label: "EUR (€)" },
          ]}
          onSelect={(v) => updateGeneral("currency", v)}
        />
        <ChipRow<TimezoneOption>
          label={en ? "Timezone" : "Múi giờ"}
          value={settings.general.timezone}
          options={[
            { value: "GMT+7", label: en ? "GMT+7 (Vietnam)" : "GMT+7 (Việt Nam)" },
            { value: "GMT+8", label: "GMT+8 (Singapore)" },
            { value: "GMT+9", label: en ? "GMT+9 (Japan / Korea)" : "GMT+9 (Nhật / Hàn)" },
            { value: "GMT+0", label: "GMT+0 (London / UTC)" },
            { value: "GMT+1", label: en ? "GMT+1 (Europe)" : "GMT+1 (Châu Âu)" },
            { value: "GMT-5", label: "GMT-5 (New York)" },
          ]}
          onSelect={(v) => updateGeneral("timezone", v)}
        />
        <p className="mt-1 rounded-[10px] bg-canvas px-3 py-2 text-[11px] text-muted">
          🕒 {en ? "Sample display time:" : "Giờ hiển thị mẫu theo múi giờ đã chọn:"}{" "}
          <strong className="text-ink">{sampleTimeNow}</strong> ·{" "}
          {en ? "Sample money:" : "Tiền tệ mẫu:"}{" "}
          <strong className="text-ink">{formatVND(1_000_000)}</strong>
        </p>
      </GroupCard>

      {/* 2. Cài đặt thông báo */}
      <GroupCard
        icon="🔔"
        title={en ? "2. Notifications" : "2. Cài đặt thông báo"}
        summary={`${settings.notifications.quietStart}–${settings.notifications.quietEnd} · ${
          en ? "Report" : "Báo cáo"
        }: ${
          settings.notifications.reportFrequency === "off"
            ? en
              ? "Off"
              : "Tắt"
            : settings.notifications.reportFrequency === "daily"
              ? en
                ? "Daily"
                : "Hằng ngày"
              : settings.notifications.reportFrequency === "weekly"
                ? en
                  ? "Weekly"
                  : "Hằng tuần"
                : en
                  ? "Monthly"
                  : "Hằng tháng"
        }`}
        open={openGroups.notifications}
        onToggle={() => toggleGroup("notifications")}
      >
        <div className="divide-y divide-hairline">
          <ToggleRow
            label={
              en
                ? "Budget exceeded alert"
                : "Thông báo khi chi tiêu vượt ngân sách"
            }
            checked={settings.notifications.budgetExceeded}
            onToggle={(v) => updateNotifications("budgetExceeded", v)}
          />
          <ToggleRow
            label={en ? "Upcoming bill reminders" : "Nhắc nhở hóa đơn đến hạn"}
            checked={settings.notifications.billDue}
            onToggle={(v) => updateNotifications("billDue", v)}
          />
          <ToggleRow
            label={en ? "Savings goal reminders" : "Nhắc nhở mục tiêu tiết kiệm"}
            checked={settings.notifications.goalReminder}
            onToggle={(v) => updateNotifications("goalReminder", v)}
          />
          <ToggleRow
            label={en ? "New transaction alerts" : "Thông báo giao dịch mới"}
            checked={settings.notifications.newTransaction}
            onToggle={(v) => updateNotifications("newTransaction", v)}
          />
          <div className="py-1">
            <ToggleRow
              label={
                en ? "Unusual spending alerts" : "Cảnh báo chi tiêu bất thường"
              }
              hint={
                en
                  ? "Alert immediately when a transaction spikes above your daily average"
                  : "Cảnh báo ngay khi phát hiện giao dịch cao đột biến so với thói quen"
              }
              checked={settings.notifications.anomalyAlert}
              onToggle={(v) => updateNotifications("anomalyAlert", v)}
            />
            {settings.notifications.anomalyAlert ? (
              <div className="mb-2 flex items-center justify-between gap-2 rounded-[10px] bg-canvas px-3 py-2 text-[11.5px]">
                <span className="text-muted">
                  {en ? "Trigger when higher than:" : "Cảnh báo khi cao gấp:"}
                </span>
                <div className="flex gap-1">
                  {[1.5, 2, 3].map((mult) => (
                    <button
                      key={mult}
                      type="button"
                      onClick={() => updateNotifications("anomalyMultiplier", mult)}
                      className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                        settings.notifications.anomalyMultiplier === mult
                          ? "bg-rose text-white"
                          : "border border-hairline bg-white text-ink"
                      }`}
                    >
                      {mult}×
                    </button>
                  ))}
                </div>
              </div>
            ) : null}
          </div>
        </div>

        <div className="mt-2 border-t border-hairline pt-2">
          <ChipRow<ReportFrequency>
            label={en ? "Periodic financial report" : "Báo cáo tài chính định kỳ"}
            value={settings.notifications.reportFrequency}
            options={[
              { value: "off", label: en ? "Off" : "Tắt" },
              { value: "daily", label: en ? "Daily" : "Hằng ngày" },
              { value: "weekly", label: en ? "Weekly" : "Hằng tuần" },
              { value: "monthly", label: en ? "Monthly" : "Hằng tháng" },
            ]}
            onSelect={(v) => updateNotifications("reportFrequency", v)}
          />
          {settings.notifications.reportFrequency !== "off" ? (
            <p className="mt-1 rounded-[10px] bg-canvas px-3 py-2 text-[11px] text-muted">
              📊{" "}
              {en
                ? `Alune will send a ${settings.notifications.reportFrequency} summary of income, spending, and savings progress at ${settings.notifications.quietEnd}.`
                : `Alune sẽ gửi bản tóm tắt thu chi & tiến độ heo đất định kỳ (${
                    settings.notifications.reportFrequency === "daily"
                      ? "mỗi tối"
                      : settings.notifications.reportFrequency === "weekly"
                        ? "Chủ nhật hằng tuần"
                        : "cuối mỗi tháng"
                  }) lúc ${settings.notifications.quietEnd}.`}
            </p>
          ) : null}
        </div>

        <div className="mt-2 rounded-[12px] bg-canvas p-3">
          <p className="mb-2 text-[12px] font-semibold text-ink">
            {en ? "Notification hours" : "Khung giờ nhận thông báo"}
          </p>
          <div className="grid grid-cols-2 gap-2.5">
            <div>
              <label className="mb-1 block text-[11px] text-muted">
                {en ? "From" : "Từ giờ"}
              </label>
              <input
                type="time"
                value={settings.notifications.quietStart}
                onChange={(e) => updateNotifications("quietStart", e.target.value)}
                className="h-9 w-full rounded-[10px] border border-hairline-strong bg-white px-2.5 text-[13px] text-ink outline-none focus:border-rose"
              />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-muted">
                {en ? "To" : "Đến giờ"}
              </label>
              <input
                type="time"
                value={settings.notifications.quietEnd}
                onChange={(e) => updateNotifications("quietEnd", e.target.value)}
                className="h-9 w-full rounded-[10px] border border-hairline-strong bg-white px-2.5 text-[13px] text-ink outline-none focus:border-rose"
              />
            </div>
          </div>
          <button
            type="button"
            onClick={handleSendTestNotification}
            className="mt-2.5 h-9 w-full rounded-full border border-rose/40 bg-rose-tint text-[12px] font-semibold text-rose-deep"
          >
            🔔 {en ? "Send test notification" : "Gửi thông báo thử ngay"}
          </button>
        </div>
      </GroupCard>

      {/* 3. Bảo mật và quyền riêng tư */}
      <GroupCard
        icon="🔐"
        title={en ? "3. Security & Privacy" : "3. Bảo mật và quyền riêng tư"}
        summary={`${
          pinIsSet
            ? en
              ? "6-digit PIN set"
              : "Đã đặt PIN 6 số"
            : en
              ? "No PIN set"
              : "Chưa đặt PIN"
        } · ${
          settings.security.biometricEnabled
            ? en
              ? "Biometrics ON"
              : "Sinh trắc học bật"
            : en
              ? "Biometrics OFF"
              : "Sinh trắc học tắt"
        }`}
        open={openGroups.security}
        onToggle={() => toggleGroup("security")}
      >
        <div className="divide-y divide-hairline">
          {/* Đổi mật khẩu */}
          <div className="py-2.5">
            <div className="flex items-center justify-between gap-2">
              <div>
                <p className="text-[13px] font-medium text-ink">
                  {en ? "Change password" : "Đổi mật khẩu"}
                </p>
                <p className="text-[11px] text-muted">
                  {en
                    ? "Hashed with PBKDF2-SHA256"
                    : "Mật khẩu được băm bằng PBKDF2-SHA256"}
                </p>
              </div>
              <button
                type="button"
                onClick={() => {
                  setPwdMsg(null);
                  setShowPwdForm((v) => !v);
                }}
                className="rounded-full border border-hairline bg-canvas px-3 py-1 text-[11.5px] font-semibold text-ink"
              >
                {showPwdForm
                  ? en
                    ? "Close"
                    : "Đóng"
                  : en
                    ? "Change"
                    : "Đổi mật khẩu"}
              </button>
            </div>
            {pwdMsg ? (
              <p
                className={`mt-2 text-[11.5px] font-medium ${
                  pwdMsg.ok ? "text-success" : "text-danger"
                }`}
              >
                {pwdMsg.text}
              </p>
            ) : null}
            {showPwdForm ? (
              <div className="mt-2.5 flex flex-col gap-2 rounded-[12px] bg-canvas p-3">
                <input
                  type="password"
                  value={newPwd}
                  onChange={(e) => setNewPwd(e.target.value)}
                  placeholder={
                    en ? "New password (min 4 chars)" : "Mật khẩu mới (ít nhất 4 ký tự)"
                  }
                  className="h-9 rounded-[10px] border border-hairline-strong bg-white px-3 text-[13px] text-ink outline-none focus:border-rose"
                />
                <input
                  type="password"
                  value={confirmPwd}
                  onChange={(e) => setConfirmPwd(e.target.value)}
                  placeholder={en ? "Confirm new password" : "Nhập lại mật khẩu mới"}
                  className="h-9 rounded-[10px] border border-hairline-strong bg-white px-3 text-[13px] text-ink outline-none focus:border-rose"
                />
                <button
                  type="button"
                  onClick={() => void handleChangePassword()}
                  className="h-9 rounded-full bg-rose text-[12px] font-semibold text-white"
                >
                  {en ? "Save new password" : "Lưu mật khẩu mới"}
                </button>
              </div>
            ) : null}
          </div>

          <div className="py-1">
            <ToggleRow
              label={
                en
                  ? "Biometric authentication (Face ID / Fingerprint)"
                  : "Xác thực sinh trắc học (Face ID / Vân tay)"
              }
              hint={
                en
                  ? "Quickly unlock the app and approve actions on supported devices"
                  : "Mở nhanh ứng dụng và xác nhận giao dịch trên thiết bị hỗ trợ"
              }
              checked={settings.security.biometricEnabled}
              onToggle={(v) => {
                setBiometricOk(false);
                updateSecurity("biometricEnabled", v);
              }}
            />
            {settings.security.biometricEnabled ? (
              <div className="mb-2 flex items-center justify-between gap-2 rounded-[10px] bg-canvas px-3 py-2 text-[11.5px]">
                <span className={biometricOk ? "font-semibold text-success" : "text-muted"}>
                  {biometricOk
                    ? en
                      ? "✓ Biometric verified!"
                      : "✓ Xác thực sinh trắc học thành công!"
                    : en
                      ? "Ready for Face ID / Touch ID"
                      : "Sẵn sàng xác thực Face ID / Vân tay"}
                </span>
                <button
                  type="button"
                  onClick={() => setBiometricOk(true)}
                  className="rounded-full border border-rose/40 bg-rose-tint px-2.5 py-0.5 text-[11px] font-semibold text-rose-deep"
                >
                  🪪 {en ? "Test now" : "Thử ngay"}
                </button>
              </div>
            ) : null}
          </div>

          {/* Khóa ứng dụng bằng PIN + PIN giao dịch server */}
          <div className="py-2.5">
            <ToggleRow
              label={en ? "App PIN lock" : "Khóa ứng dụng bằng mã PIN"}
              hint={
                en
                  ? "Require 6-digit PIN when returning to Alune"
                  : "Yêu cầu PIN 6 số khi mở lại ứng dụng"
              }
              checked={settings.security.pinLockApp}
              onToggle={(v) => updateSecurity("pinLockApp", v)}
            />
            {settings.security.pinLockApp ? (
              <button
                type="button"
                onClick={triggerAppLock}
                className="mb-1 inline-flex items-center gap-1.5 rounded-full border border-rose/40 bg-rose-tint px-3 py-1 text-[11.5px] font-semibold text-rose-deep"
              >
                🔒 {en ? "Lock app now (test)" : "Khóa ứng dụng ngay"}
              </button>
            ) : null}
            <div className="mt-2 flex items-center justify-between gap-2 rounded-[12px] bg-canvas px-3 py-2.5">
              <div>
                <p className="text-[12px] font-semibold text-ink">
                  {en ? "Transaction PIN (server)" : "Mã PIN giao dịch (máy chủ)"}
                </p>
                <p className="text-[11px] text-muted">
                  {pinStatusState === "loading"
                    ? en
                      ? "Checking..."
                      : "Đang kiểm tra..."
                    : pinIsSet
                      ? en
                        ? "6-digit PIN active (transfers, installments, deposits > 200k)"
                        : "Đã thiết lập PIN 6 số (chuyển tiền, trả góp, nạp heo > 200k)"
                      : en
                        ? "No 6-digit PIN set for this session"
                        : "Chưa đặt PIN 6 số cho phiên này"}
                </p>
              </div>
              {pinStatusState === "ready" && !showChangePinForm ? (
                <button
                  type="button"
                  onClick={pinIsSet ? onOpenChangePin : onOpenSetPin}
                  className="shrink-0 rounded-full border border-rose bg-blush-50 px-3 py-1 text-[11.5px] font-semibold text-rose-deep"
                >
                  {pinIsSet
                    ? en
                      ? "Change PIN"
                      : "Đổi PIN"
                    : en
                      ? "Set PIN"
                      : "Đặt PIN"}
                </button>
              ) : null}
            </div>
            {showChangePinForm ? pinFormSlot : null}
          </div>

          {/* Quản lý thiết bị đăng nhập */}
          <div className="py-2.5">
            <p className="text-[13px] font-medium text-ink">
              {en ? "Logged-in devices" : "Quản lý thiết bị đăng nhập"}
            </p>
            <div className="mt-1.5 flex flex-col gap-1.5">
              <div className="flex items-center justify-between gap-2 rounded-[12px] bg-canvas px-3 py-2 text-[11.5px]">
                <div>
                  <p className="font-semibold text-ink">
                    💻 {currentDevice} · {en ? "Current" : "Hiện tại"}
                  </p>
                  <p className="text-muted">
                    {en ? "Account:" : "Tài khoản:"} {persona.display_name}
                  </p>
                </div>
                <span className="rounded-full bg-success-soft px-2 py-0.5 text-[10px] font-semibold text-success">
                  Online
                </span>
              </div>
              {!devicesSignedOut ? (
                <div className="flex items-center justify-between gap-2 rounded-[12px] bg-canvas px-3 py-2 text-[11.5px]">
                  <div>
                    <p className="font-semibold text-ink">
                      📱 Alune Mobile Web · {en ? "Other session" : "Phiên khác"}
                    </p>
                    <p className="text-muted">
                      {en ? "Last active: yesterday" : "Hoạt động gần nhất: hôm qua"}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setDevicesSignedOut(true);
                      onChange(
                        settings,
                        en
                          ? "Signed out of other devices."
                          : "Đã đăng xuất các thiết bị khác.",
                      );
                    }}
                    className="shrink-0 rounded-full border border-hairline bg-white px-2.5 py-1 text-[11px] font-semibold text-rose-deep"
                  >
                    {en ? "Sign out" : "Đăng xuất"}
                  </button>
                </div>
              ) : (
                <p className="text-[11px] text-success">
                  ✓ {en ? "All other devices signed out." : "Đã đăng xuất toàn bộ thiết bị khác."}
                </p>
              )}
            </div>
          </div>

          {/* Quản lý phiên đăng nhập */}
          <div className="py-2.5">
            <p className="text-[13px] font-medium text-ink">
              {en ? "Session management" : "Quản lý phiên đăng nhập"}
            </p>
            <p className="mt-0.5 text-[11px] text-muted">
              {en ? "Active session:" : "Phiên đang dùng:"}{" "}
              <strong>{persona.user_id}</strong>
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={onRequestResetSession}
                className="rounded-full border border-hairline-strong bg-white px-3 py-1.5 text-[11.5px] font-semibold text-ink"
              >
                {en ? "Reset demo data" : "Đặt lại dữ liệu phiên"}
              </button>
              <button
                type="button"
                onClick={onLogout}
                className="rounded-full border border-danger/40 bg-blush-50 px-3 py-1.5 text-[11.5px] font-semibold text-danger"
              >
                {en ? "Sign out" : "Đăng xuất phiên này"}
              </button>
            </div>
          </div>

          <ToggleRow
            label={
              en ? "Anonymous analytics access" : "Quyền phân tích dữ liệu ẩn danh"
            }
            hint={
              en
                ? "Helps improve scam detection and transaction categorization"
                : "Giúp Alune cải thiện độ chính xác cảnh báo lừa đảo & phân loại giao dịch"
            }
            checked={settings.security.dataAnalyticsAccess}
            onToggle={(v) => updateSecurity("dataAnalyticsAccess", v)}
          />
          <ToggleRow
            label={
              en
                ? "Personalized financial tips"
                : "Cá nhân hóa gợi ý tài chính"
            }
            checked={settings.security.personalizationAccess}
            onToggle={(v) => updateSecurity("personalizationAccess", v)}
          />

          <div className="pt-2.5">
            <button
              type="button"
              onClick={() => setShowPrivacyModal((v) => !v)}
              className="flex w-full items-center justify-between text-[13px] font-semibold text-rose-deep"
            >
              <span>{en ? "Privacy Policy" : "Chính sách quyền riêng tư"}</span>
              <span>
                {showPrivacyModal
                  ? en
                    ? "Collapse"
                    : "Thu gọn"
                  : en
                    ? "Read more →"
                    : "Xem chi tiết →"}
              </span>
            </button>
            {showPrivacyModal ? (
              <p className="mt-2 rounded-[12px] bg-canvas p-3 text-[11.5px] leading-relaxed text-muted">
                {en
                  ? "Alune only stores financial data inside your session to provide spending analytics, scam warnings, and savings advice. Passwords use PBKDF2-SHA256 and server PINs use scrypt hashing."
                  : "Alune chỉ lưu dữ liệu tài chính trong phiên làm việc của bạn để phục vụ phân tích chi tiêu, cảnh báo lừa đảo và gợi ý tiết kiệm. Mật khẩu được băm PBKDF2-SHA256, mã PIN được băm scrypt trên máy chủ và không bao giờ chia sẻ cho bên thứ ba."}
              </p>
            ) : null}
          </div>
        </div>
      </GroupCard>

      {/* 4. Cài đặt trợ lý AI (Nổi bật) */}
      <GroupCard
        icon="✨"
        title={en ? "4. AI Assistant Settings" : "4. Cài đặt trợ lý AI"}
        badge={en ? "Featured" : "Nổi bật"}
        highlight
        summary={`${aiStyleLabel} · ${
          settings.ai.proactivity === "proactive"
            ? `${en ? "Proactive" : "Chủ động"} (${settings.ai.proactiveThresholdPct}%)`
            : en
              ? "On demand"
              : "Chỉ trả lời khi hỏi"
        }`}
        open={openGroups.ai}
        onToggle={() => toggleGroup("ai")}
      >
        <ChipRow<AiStyle>
          label={en ? "Communication style" : "Phong cách giao tiếp"}
          value={settings.ai.style}
          options={[
            { value: "friendly", label: en ? "😊 Friendly" : "😊 Thân thiện" },
            { value: "professional", label: en ? "💼 Professional" : "💼 Chuyên nghiệp" },
            { value: "concise", label: en ? "⚡ Concise" : "⚡ Ngắn gọn" },
          ]}
          onSelect={(v) => updateAi("style", v)}
        />

        <ChipRow<AiProactivity>
          label={en ? "Proactivity level" : "Mức độ chủ động"}
          value={settings.ai.proactivity}
          options={[
            {
              value: "reactive",
              label: en ? "Answer only when asked" : "Chỉ trả lời khi được hỏi",
            },
            {
              value: "proactive",
              label: en ? "Proactively give advice" : "Chủ động đưa ra lời khuyên",
            },
          ]}
          onSelect={(v) => updateAi("proactivity", v)}
        />

        {settings.ai.proactivity === "proactive" ? (
          <div className="my-2 rounded-[12px] border border-rose/25 bg-rose-tint/50 p-3">
            <p className="text-[11.5px] font-bold text-rose-deep">
              🎯 {en ? "Proactive alert rule" : "Quy tắc cảnh báo chủ động"}
            </p>
            <div className="mt-2 grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block text-[11px] text-muted">
                  {en ? "Monitored category" : "Danh mục theo dõi"}
                </label>
                <select
                  value={settings.ai.proactiveCategory}
                  onChange={(e) => updateAi("proactiveCategory", e.target.value)}
                  className="h-9 w-full rounded-[10px] border border-hairline-strong bg-white px-2.5 text-[12px] font-medium text-ink outline-none focus:border-rose"
                >
                  {EXPENSE_CATEGORY_OPTIONS.map((c) => (
                    <option key={c} value={c}>
                      {translateExpenseCategory(c, settings.general.language)}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-[11px] text-muted">
                  {en ? "Alert threshold" : "Ngưỡng cảnh báo"}
                </label>
                <select
                  value={settings.ai.proactiveThresholdPct}
                  onChange={(e) =>
                    updateAi("proactiveThresholdPct", Number(e.target.value))
                  }
                  className="h-9 w-full rounded-[10px] border border-hairline-strong bg-white px-2.5 text-[12px] font-medium text-ink outline-none focus:border-rose"
                >
                  {[50, 70, 80, 90, 100].map((pct) => (
                    <option key={pct} value={pct}>
                      {en ? `Over ${pct}% budget` : `Vượt ${pct}% ngân sách`}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <p className="mt-2 text-[11px] leading-relaxed text-ink">
              {en ? (
                <>
                  Alune will <strong>proactively warn you</strong> if{" "}
                  <strong>{serverText(settings.ai.proactiveCategory)}</strong> exceeds{" "}
                  <strong>{settings.ai.proactiveThresholdPct}%</strong> of your
                  monthly budget.
                </>
              ) : (
                <>
                  Alune sẽ <strong>chủ động cảnh báo</strong> nếu chi tiêu{" "}
                  <strong>{settings.ai.proactiveCategory}</strong> vượt{" "}
                  <strong>{settings.ai.proactiveThresholdPct}%</strong> ngân sách
                  tháng, thay vì đợi bạn hỏi.
                </>
              )}
            </p>
          </div>
        ) : null}

        <ChipRow<AiAnalysisFrequency>
          label={en ? "Analysis frequency" : "Tần suất phân tích"}
          value={settings.ai.analysisFrequency}
          options={[
            { value: "daily", label: en ? "Daily" : "Hằng ngày" },
            { value: "weekly", label: en ? "Weekly" : "Hằng tuần" },
            { value: "monthly", label: en ? "Monthly" : "Hằng tháng" },
          ]}
          onSelect={(v) => updateAi("analysisFrequency", v)}
        />

        <ChipRow<AiPriorityGoal>
          label={en ? "Priority goal" : "Mục tiêu ưu tiên của trợ lý"}
          value={settings.ai.priorityGoal}
          options={[
            { value: "save", label: en ? "🐷 Saving" : "🐷 Tiết kiệm" },
            { value: "control", label: en ? "📊 Spending control" : "📊 Kiểm soát chi tiêu" },
            { value: "debt", label: en ? "🧾 Debt payoff" : "🧾 Trả nợ" },
            { value: "invest", label: en ? "📈 Investing" : "📈 Đầu tư" },
          ]}
          onSelect={(v) => updateAi("priorityGoal", v)}
        />

        <div className="mt-2 border-t border-hairline pt-2">
          <p className="mb-1 text-[12px] font-semibold text-ink">
            {en ? "AI Data Permissions" : "Quyền truy cập dữ liệu của AI"}
          </p>
          <div className="divide-y divide-hairline">
            <ToggleRow
              label={
                en ? "Allow AI to analyze transactions" : "Cho phép AI phân tích giao dịch"
              }
              checked={settings.ai.allowTransactions}
              onToggle={(v) => updateAi("allowTransactions", v)}
            />
            <ToggleRow
              label={
                en ? "Allow AI to analyze budget" : "Cho phép AI phân tích ngân sách"
              }
              checked={settings.ai.allowBudget}
              onToggle={(v) => updateAi("allowBudget", v)}
            />
            <ToggleRow
              label={
                en
                  ? "Allow AI to analyze savings goals"
                  : "Cho phép AI phân tích mục tiêu tiết kiệm"
              }
              checked={settings.ai.allowGoals}
              onToggle={(v) => updateAi("allowGoals", v)}
            />
            <ToggleRow
              label={
                en
                  ? "Require confirmation before AI actions"
                  : "Yêu cầu xác nhận trước khi thực hiện hành động"
              }
              hint={
                en
                  ? "Ask before creating, editing, or deleting financial records"
                  : "Hỏi lại trước khi AI tạo, sửa hoặc xóa giao dịch, heo đất, trả góp"
              }
              checked={settings.ai.requireActionConfirm}
              onToggle={(v) => updateAi("requireActionConfirm", v)}
            />
          </div>
        </div>

        <div className="mt-2.5 flex items-center justify-between gap-2 rounded-[12px] bg-canvas px-3 py-2.5">
          <div>
            <p className="text-[12.5px] font-semibold text-ink">
              {en ? "Conversation history" : "Lịch sử hội thoại AI"}
            </p>
            <p className="text-[11px] text-muted">
              {en
                ? `${chatCount} saved conversation(s)`
                : `Hiện có ${chatCount} phiên trò chuyện đã lưu`}
            </p>
          </div>
          <div className="flex shrink-0 items-center gap-1.5">
            <Link
              href="/chat"
              className="rounded-full border border-hairline bg-white px-2.5 py-1 text-[11px] font-semibold text-ink"
            >
              {en ? "Open chat" : "Mở chat"}
            </Link>
            <button
              type="button"
              disabled={chatCount === 0}
              onClick={handleClearAllChats}
              className="rounded-full border border-danger/35 bg-blush-50 px-2.5 py-1 text-[11px] font-semibold text-danger disabled:opacity-40"
            >
              {en ? "Clear all" : "Xóa tất cả"}
            </button>
          </div>
        </div>
      </GroupCard>

      {/* 5. Cài đặt ngân sách */}
      <GroupCard
        icon="💰"
        title={en ? "5. Budget Settings" : "5. Cài đặt ngân sách"}
        summary={`${formatVND(settings.budget.monthlyDefault)}/${
          en ? "mo" : "tháng"
        } · ${en ? "Alerts" : "Cảnh báo"} ${
          settings.budget.alertThresholds.length > 0
            ? settings.budget.alertThresholds.map((x) => `${x}%`).join(", ")
            : en
              ? "off"
              : "tắt"
        }`}
        open={openGroups.budget}
        onToggle={() => toggleGroup("budget")}
      >
        <div className="py-2">
          <label className="mb-1 block text-[12px] font-semibold text-ink">
            {en ? "Default monthly budget (VND)" : "Ngân sách mặc định mỗi tháng (VND)"}
          </label>
          <input
            type="number"
            min={500_000}
            step={100_000}
            value={settings.budget.monthlyDefault}
            onChange={(e) =>
              updateBudget("monthlyDefault", Math.max(0, Number(e.target.value) || 0))
            }
            className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] font-semibold text-ink tabular-nums outline-none focus:border-rose"
          />
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {[2_000_000, 3_000_000, 4_000_000, 5_000_000, 8_000_000].map((amt) => (
              <button
                key={amt}
                type="button"
                onClick={() => updateBudget("monthlyDefault", amt)}
                className={`rounded-full px-2.5 py-1 text-[11px] font-semibold ${
                  settings.budget.monthlyDefault === amt
                    ? "bg-rose text-white"
                    : "border border-hairline bg-canvas text-ink"
                }`}
              >
                {amt / 1_000_000} {en ? "M" : "triệu"}
              </button>
            ))}
          </div>
        </div>

        <div className="py-2">
          <p className="mb-1.5 text-[12px] font-semibold text-ink">
            {en ? "Alert thresholds (multi-select)" : "Ngưỡng cảnh báo ngân sách (chọn nhiều)"}
          </p>
          <div className="flex flex-wrap gap-1.5">
            {[50, 80, 100].map((pct) => {
              const active = settings.budget.alertThresholds.includes(pct);
              return (
                <button
                  key={pct}
                  type="button"
                  onClick={() => toggleThreshold(pct)}
                  className={`rounded-full border px-3 py-1 text-[12px] font-semibold ${
                    active
                      ? "border-rose bg-rose text-white"
                      : "border-hairline bg-canvas text-ink"
                  }`}
                >
                  {pct}%
                </button>
              );
            })}
          </div>
        </div>

        <div className="divide-y divide-hairline">
          <ToggleRow
            label={
              en
                ? "Auto-setup next month budget"
                : "Tự động thiết lập ngân sách tháng mới"
            }
            hint={
              en
                ? "Automatically apply default budget on the 1st of each month"
                : "Áp dụng lại hạn mức mặc định vào ngày 1 hằng tháng"
            }
            checked={settings.budget.autoSetupNextMonth}
            onToggle={(v) => updateBudget("autoSetupNextMonth", v)}
          />
          <ToggleRow
            label={
              en
                ? "Rollover unused budget to next month"
                : "Chuyển ngân sách dư sang tháng sau"
            }
            hint={
              en
                ? "Add leftover budget into next month's allowance"
                : "Cộng dồn phần chưa tiêu hết sang kỳ kế tiếp"
            }
            checked={settings.budget.rolloverUnused}
            onToggle={(v) => updateBudget("rolloverUnused", v)}
          />
        </div>

        <div className="mt-2 border-t border-hairline pt-2.5">
          <p className="mb-1.5 text-[12px] font-semibold text-ink">
            {en ? "Priority spending categories" : "Ưu tiên danh mục chi tiêu"}
          </p>
          <div className="flex flex-wrap gap-1.5">
            {EXPENSE_CATEGORY_OPTIONS.map((cat) => {
              const active = settings.budget.priorityCategories.includes(cat);
              return (
                <button
                  key={cat}
                  type="button"
                  onClick={() => togglePriorityCategory(cat)}
                  className={`rounded-full border px-2.5 py-1 text-[11.5px] font-medium ${
                    active
                      ? "border-rose bg-rose-tint font-semibold text-rose-deep"
                      : "border-hairline bg-canvas text-ink"
                  }`}
                >
                  {active ? "✓ " : ""}
                  {translateExpenseCategory(cat, settings.general.language)}
                </button>
              );
            })}
          </div>
        </div>

        <div className="mt-2.5 rounded-[12px] bg-canvas p-3 text-[11.5px]">
          <p className="font-semibold text-ink">
            📅 {en ? "Projected next month budget" : "Dự kiến ngân sách tháng tới"}
          </p>
          <p className="mt-0.5 text-muted">
            {settings.budget.autoSetupNextMonth
              ? `${formatVND(projectedNextMonthBudget)}${
                  settings.budget.rolloverUnused
                    ? en
                      ? " (includes estimated rollover)"
                      : " (đã cộng phần dư dự kiến)"
                    : ""
                }`
              : en
                ? "Manual setup required on the 1st of next month."
                : "Bạn sẽ tự nhập lại hạn mức khi sang tháng mới."}
          </p>
        </div>
      </GroupCard>

      {/* 6. Cài đặt hiển thị tài chính */}
      <GroupCard
        icon="👁️"
        title={en ? "6. Financial Display" : "6. Cài đặt hiển thị tài chính"}
        summary={`${
          settings.display.hideBalanceByDefault
            ? en
              ? "Hidden by default"
              : "Ẩn số dư mặc định"
            : en
              ? "Show balance"
              : "Hiện số dư"
        } · ${
          settings.display.primaryBalanceView === "available"
            ? en
              ? "Available wallet"
              : "Ví khả dụng"
            : en
              ? "Total assets"
              : "Tổng tài sản"
        }`}
        open={openGroups.display}
        onToggle={() => toggleGroup("display")}
      >
        <div className="divide-y divide-hairline">
          <ToggleRow
            label={
              en ? "Hide balances by default" : "Ẩn số dư mặc định trên màn hình"
            }
            hint={
              en
                ? "Mask figures as •••••• when opening Wallet"
                : "Che các con số thành •••••• khi mở Ví"
            }
            checked={settings.display.hideBalanceByDefault}
            onToggle={(v) => updateDisplay("hideBalanceByDefault", v)}
          />
          <ToggleRow
            label={
              en
                ? "Hide amounts in notifications"
                : "Ẩn số tiền trong thông báo"
            }
            hint={
              en
                ? "Mask money figures inside notification previews"
                : "Chỉ hiển thị nội dung thông báo, không lộ số tiền cụ thể"
            }
            checked={settings.display.hideAmountInNotifications}
            onToggle={(v) => updateDisplay("hideAmountInNotifications", v)}
          />
        </div>

        <div className="mt-2 border-t border-hairline pt-2">
          <ChipRow<PrimaryBalanceView>
            label={en ? "Primary Wallet headline" : "Chế độ hiển thị chính trên Ví"}
            value={settings.display.primaryBalanceView}
            options={[
              { value: "available", label: en ? "Available balance" : "Số dư ví khả dụng" },
              { value: "total_assets", label: en ? "Total assets" : "Tổng tài sản" },
            ]}
            onSelect={(v) => updateDisplay("primaryBalanceView", v)}
          />
        </div>

        <div className="mt-2 border-t border-hairline pt-2">
          <p className="mb-1 text-[12px] font-semibold text-ink">
            {en
              ? "Customize Dashboard widgets (Wallet)"
              : "Tùy chỉnh mục hiển thị trên Dashboard (Ví)"}
          </p>
          <div className="divide-y divide-hairline">
            {(
              [
                [
                  "totalAssets",
                  en ? "Total Assets & Available Balance card" : "Thẻ Tổng tài sản & Ví khả dụng",
                ],
                [
                  "dailySpend",
                  en ? "Daily Spend Limit suggestion" : "Gợi ý Nên tiêu tối đa mỗi ngày",
                ],
                [
                  "summaryCards",
                  en ? "Monthly Income / Expense cards" : "Thẻ Thu nhập / Chi tiêu tháng",
                ],
                ["upcomingBills", en ? "Upcoming Bills" : "Hóa đơn sắp đến hạn"],
                [
                  "recentTransactions",
                  en ? "Recent Transactions" : "Danh sách giao dịch gần đây",
                ],
              ] as const
            ).map(([key, label]) => (
              <ToggleRow
                key={key}
                label={label}
                checked={settings.display.dashboardWidgets[key]}
                onToggle={(v) =>
                  updateDisplay("dashboardWidgets", {
                    ...settings.display.dashboardWidgets,
                    [key]: v,
                  })
                }
              />
            ))}
          </div>
        </div>
      </GroupCard>

      {/* 7. Hỗ trợ và thông tin */}
      <GroupCard
        icon="🛟"
        title={en ? "7. Support & Info" : "7. Hỗ trợ và thông tin"}
        summary={
          en
            ? "Help Center · FAQ · Feedback · Bug Report · v1.0.0"
            : "Trợ giúp · FAQ · Phản hồi · Báo lỗi · v1.0.0"
        }
        open={openGroups.support}
        onToggle={() => toggleGroup("support")}
      >
        {supportNotice ? (
          <p className="mb-2.5 rounded-[12px] bg-success-soft px-3 py-2 text-[12px] font-medium text-success">
            ✓ {supportNotice}
          </p>
        ) : null}

        <Link
          href="/about"
          className="mb-2.5 flex items-center justify-between gap-2 rounded-[12px] border border-rose/30 bg-rose-tint/60 px-3 py-2.5 text-[12px] font-semibold text-rose-deep transition-colors hover:bg-rose-tint"
        >
          <span>
            ℹ️{" "}
            {en
              ? "About Alune (Data, AI Model & Limits)"
              : "Giới thiệu Alune (Dữ liệu, Mô hình & Giới hạn)"}
          </span>
          <span>›</span>
        </Link>

        <div className="grid grid-cols-2 gap-2">
          {(
            [
              ["help", en ? "📖 Help Center" : "📖 Trung tâm trợ giúp"],
              ["faq", en ? "❓ FAQ" : "❓ Câu hỏi thường gặp"],
              ["feedback", en ? "💬 Send Feedback" : "💬 Gửi phản hồi"],
              ["bug", en ? "🐞 Report a Bug" : "🐞 Báo lỗi"],
              ["terms", en ? "📄 Terms of Use" : "📄 Điều khoản sử dụng"],
              ["privacy", en ? "🔒 Privacy Policy" : "🔒 Chính sách bảo mật"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => {
                setSupportNotice(null);
                setSupportPanel((prev) => (prev === id ? null : id));
              }}
              className={`rounded-[12px] border px-3 py-2.5 text-left text-[12px] font-semibold transition-colors ${
                supportPanel === id
                  ? "border-rose bg-rose-tint text-rose-deep"
                  : "border-hairline bg-canvas text-ink hover:border-rose/40"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {supportPanel === "help" ? (
          <div className="mt-3 rounded-[12px] bg-canvas p-3 text-[12px] leading-relaxed text-ink">
            <p className="font-bold">
              {en ? "Quick Guide to Alune" : "Hướng dẫn nhanh Alune"}
            </p>
            <ul className="mt-1.5 list-disc space-y-1 pl-4 text-muted">
              <li>
                <strong>{en ? "Wallet:" : "Ví:"}</strong>{" "}
                {en
                  ? "Track Total Assets, Available Balance, and customize your Daily Spend Limit."
                  : "theo dõi Tổng tài sản, Ví khả dụng và tùy chỉnh hạn mức tiêu mỗi ngày."}
              </li>
              <li>
                <strong>{en ? "AI Chat:" : "Hỏi Alune:"}</strong>{" "}
                {en
                  ? "Chat or speak to analyze spending, plan purchases, and check scams."
                  : "chat hoặc dùng giọng nói để hỏi chi tiêu, lập kế hoạch mua sắm, quét lừa đảo."}
              </li>
              <li>
                <strong>{en ? "Goals:" : "Mục tiêu:"}</strong>{" "}
                {en
                  ? "Create piggy banks, deposit/withdraw flexibly, and set savings reminders."
                  : "tạo heo đất, nạp/rút linh hoạt và đặt nhắc nhở tiết kiệm."}
              </li>
            </ul>
          </div>
        ) : null}

        {supportPanel === "faq" ? (
          <div className="mt-3 flex flex-col gap-2">
            {(en ? FAQ_ITEMS_EN : FAQ_ITEMS_VI).map((item) => (
              <div
                key={item.q}
                className="rounded-[12px] bg-canvas p-3 text-[12px] leading-relaxed"
              >
                <p className="font-bold text-ink">{item.q}</p>
                <p className="mt-1 text-muted">{item.a}</p>
              </div>
            ))}
          </div>
        ) : null}

        {supportPanel === "feedback" ? (
          <div className="mt-3 flex flex-col gap-2 rounded-[12px] bg-canvas p-3">
            <textarea
              rows={3}
              value={feedbackText}
              onChange={(e) => setFeedbackText(e.target.value)}
              placeholder={
                en
                  ? "What would you like Alune to improve?"
                  : "Bạn muốn Alune cải thiện thêm tính năng nào?"
              }
              className="w-full rounded-[10px] border border-hairline-strong bg-white p-2.5 text-[12.5px] text-ink outline-none focus:border-rose"
            />
            <button
              type="button"
              disabled={!feedbackText.trim()}
              onClick={() => {
                setTickets(addSupportTicket(persona.user_id, "feedback", feedbackText));
                setFeedbackText("");
                setSupportPanel(null);
                setSupportNotice(
                  en
                    ? "Thank you! Your feedback has been recorded."
                    : "Cảm ơn bạn đã gửi phản hồi cho đội ngũ Alune!",
                );
              }}
              className="h-9 rounded-full bg-rose text-[12px] font-semibold text-white disabled:opacity-50"
            >
              {en ? "Submit Feedback" : "Gửi phản hồi"}
            </button>
          </div>
        ) : null}

        {supportPanel === "bug" ? (
          <div className="mt-3 flex flex-col gap-2 rounded-[12px] bg-canvas p-3">
            <textarea
              rows={3}
              value={bugText}
              onChange={(e) => setBugText(e.target.value)}
              placeholder={
                en
                  ? "Describe the issue (which screen, what happened)..."
                  : "Mô tả lỗi bạn gặp phải (màn hình nào, thao tác gì)..."
              }
              className="w-full rounded-[10px] border border-hairline-strong bg-white p-2.5 text-[12.5px] text-ink outline-none focus:border-rose"
            />
            <button
              type="button"
              disabled={!bugText.trim()}
              onClick={() => {
                setTickets(addSupportTicket(persona.user_id, "bug", bugText));
                setBugText("");
                setSupportPanel(null);
                setSupportNotice(
                  en
                    ? "Bug report recorded. Thank you!"
                    : "Đã ghi nhận báo lỗi. Cảm ơn bạn đã đóng góp!",
                );
              }}
              className="h-9 rounded-full bg-rose text-[12px] font-semibold text-white disabled:opacity-50"
            >
              {en ? "Submit Bug Report" : "Gửi báo lỗi"}
            </button>
          </div>
        ) : null}

        {supportPanel === "terms" ? (
          <p className="mt-3 rounded-[12px] bg-canvas p-3 text-[11.5px] leading-relaxed text-muted">
            {en
              ? "Alune is an AI personal finance assistant for budgeting, forecasting, and scam detection. All suggestions are advisory; you remain in full control of every confirmation."
              : "Alune là trợ lý tài chính AI hỗ trợ quản lý chi tiêu cá nhân, dự báo dòng tiền và cảnh báo rủi ro lừa đảo. Các đề xuất tài chính mang tính tham khảo hỗ trợ quyết định; người dùng luôn giữ toàn quyền xác nhận trước mọi thao tác."}
          </p>
        ) : null}

        {supportPanel === "privacy" ? (
          <p className="mt-3 rounded-[12px] bg-canvas p-3 text-[11.5px] leading-relaxed text-muted">
            {en
              ? "Your settings, chat history, and profile are isolated per account. You can restrict AI data permissions or clear chat history anytime in Group 4."
              : "Mọi cài đặt cá nhân, lịch sử chat và hồ sơ của bạn được lưu tách biệt theo từng tài khoản. Bạn có thể tắt quyền phân tích AI hoặc xóa toàn bộ lịch sử trò chuyện bất kỳ lúc nào ngay trong mục 4."}
          </p>
        ) : null}

        {tickets.length > 0 ? (
          <div className="mt-3 rounded-[12px] border border-hairline bg-canvas p-3">
            <p className="mb-1.5 text-[11.5px] font-bold text-ink">
              {en
                ? `Submitted tickets (${tickets.length})`
                : `Phản hồi & Báo lỗi đã gửi (${tickets.length})`}
            </p>
            <ul className="flex flex-col gap-1.5">
              {tickets.slice(0, 3).map((t) => (
                <li
                  key={t.id}
                  className="flex items-start justify-between gap-2 rounded-[10px] bg-white px-2.5 py-2 text-[11px]"
                >
                  <span className="line-clamp-2 text-ink">
                    {t.kind === "bug" ? "🐞 " : "💬 "}
                    {t.content}
                  </span>
                  <span className="shrink-0 rounded-full bg-success-soft px-2 py-0.5 text-[10px] font-semibold text-success">
                    {en ? "Received" : "Đã nhận"}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        <div className="mt-3 flex items-center justify-between border-t border-hairline pt-2.5 text-[11.5px] text-muted">
          <span>{en ? "App version" : "Phiên bản ứng dụng"}</span>
          <span className="font-semibold text-ink">Alune v1.0.0 · Hackathon 2026</span>
        </div>
      </GroupCard>

      <button
        type="button"
        onClick={() => {
          const defaults = resetAppSettings(persona.user_id);
          onChange(
            defaults,
            en
              ? "All 7 settings groups restored to default."
              : "Đã khôi phục toàn bộ 7 nhóm cài đặt về mặc định.",
          );
        }}
        className="inline-flex h-10 w-full items-center justify-center rounded-full border border-hairline-strong bg-white text-[12.5px] font-semibold text-muted hover:text-ink"
      >
        ↺ {en ? "Restore default settings" : "Khôi phục cài đặt mặc định"}
      </button>
    </div>
  );
}
