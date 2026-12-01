"use client";

import Link from "next/link";
import { useState, type ReactNode } from "react";

import { deleteChatSession, loadChatSessions } from "@/lib/chatSessions";
import { formatVND } from "@/lib/format";
import {
  EXPENSE_CATEGORY_OPTIONS,
  resetAccountPassword,
} from "@/lib/profile";
import {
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
  type DateFormatOption,
  type PrimaryBalanceView,
  type ReportFrequency,
  type TimezoneOption,
} from "@/lib/settings";
import type { Persona } from "@/lib/types";

interface SettingsAccordionProps {
  persona: Persona;
  settings: AppSettings;
  onChange: (next: AppSettings, toast?: string) => void;
  // Server PIN props (Group 3)
  pinStatusState: "loading" | "ready" | "error";
  pinIsSet: boolean;
  onOpenSetPin: () => void;
  onOpenChangePin: () => void;
  showChangePinForm: boolean;
  pinFormSlot?: ReactNode;
  // Session actions (Group 3)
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

const FAQ_ITEMS = [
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
    a: "Duy trì thu nhập đều, thanh toán hóa đơn đúng hạn, giữ tỷ lệ chi tiêu dưới 80% thu nhập và tích lũy heo đất đều đặn. Vào mục Sẵn sàng tín dụng để xem chi tiết từng yếu tố.",
  },
];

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
  // Mặc định mở sẵn nhóm 4 (Cài đặt trợ lý AI) vì đây là điểm nhấn của Alune
  const [openGroups, setOpenGroups] = useState<Record<GroupKey, boolean>>({
    general: false,
    notifications: false,
    security: false,
    ai: true,
    budget: false,
    display: false,
    support: false,
  });

  // Group 3: inline change password & privacy policy
  const [showPwdForm, setShowPwdForm] = useState(false);
  const [newPwd, setNewPwd] = useState("");
  const [confirmPwd, setConfirmPwd] = useState("");
  const [pwdMsg, setPwdMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [showPrivacyModal, setShowPrivacyModal] = useState(false);
  const [devicesSignedOut, setDevicesSignedOut] = useState(false);

  // Group 4: chat history count
  const [chatCount, setChatCount] = useState<number>(
    () => loadChatSessions(persona.user_id).length,
  );

  // Group 7: support sub-panels
  const [supportPanel, setSupportPanel] = useState<
    "help" | "faq" | "feedback" | "bug" | "terms" | "privacy" | null
  >(null);
  const [feedbackText, setFeedbackText] = useState("");
  const [bugText, setBugText] = useState("");
  const [supportNotice, setSupportNotice] = useState<string | null>(null);

  function toggleGroup(key: GroupKey) {
    setOpenGroups((prev) => ({ ...prev, [key]: !prev[key] }));
  }

  function updateGeneral<K extends keyof AppSettings["general"]>(
    key: K,
    val: AppSettings["general"][K],
  ) {
    onChange(
      { ...settings, general: { ...settings.general, [key]: val } },
      "Đã cập nhật cài đặt chung.",
    );
  }

  function updateNotifications<K extends keyof AppSettings["notifications"]>(
    key: K,
    val: AppSettings["notifications"][K],
  ) {
    onChange(
      { ...settings, notifications: { ...settings.notifications, [key]: val } },
      "Đã cập nhật cài đặt thông báo.",
    );
  }

  function updateSecurity<K extends keyof AppSettings["security"]>(
    key: K,
    val: AppSettings["security"][K],
  ) {
    onChange(
      { ...settings, security: { ...settings.security, [key]: val } },
      "Đã cập nhật cài đặt bảo mật.",
    );
  }

  function updateAi<K extends keyof AppSettings["ai"]>(
    key: K,
    val: AppSettings["ai"][K],
  ) {
    onChange(
      { ...settings, ai: { ...settings.ai, [key]: val } },
      "Đã cập nhật cài đặt trợ lý AI.",
    );
  }

  function updateBudget<K extends keyof AppSettings["budget"]>(
    key: K,
    val: AppSettings["budget"][K],
  ) {
    onChange(
      { ...settings, budget: { ...settings.budget, [key]: val } },
      "Đã cập nhật cài đặt ngân sách.",
    );
  }

  function updateDisplay<K extends keyof AppSettings["display"]>(
    key: K,
    val: AppSettings["display"][K],
  ) {
    onChange(
      { ...settings, display: { ...settings.display, [key]: val } },
      "Đã cập nhật hiển thị tài chính.",
    );
  }

  async function handleChangePassword() {
    setPwdMsg(null);
    if (newPwd.length < 4) {
      setPwdMsg({ ok: false, text: "Mật khẩu mới cần ít nhất 4 ký tự." });
      return;
    }
    if (newPwd !== confirmPwd) {
      setPwdMsg({ ok: false, text: "Mật khẩu xác nhận không khớp." });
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
    setPwdMsg({ ok: true, text: "Đã đổi mật khẩu thành công (lưu dạng băm an toàn)." });
  }

  function handleClearAllChats() {
    const sessions = loadChatSessions(persona.user_id);
    for (const s of sessions) {
      deleteChatSession(persona.user_id, s.id);
    }
    setChatCount(0);
    onChange(settings, "Đã xóa toàn bộ lịch sử trò chuyện AI trên thiết bị này.");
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
      ? "Thân thiện"
      : settings.ai.style === "professional"
        ? "Chuyên nghiệp"
        : "Ngắn gọn";

  return (
    <div className="flex flex-col gap-3">
      {/* 1. Cài đặt chung */}
      <GroupCard
        icon="⚙️"
        title="1. Cài đặt chung"
        summary={`${settings.general.language === "vi" ? "Tiếng Việt" : "English"} · ${
          settings.general.theme === "light"
            ? "Sáng"
            : settings.general.theme === "dark"
              ? "Tối"
              : "Hệ thống"
        } · ${settings.general.currency} · ${settings.general.timezone}`}
        open={openGroups.general}
        onToggle={() => toggleGroup("general")}
      >
        <ChipRow<AppLanguage>
          label="Ngôn ngữ"
          value={settings.general.language}
          options={[
            { value: "vi", label: "Tiếng Việt" },
            { value: "en", label: "English" },
          ]}
          onSelect={(v) => updateGeneral("language", v)}
        />
        <ChipRow<AppTheme>
          label="Giao diện"
          value={settings.general.theme}
          options={[
            { value: "light", label: "☀️ Sáng" },
            { value: "dark", label: "🌙 Tối" },
            { value: "system", label: "💻 Theo hệ thống" },
          ]}
          onSelect={(v) => updateGeneral("theme", v)}
        />
        <ChipRow<AppCurrency>
          label="Đơn vị tiền tệ"
          value={settings.general.currency}
          options={[
            { value: "VND", label: "VND (đ)" },
            { value: "USD", label: "USD ($)" },
            { value: "EUR", label: "EUR (€)" },
          ]}
          onSelect={(v) => updateGeneral("currency", v)}
        />
        <ChipRow<DateFormatOption>
          label="Định dạng ngày tháng"
          value={settings.general.dateFormat}
          options={[
            { value: "DD/MM/YYYY", label: "DD/MM/YYYY" },
            { value: "MM/DD/YYYY", label: "MM/DD/YYYY" },
            { value: "YYYY-MM-DD", label: "YYYY-MM-DD" },
          ]}
          onSelect={(v) => updateGeneral("dateFormat", v)}
        />
        <ChipRow<TimezoneOption>
          label="Múi giờ"
          value={settings.general.timezone}
          options={[
            { value: "GMT+7", label: "GMT+7 (Việt Nam)" },
            { value: "GMT+0", label: "GMT+0 (UTC)" },
            { value: "GMT+8", label: "GMT+8" },
            { value: "GMT+9", label: "GMT+9" },
          ]}
          onSelect={(v) => updateGeneral("timezone", v)}
        />
      </GroupCard>

      {/* 2. Cài đặt thông báo */}
      <GroupCard
        icon="🔔"
        title="2. Cài đặt thông báo"
        summary={`Khung giờ ${settings.notifications.quietStart}–${settings.notifications.quietEnd} · Báo cáo ${
          settings.notifications.reportFrequency === "off"
            ? "tắt"
            : settings.notifications.reportFrequency === "daily"
              ? "hằng ngày"
              : settings.notifications.reportFrequency === "weekly"
                ? "hằng tuần"
                : "hằng tháng"
        }`}
        open={openGroups.notifications}
        onToggle={() => toggleGroup("notifications")}
      >
        <div className="divide-y divide-hairline">
          <ToggleRow
            label="Thông báo khi chi tiêu vượt ngân sách"
            checked={settings.notifications.budgetExceeded}
            onToggle={(v) => updateNotifications("budgetExceeded", v)}
          />
          <ToggleRow
            label="Nhắc nhở hóa đơn đến hạn"
            checked={settings.notifications.billDue}
            onToggle={(v) => updateNotifications("billDue", v)}
          />
          <ToggleRow
            label="Nhắc nhở mục tiêu tiết kiệm"
            checked={settings.notifications.goalReminder}
            onToggle={(v) => updateNotifications("goalReminder", v)}
          />
          <ToggleRow
            label="Thông báo giao dịch mới"
            checked={settings.notifications.newTransaction}
            onToggle={(v) => updateNotifications("newTransaction", v)}
          />
          <ToggleRow
            label="Cảnh báo chi tiêu bất thường"
            hint="Cảnh báo ngay khi phát hiện giao dịch cao đột biến hoặc khác thói quen"
            checked={settings.notifications.anomalyAlert}
            onToggle={(v) => updateNotifications("anomalyAlert", v)}
          />
        </div>

        <div className="mt-2 border-t border-hairline pt-2">
          <ChipRow<ReportFrequency>
            label="Báo cáo tài chính định kỳ"
            value={settings.notifications.reportFrequency}
            options={[
              { value: "off", label: "Tắt" },
              { value: "daily", label: "Hằng ngày" },
              { value: "weekly", label: "Hằng tuần" },
              { value: "monthly", label: "Hằng tháng" },
            ]}
            onSelect={(v) => updateNotifications("reportFrequency", v)}
          />
        </div>

        <div className="mt-2 rounded-[12px] bg-canvas p-3">
          <p className="mb-2 text-[12px] font-semibold text-ink">
            Khung giờ nhận thông báo
          </p>
          <div className="grid grid-cols-2 gap-2.5">
            <div>
              <label className="mb-1 block text-[11px] text-muted">Từ giờ</label>
              <input
                type="time"
                value={settings.notifications.quietStart}
                onChange={(e) => updateNotifications("quietStart", e.target.value)}
                className="h-9 w-full rounded-[10px] border border-hairline-strong bg-white px-2.5 text-[13px] text-ink outline-none focus:border-rose"
              />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-muted">Đến giờ</label>
              <input
                type="time"
                value={settings.notifications.quietEnd}
                onChange={(e) => updateNotifications("quietEnd", e.target.value)}
                className="h-9 w-full rounded-[10px] border border-hairline-strong bg-white px-2.5 text-[13px] text-ink outline-none focus:border-rose"
              />
            </div>
          </div>
        </div>
      </GroupCard>

      {/* 3. Bảo mật và quyền riêng tư */}
      <GroupCard
        icon="🔐"
        title="3. Bảo mật và quyền riêng tư"
        summary={`${pinIsSet ? "Đã đặt PIN 6 số" : "Chưa đặt PIN"} · ${
          settings.security.biometricEnabled ? "Sinh trắc học bật" : "Sinh trắc học tắt"
        }`}
        open={openGroups.security}
        onToggle={() => toggleGroup("security")}
      >
        <div className="divide-y divide-hairline">
          {/* Đổi mật khẩu */}
          <div className="py-2.5">
            <div className="flex items-center justify-between gap-2">
              <div>
                <p className="text-[13px] font-medium text-ink">Đổi mật khẩu</p>
                <p className="text-[11px] text-muted">
                  Mật khẩu được băm bằng PBKDF2-SHA256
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
                {showPwdForm ? "Đóng" : "Đổi mật khẩu"}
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
                  placeholder="Mật khẩu mới (ít nhất 4 ký tự)"
                  className="h-9 rounded-[10px] border border-hairline-strong bg-white px-3 text-[13px] text-ink outline-none focus:border-rose"
                />
                <input
                  type="password"
                  value={confirmPwd}
                  onChange={(e) => setConfirmPwd(e.target.value)}
                  placeholder="Nhập lại mật khẩu mới"
                  className="h-9 rounded-[10px] border border-hairline-strong bg-white px-3 text-[13px] text-ink outline-none focus:border-rose"
                />
                <button
                  type="button"
                  onClick={() => void handleChangePassword()}
                  className="h-9 rounded-full bg-rose text-[12px] font-semibold text-white"
                >
                  Lưu mật khẩu mới
                </button>
              </div>
            ) : null}
          </div>

          <ToggleRow
            label="Xác thực sinh trắc học (Face ID / Vân tay)"
            hint="Mở nhanh ứng dụng và xác nhận giao dịch trên thiết bị hỗ trợ"
            checked={settings.security.biometricEnabled}
            onToggle={(v) => updateSecurity("biometricEnabled", v)}
          />

          {/* Khóa ứng dụng bằng PIN + PIN giao dịch server */}
          <div className="py-2.5">
            <ToggleRow
              label="Khóa ứng dụng bằng mã PIN"
              hint="Yêu cầu PIN 6 số khi mở lại ứng dụng"
              checked={settings.security.pinLockApp}
              onToggle={(v) => updateSecurity("pinLockApp", v)}
            />
            {settings.security.pinLockApp ? (
              <button
                type="button"
                onClick={triggerAppLock}
                className="mb-1 inline-flex items-center gap-1.5 rounded-full border border-rose/40 bg-rose-tint px-3 py-1 text-[11.5px] font-semibold text-rose-deep"
              >
                🔒 Khóa ứng dụng ngay
              </button>
            ) : null}
            <div className="mt-2 flex items-center justify-between gap-2 rounded-[12px] bg-canvas px-3 py-2.5">
              <div>
                <p className="text-[12px] font-semibold text-ink">
                  Mã PIN giao dịch (máy chủ)
                </p>
                <p className="text-[11px] text-muted">
                  {pinStatusState === "loading"
                    ? "Đang kiểm tra..."
                    : pinIsSet
                      ? "Đã thiết lập PIN 6 số (chuyển tiền, trả góp, nạp heo > 200k)"
                      : "Chưa đặt PIN 6 số cho phiên này"}
                </p>
              </div>
              {pinStatusState === "ready" && !showChangePinForm ? (
                <button
                  type="button"
                  onClick={pinIsSet ? onOpenChangePin : onOpenSetPin}
                  className="shrink-0 rounded-full border border-rose bg-blush-50 px-3 py-1 text-[11.5px] font-semibold text-rose-deep"
                >
                  {pinIsSet ? "Đổi PIN" : "Đặt PIN"}
                </button>
              ) : null}
            </div>
            {showChangePinForm ? pinFormSlot : null}
          </div>

          {/* Quản lý thiết bị đăng nhập */}
          <div className="py-2.5">
            <p className="text-[13px] font-medium text-ink">
              Quản lý thiết bị đăng nhập
            </p>
            <div className="mt-1.5 flex items-center justify-between gap-2 rounded-[12px] bg-canvas px-3 py-2 text-[11.5px]">
              <div>
                <p className="font-semibold text-ink">
                  Trình duyệt hiện tại · Đang hoạt động
                </p>
                <p className="text-muted">
                  {devicesSignedOut
                    ? "Đã đăng xuất toàn bộ thiết bị khác"
                    : "Tài khoản: " + persona.display_name}
                </p>
              </div>
              {!devicesSignedOut ? (
                <button
                  type="button"
                  onClick={() => {
                    setDevicesSignedOut(true);
                    onChange(settings, "Đã đăng xuất các thiết bị khác.");
                  }}
                  className="shrink-0 rounded-full border border-hairline bg-white px-2.5 py-1 text-[11px] font-semibold text-rose-deep"
                >
                  Đăng xuất khác
                </button>
              ) : null}
            </div>
          </div>

          {/* Quản lý phiên đăng nhập */}
          <div className="py-2.5">
            <p className="text-[13px] font-medium text-ink">
              Quản lý phiên đăng nhập
            </p>
            <p className="mt-0.5 text-[11px] text-muted">
              Phiên đang dùng: <strong>{persona.user_id}</strong>
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={onRequestResetSession}
                className="rounded-full border border-hairline-strong bg-white px-3 py-1.5 text-[11.5px] font-semibold text-ink"
              >
                Đặt lại dữ liệu phiên
              </button>
              <button
                type="button"
                onClick={onLogout}
                className="rounded-full border border-danger/40 bg-blush-50 px-3 py-1.5 text-[11.5px] font-semibold text-danger"
              >
                Đăng xuất phiên này
              </button>
            </div>
          </div>

          {/* Quyền truy cập dữ liệu */}
          <ToggleRow
            label="Quyền phân tích dữ liệu ẩn danh"
            hint="Giúp Alune cải thiện độ chính xác cảnh báo lừa đảo & phân loại giao dịch"
            checked={settings.security.dataAnalyticsAccess}
            onToggle={(v) => updateSecurity("dataAnalyticsAccess", v)}
          />
          <ToggleRow
            label="Cá nhân hóa gợi ý tài chính"
            checked={settings.security.personalizationAccess}
            onToggle={(v) => updateSecurity("personalizationAccess", v)}
          />

          {/* Chính sách quyền riêng tư */}
          <div className="pt-2.5">
            <button
              type="button"
              onClick={() => setShowPrivacyModal((v) => !v)}
              className="flex w-full items-center justify-between text-[13px] font-semibold text-rose-deep"
            >
              <span>Chính sách quyền riêng tư</span>
              <span>{showPrivacyModal ? "Thu gọn" : "Xem chi tiết →"}</span>
            </button>
            {showPrivacyModal ? (
              <p className="mt-2 rounded-[12px] bg-canvas p-3 text-[11.5px] leading-relaxed text-muted">
                Alune chỉ lưu dữ liệu tài chính trong phiên làm việc của bạn để phục vụ
                phân tích chi tiêu, cảnh báo lừa đảo và gợi ý tiết kiệm. Mật khẩu được
                băm PBKDF2-SHA256, mã PIN được băm scrypt trên máy chủ và không bao giờ
                chia sẻ cho bên thứ ba.
              </p>
            ) : null}
          </div>
        </div>
      </GroupCard>

      {/* 4. Cài đặt trợ lý AI (Nổi bật) */}
      <GroupCard
        icon="✨"
        title="4. Cài đặt trợ lý AI"
        badge="Nổi bật"
        highlight
        summary={`${aiStyleLabel} · ${
          settings.ai.proactivity === "proactive"
            ? `Chủ động (${settings.ai.proactiveThresholdPct}%)`
            : "Chỉ trả lời khi hỏi"
        } · ${settings.ai.requireActionConfirm ? "Luôn xác nhận hành động" : "Tự động"}`}
        open={openGroups.ai}
        onToggle={() => toggleGroup("ai")}
      >
        <ChipRow<AiStyle>
          label="Phong cách giao tiếp"
          value={settings.ai.style}
          options={[
            { value: "friendly", label: "😊 Thân thiện" },
            { value: "professional", label: "💼 Chuyên nghiệp" },
            { value: "concise", label: "⚡ Ngắn gọn" },
          ]}
          onSelect={(v) => updateAi("style", v)}
        />

        <ChipRow<AiProactivity>
          label="Mức độ chủ động"
          value={settings.ai.proactivity}
          options={[
            { value: "reactive", label: "Chỉ trả lời khi được hỏi" },
            { value: "proactive", label: "Chủ động đưa ra lời khuyên" },
          ]}
          onSelect={(v) => updateAi("proactivity", v)}
        />

        {settings.ai.proactivity === "proactive" ? (
          <div className="my-2 rounded-[12px] border border-rose/25 bg-rose-tint/50 p-3">
            <p className="text-[11.5px] font-bold text-rose-deep">
              🎯 Quy tắc cảnh báo chủ động
            </p>
            <div className="mt-2 grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block text-[11px] text-muted">
                  Danh mục theo dõi
                </label>
                <select
                  value={settings.ai.proactiveCategory}
                  onChange={(e) => updateAi("proactiveCategory", e.target.value)}
                  className="h-9 w-full rounded-[10px] border border-hairline-strong bg-white px-2.5 text-[12px] font-medium text-ink outline-none focus:border-rose"
                >
                  {EXPENSE_CATEGORY_OPTIONS.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-[11px] text-muted">
                  Ngưỡng cảnh báo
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
                      Vượt {pct}% ngân sách
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <p className="mt-2 text-[11px] leading-relaxed text-ink">
              Alune sẽ <strong>chủ động cảnh báo</strong> nếu chi tiêu{" "}
              <strong>{settings.ai.proactiveCategory}</strong> vượt{" "}
              <strong>{settings.ai.proactiveThresholdPct}%</strong> ngân sách tháng,
              thay vì đợi bạn hỏi.
            </p>
          </div>
        ) : null}

        <ChipRow<AiAnalysisFrequency>
          label="Tần suất phân tích"
          value={settings.ai.analysisFrequency}
          options={[
            { value: "daily", label: "Hằng ngày" },
            { value: "weekly", label: "Hằng tuần" },
            { value: "monthly", label: "Hằng tháng" },
          ]}
          onSelect={(v) => updateAi("analysisFrequency", v)}
        />

        <ChipRow<AiPriorityGoal>
          label="Mục tiêu ưu tiên của trợ lý"
          value={settings.ai.priorityGoal}
          options={[
            { value: "save", label: "🐷 Tiết kiệm" },
            { value: "control", label: "📊 Kiểm soát chi tiêu" },
            { value: "debt", label: "🧾 Trả nợ" },
            { value: "invest", label: "📈 Đầu tư" },
          ]}
          onSelect={(v) => updateAi("priorityGoal", v)}
        />

        <div className="mt-2 border-t border-hairline pt-2">
          <p className="mb-1 text-[12px] font-semibold text-ink">
            Quyền truy cập dữ liệu của AI
          </p>
          <div className="divide-y divide-hairline">
            <ToggleRow
              label="Cho phép AI phân tích giao dịch"
              checked={settings.ai.allowTransactions}
              onToggle={(v) => updateAi("allowTransactions", v)}
            />
            <ToggleRow
              label="Cho phép AI phân tích ngân sách"
              checked={settings.ai.allowBudget}
              onToggle={(v) => updateAi("allowBudget", v)}
            />
            <ToggleRow
              label="Cho phép AI phân tích mục tiêu tiết kiệm"
              checked={settings.ai.allowGoals}
              onToggle={(v) => updateAi("allowGoals", v)}
            />
            <ToggleRow
              label="Yêu cầu xác nhận trước khi thực hiện hành động"
              hint="Hỏi lại trước khi AI tạo, sửa hoặc xóa giao dịch, heo đất, trả góp"
              checked={settings.ai.requireActionConfirm}
              onToggle={(v) => updateAi("requireActionConfirm", v)}
            />
          </div>
        </div>

        {/* Lịch sử hội thoại */}
        <div className="mt-2.5 flex items-center justify-between gap-2 rounded-[12px] bg-canvas px-3 py-2.5">
          <div>
            <p className="text-[12.5px] font-semibold text-ink">Lịch sử hội thoại AI</p>
            <p className="text-[11px] text-muted">
              Hiện có {chatCount} phiên trò chuyện đã lưu
            </p>
          </div>
          <div className="flex shrink-0 items-center gap-1.5">
            <Link
              href="/chat"
              className="rounded-full border border-hairline bg-white px-2.5 py-1 text-[11px] font-semibold text-ink"
            >
              Mở chat
            </Link>
            <button
              type="button"
              disabled={chatCount === 0}
              onClick={handleClearAllChats}
              className="rounded-full border border-danger/35 bg-blush-50 px-2.5 py-1 text-[11px] font-semibold text-danger disabled:opacity-40"
            >
              Xóa tất cả
            </button>
          </div>
        </div>
      </GroupCard>

      {/* 5. Cài đặt ngân sách */}
      <GroupCard
        icon="💰"
        title="5. Cài đặt ngân sách"
        summary={`${formatVND(settings.budget.monthlyDefault)}/tháng · Cảnh báo ${
          settings.budget.alertThresholds.length > 0
            ? settings.budget.alertThresholds.map((x) => `${x}%`).join(", ")
            : "tắt"
        }`}
        open={openGroups.budget}
        onToggle={() => toggleGroup("budget")}
      >
        <div className="py-2">
          <label className="mb-1 block text-[12px] font-semibold text-ink">
            Ngân sách mặc định mỗi tháng (VND)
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
                {amt / 1_000_000} triệu
              </button>
            ))}
          </div>
        </div>

        <div className="py-2">
          <p className="mb-1.5 text-[12px] font-semibold text-ink">
            Ngưỡng cảnh báo ngân sách (chọn nhiều)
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
            label="Tự động thiết lập ngân sách tháng mới"
            hint="Áp dụng lại hạn mức mặc định vào ngày 1 hằng tháng"
            checked={settings.budget.autoSetupNextMonth}
            onToggle={(v) => updateBudget("autoSetupNextMonth", v)}
          />
          <ToggleRow
            label="Chuyển ngân sách dư sang tháng sau"
            hint="Cộng dồn phần chưa tiêu hết sang kỳ kế tiếp"
            checked={settings.budget.rolloverUnused}
            onToggle={(v) => updateBudget("rolloverUnused", v)}
          />
        </div>

        <div className="mt-2 border-t border-hairline pt-2.5">
          <p className="mb-1.5 text-[12px] font-semibold text-ink">
            Ưu tiên danh mục chi tiêu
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
                  {cat}
                </button>
              );
            })}
          </div>
        </div>
      </GroupCard>

      {/* 6. Cài đặt hiển thị tài chính */}
      <GroupCard
        icon="👁️"
        title="6. Cài đặt hiển thị tài chính"
        summary={`${
          settings.display.hideBalanceByDefault ? "Ẩn số dư mặc định" : "Hiện số dư"
        } · Ưu tiên ${
          settings.display.primaryBalanceView === "available"
            ? "Ví khả dụng"
            : "Tổng tài sản"
        }`}
        open={openGroups.display}
        onToggle={() => toggleGroup("display")}
      >
        <div className="divide-y divide-hairline">
          <ToggleRow
            label="Ẩn số dư mặc định trên màn hình"
            hint="Che các con số thành •••••• khi mở Ví"
            checked={settings.display.hideBalanceByDefault}
            onToggle={(v) => updateDisplay("hideBalanceByDefault", v)}
          />
          <ToggleRow
            label="Ẩn số tiền trong thông báo"
            hint="Chỉ hiển thị nội dung thông báo, không lộ số tiền cụ thể"
            checked={settings.display.hideAmountInNotifications}
            onToggle={(v) => updateDisplay("hideAmountInNotifications", v)}
          />
        </div>

        <div className="mt-2 border-t border-hairline pt-2">
          <ChipRow<PrimaryBalanceView>
            label="Chế độ hiển thị chính trên Ví"
            value={settings.display.primaryBalanceView}
            options={[
              { value: "available", label: "Số dư ví khả dụng" },
              { value: "total_assets", label: "Tổng tài sản" },
            ]}
            onSelect={(v) => updateDisplay("primaryBalanceView", v)}
          />
        </div>

        <div className="mt-2 border-t border-hairline pt-2">
          <p className="mb-1 text-[12px] font-semibold text-ink">
            Tùy chỉnh mục hiển thị trên Dashboard (Ví)
          </p>
          <div className="divide-y divide-hairline">
            {(
              [
                ["totalAssets", "Thẻ Tổng tài sản & Ví khả dụng"],
                ["dailySpend", "Gợi ý Nên tiêu tối đa mỗi ngày"],
                ["summaryCards", "Thẻ Thu nhập / Chi tiêu tháng"],
                ["upcomingBills", "Hóa đơn sắp đến hạn"],
                ["recentTransactions", "Danh sách giao dịch gần đây"],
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
        title="7. Hỗ trợ và thông tin"
        summary="Trợ giúp · FAQ · Phản hồi · Báo lỗi · v1.0.0"
        open={openGroups.support}
        onToggle={() => toggleGroup("support")}
      >
        {supportNotice ? (
          <p className="mb-2.5 rounded-[12px] bg-success-soft px-3 py-2 text-[12px] font-medium text-success">
            ✓ {supportNotice}
          </p>
        ) : null}

        <div className="grid grid-cols-2 gap-2">
          {(
            [
              ["help", "📖 Trung tâm trợ giúp"],
              ["faq", "❓ Câu hỏi thường gặp"],
              ["feedback", "💬 Gửi phản hồi"],
              ["bug", "🐞 Báo lỗi"],
              ["terms", "📄 Điều khoản sử dụng"],
              ["privacy", "🔒 Chính sách bảo mật"],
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
            <p className="font-bold">Hướng dẫn nhanh Alune</p>
            <ul className="mt-1.5 list-disc space-y-1 pl-4 text-muted">
              <li>
                <strong>Ví:</strong> theo dõi Tổng tài sản, Ví khả dụng và tùy chỉnh hạn
                mức tiêu mỗi ngày.
              </li>
              <li>
                <strong>Hỏi Alune:</strong> chat hoặc dùng giọng nói để hỏi chi tiêu,
                lập kế hoạch mua sắm, quét lừa đảo.
              </li>
              <li>
                <strong>Mục tiêu:</strong> tạo heo đất, nạp/rút linh hoạt và đặt nhắc
                nhở tiết kiệm.
              </li>
            </ul>
          </div>
        ) : null}

        {supportPanel === "faq" ? (
          <div className="mt-3 flex flex-col gap-2">
            {FAQ_ITEMS.map((item) => (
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
              placeholder="Bạn muốn Alune cải thiện thêm tính năng nào?"
              className="w-full rounded-[10px] border border-hairline-strong bg-white p-2.5 text-[12.5px] text-ink outline-none focus:border-rose"
            />
            <button
              type="button"
              disabled={!feedbackText.trim()}
              onClick={() => {
                setFeedbackText("");
                setSupportPanel(null);
                setSupportNotice("Cảm ơn bạn đã gửi phản hồi cho đội ngũ Alune!");
              }}
              className="h-9 rounded-full bg-rose text-[12px] font-semibold text-white disabled:opacity-50"
            >
              Gửi phản hồi
            </button>
          </div>
        ) : null}

        {supportPanel === "bug" ? (
          <div className="mt-3 flex flex-col gap-2 rounded-[12px] bg-canvas p-3">
            <textarea
              rows={3}
              value={bugText}
              onChange={(e) => setBugText(e.target.value)}
              placeholder="Mô tả lỗi bạn gặp phải (màn hình nào, thao tác gì)..."
              className="w-full rounded-[10px] border border-hairline-strong bg-white p-2.5 text-[12.5px] text-ink outline-none focus:border-rose"
            />
            <button
              type="button"
              disabled={!bugText.trim()}
              onClick={() => {
                setBugText("");
                setSupportPanel(null);
                setSupportNotice("Đã ghi nhận báo lỗi. Cảm ơn bạn đã đóng góp!");
              }}
              className="h-9 rounded-full bg-rose text-[12px] font-semibold text-white disabled:opacity-50"
            >
              Gửi báo lỗi
            </button>
          </div>
        ) : null}

        {supportPanel === "terms" ? (
          <p className="mt-3 rounded-[12px] bg-canvas p-3 text-[11.5px] leading-relaxed text-muted">
            Alune là trợ lý tài chính AI hỗ trợ quản lý chi tiêu cá nhân, dự báo dòng
            tiền và cảnh báo rủi ro lừa đảo. Các đề xuất tài chính mang tính tham khảo
            hỗ trợ quyết định; người dùng luôn giữ toàn quyền xác nhận trước mọi thao
            tác.
          </p>
        ) : null}

        {supportPanel === "privacy" ? (
          <p className="mt-3 rounded-[12px] bg-canvas p-3 text-[11.5px] leading-relaxed text-muted">
            Mọi cài đặt cá nhân, lịch sử chat và hồ sơ của bạn được lưu tách biệt theo
            từng tài khoản. Bạn có thể tắt quyền phân tích AI hoặc xóa toàn bộ lịch sử
            trò chuyện bất kỳ lúc nào ngay trong mục 4.
          </p>
        ) : null}

        <div className="mt-3 flex items-center justify-between border-t border-hairline pt-2.5 text-[11.5px] text-muted">
          <span>Phiên bản ứng dụng</span>
          <span className="font-semibold text-ink">Alune v1.0.0 · Hackathon 2026</span>
        </div>
      </GroupCard>

      <button
        type="button"
        onClick={() => {
          const defaults = resetAppSettings(persona.user_id);
          onChange(defaults, "Đã khôi phục toàn bộ 7 nhóm cài đặt về mặc định.");
        }}
        className="inline-flex h-10 w-full items-center justify-center rounded-full border border-hairline-strong bg-white text-[12.5px] font-semibold text-muted hover:text-ink"
      >
        ↺ Khôi phục cài đặt mặc định
      </button>
    </div>
  );
}
