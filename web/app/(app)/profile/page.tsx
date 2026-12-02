"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import { HomeBackButton } from "@/components/HomeBackButton";
import { PinPad } from "@/components/PinPad";
import { SettingsAccordion } from "@/components/profile/SettingsAccordion";
import { resetOverlay } from "@/lib/actions";
import { getPinStatus, resetSession, setPin } from "@/lib/api";
import { loadFestiveSettings, saveFestiveSettings } from "@/lib/festive";
import {
  CURRENCY_OPTIONS,
  EXPENSE_CATEGORY_OPTIONS,
  GOAL_OPTIONS,
  getUserProfile,
  INCOME_CYCLE_OPTIONS,
  INCOME_SOURCE_OPTIONS,
  OCCUPATION_OPTIONS,
  saveUserProfile,
  type UserProfile,
} from "@/lib/profile";
import { setPersonaId, usePersona } from "@/lib/session";
import {
  loadAppSettings,
  saveAppSettings,
  type AppSettings,
} from "@/lib/settings";
import type { Persona } from "@/lib/types";
import { useResource } from "@/lib/useResource";

import { t } from "@/lib/i18n";
import { serverText } from "@/lib/serverText";
export default function ProfilePage() {
  const session = usePersona();
  const router = useRouter();

  useEffect(() => {
    if (session.status === "none") {
      router.replace("/");
    }
  }, [session.status, router]);

  if (session.status !== "ready") {
    return (
      <div className="flex flex-1 items-center justify-center bg-canvas text-sm text-muted">
        {t("Đang tải...", "Loading...")}
      </div>
    );
  }

  return <ProfileContent key={session.persona.persona_id} persona={session.persona} />;
}

function ProfileContent({ persona }: { persona: Persona }) {
  const router = useRouter();
  const [editing, setEditing] = useState(false);
  const [showProfileDetails, setShowProfileDetails] = useState(false);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [confirmKind, setConfirmKind] = useState<"save" | "reset" | null>(null);
  const [profile, setProfile] = useState<UserProfile>(() =>
    getUserProfile(persona.persona_id),
  );
  const [settings, setSettings] = useState<AppSettings>(() =>
    loadAppSettings(persona.user_id),
  );

  function handleSettingsChange(next: AppSettings, toast?: string) {
    setSettings(next);
    saveAppSettings(persona.user_id, next);
    if (toast) {
      setSavedNotice(toast);
      setTimeout(() => setSavedNotice(null), 2500);
    }
  }
  // Mã PIN giao dịch trên server (/api/session/pin)
  const [pinTick, setPinTick] = useState(0);
  const pinStatus = useResource(`${persona.user_id}:pin:${pinTick}`, () =>
    getPinStatus(persona.user_id),
  );
  const pinIsSet = pinStatus.status === "ready" ? pinStatus.data.pin_set : false;

  const [showPinPad, setShowPinPad] = useState(false);
  const [showChangePinForm, setShowChangePinForm] = useState(false);
  const [currentPin, setCurrentPin] = useState("");
  const [newPin, setNewPin] = useState("");
  const [confirmNewPin, setConfirmNewPin] = useState("");
  const [pinBusy, setPinBusy] = useState(false);
  const [pinErr, setPinErr] = useState<string | null>(null);

  const closePinPad = useCallback(() => {
    setShowPinPad(false);
    setPinErr(null);
  }, []);

  async function handleSetFirstPin(pin: string) {
    setPinBusy(true);
    setPinErr(null);
    try {
      await setPin(persona.user_id, pin);
      setPinTick((t) => t + 1);
      setShowPinPad(false);
      setSavedNotice(t("Đã đặt mã PIN giao dịch thành công trên máy chủ.", "Your transaction PIN was set on the server."));
      setTimeout(() => setSavedNotice(null), 3500);
    } catch (err) {
      setPinErr(err instanceof Error ? err.message : "Không đặt được mã PIN.");
    } finally {
      setPinBusy(false);
    }
  }

  async function handleChangePin() {
    setPinErr(null);
    if (newPin !== confirmNewPin) {
      setPinErr(t("Mã PIN mới nhập lại không khớp.", "The new PINs do not match."));
      return;
    }
    setPinBusy(true);
    try {
      await setPin(persona.user_id, newPin, currentPin);
      setCurrentPin("");
      setNewPin("");
      setConfirmNewPin("");
      setShowChangePinForm(false);
      setPinTick((t) => t + 1);
      setSavedNotice(t("Đã đổi mã PIN giao dịch thành công trên máy chủ.", "Your transaction PIN was changed on the server."));
      setTimeout(() => setSavedNotice(null), 3500);
    } catch (err) {
      setPinErr(err instanceof Error ? err.message : "Không đổi được mã PIN.");
    } finally {
      setPinBusy(false);
    }
  }

  function toggleItem(
    field: "incomeSources" | "expenseCategories" | "goals",
    value: string,
  ) {
    setProfile((prev) => {
      const list = prev[field];
      const next = list.includes(value)
        ? list.filter((x) => x !== value)
        : [...list, value];
      return { ...prev, [field]: next };
    });
  }

  function handleSave() {
    setConfirmKind("save");
  }

  function executeConfirm() {
    if (confirmKind === "save") {
      saveUserProfile(persona.persona_id, {
        ...profile,
        onboarded: true,
      });
      const currentFestive = loadFestiveSettings();
      saveFestiveSettings({
        ...currentFestive,
        birthday: profile.birthday ?? "",
      });
      setEditing(false);
      setSavedNotice(t("Đã lưu thay đổi thông tin cá nhân.", "Your profile changes were saved."));
    } else if (confirmKind === "reset") {
      resetOverlay(persona.user_id);
      resetSession(persona.user_id)
        .then(() => setPinTick((t) => t + 1))
        .catch(() => undefined);
      setSavedNotice(t("Đã đặt lại toàn bộ dữ liệu mô phỏng về trạng thái ban đầu.", "All simulated data was reset to the original state."));
    }
    setConfirmKind(null);
    setTimeout(() => setSavedNotice(null), 3000);
  }

  function handleLogout() {
    setPersonaId(null);
    router.push("/");
  }

  const displayOcc =
    profile.occupation === "Khác" && profile.occupationCustom.trim()
      ? profile.occupationCustom.trim()
      : serverText(profile.occupation) || t("Chưa cập nhật", "Not set");

  return (
    <div className="flex-1 overflow-y-auto bg-canvas px-4 pb-8 pt-6">
      {/* Header */}
      <div className="mb-4 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <HomeBackButton />
          <h1 className="font-display text-[20px] font-bold text-ink">
            {settings.general.language === "en"
              ? "Account & Settings"
              : "Tài khoản & Cài đặt"}
          </h1>
        </div>

        {editing ? (
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => {
                setProfile(getUserProfile(persona.persona_id));
                setEditing(false);
              }}
              className="inline-flex h-9 items-center rounded-full border border-hairline bg-white px-3 text-[13px] font-medium text-muted"
            >
              {t("Hủy", "Cancel")}
            </button>
            <button
              type="button"
              onClick={handleSave}
              className="inline-flex h-9 items-center rounded-full bg-rose px-4 text-[13px] font-semibold text-white"
            >
              {t("Lưu", "Save")}
            </button>
          </div>
        ) : null}
      </div>

      {savedNotice ? (
        <p className="mb-3 rounded-[14px] bg-success-soft px-4 py-2.5 text-[13px] text-success">
          {savedNotice}
        </p>
      ) : null}

      <div className="flex flex-col gap-3">
        {/* Thẻ hồ sơ tóm tắt */}
        <section className="rounded-[18px] border border-hairline bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between gap-3">
            <div className="flex min-w-0 items-center gap-3">
              <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-blush-100 font-display text-[20px] font-bold text-rose-deep">
                {persona.avatar}
              </span>
              <div className="min-w-0">
                <p className="truncate font-display text-[17px] font-bold text-ink">
                  {profile.nickname || persona.display_name}
                </p>
                <p className="truncate text-[12px] text-muted">
                  {displayOcc} · {settings.general.currency}
                </p>
              </div>
            </div>
            <div className="flex shrink-0 items-center gap-1.5">
              <button
                type="button"
                onClick={() => setShowProfileDetails((v) => !v)}
                className="rounded-full border border-hairline bg-canvas px-3 py-1.5 text-[11.5px] font-semibold text-ink"
              >
                {settings.general.language === "en"
                  ? showProfileDetails
                    ? "Hide"
                    : "Profile"
                  : showProfileDetails
                    ? "Ẩn hồ sơ"
                    : "Hồ sơ"}
              </button>
              {!editing ? (
                <button
                  type="button"
                  onClick={() => {
                    setSavedNotice(null);
                    setShowProfileDetails(true);
                    setEditing(true);
                  }}
                  className="rounded-full bg-rose px-3 py-1.5 text-[11.5px] font-semibold text-white"
                >
                  {settings.general.language === "en" ? "Edit" : "Sửa"}
                </button>
              ) : null}
            </div>
          </div>
        </section>

        {showProfileDetails || editing ? (
          <>
        {/* 1. Thông tin cơ bản */}
        <section className="rounded-[18px] border border-hairline bg-white p-4 shadow-sm">
          <h2 className="mb-3 text-[15px] font-bold text-ink">
            {t("1. Thông tin cơ bản", "1. Basic info")}
          </h2>

          {!editing ? (
            <dl className="grid grid-cols-2 gap-y-2.5 text-[13px]">
              <dt className="text-muted">{t("Biệt danh", "Nickname")}</dt>
              <dd className="text-right font-semibold text-ink">
                {profile.nickname || persona.display_name}
              </dd>
              <dt className="text-muted">{t("Độ tuổi", "Age")}</dt>
              <dd className="text-right font-medium text-ink">
                {profile.age || t("Chưa nhập", "Not set")}
              </dd>
              <dt className="text-muted">{t("Ngày sinh nhật", "Birthday")}</dt>
              <dd className="text-right font-medium text-ink">
                {profile.birthday
                  ? profile.birthday.split("-").reverse().join("/")
                  : t("Chưa nhập", "Not set")}
              </dd>
              <dt className="text-muted">{t("Nghề nghiệp", "Occupation")}</dt>
              <dd className="text-right font-medium text-ink">{displayOcc}</dd>
              <dt className="text-muted">{t("Đơn vị tiền tệ", "Currency")}</dt>
              <dd className="text-right font-semibold text-rose-deep">
                {profile.currency || "VND"}
              </dd>
            </dl>
          ) : (
            <div className="flex flex-col gap-3">
              <div>
                <label className="mb-1 block text-[12px] font-medium text-muted">
                  {t("Biệt danh", "Nickname")}
                </label>
                <input
                  type="text"
                  value={profile.nickname}
                  onChange={(e) =>
                    setProfile({ ...profile, nickname: e.target.value })
                  }
                  className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <label className="mb-1 block text-[12px] font-medium text-muted">
                  {t("Độ tuổi (có thể để trống)", "Age (optional)")}
                </label>
                <input
                  type="number"
                  value={profile.age}
                  onChange={(e) => setProfile({ ...profile, age: e.target.value })}
                  className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <label className="mb-1 block text-[12px] font-medium text-muted">
                  🎂 {t("Ngày sinh nhật (tự bật hiệu ứng sinh nhật)", "Birthday (auto birthday effect)")}
                </label>
                <input
                  type="date"
                  value={profile.birthday ?? ""}
                  onChange={(e) => setProfile({ ...profile, birthday: e.target.value })}
                  className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-[12px] font-medium text-muted">
                  {t("Nghề nghiệp (tích chọn)", "Occupation (pick one)")}
                </label>
                <div className="flex flex-wrap gap-1.5">
                  {OCCUPATION_OPTIONS.map((occ) => (
                    <button
                      key={occ}
                      type="button"
                      onClick={() => setProfile({ ...profile, occupation: occ })}
                      className={`rounded-full border px-3 py-1.5 text-[12px] font-medium ${
                        profile.occupation === occ
                          ? "border-rose bg-rose text-white"
                          : "border-hairline bg-blush-50 text-ink"
                      }`}
                    >
                      {serverText(occ)}
                    </button>
                  ))}
                </div>
                {profile.occupation === "Khác" ? (
                  <input
                    type="text"
                    value={profile.occupationCustom}
                    onChange={(e) =>
                      setProfile({ ...profile, occupationCustom: e.target.value })
                    }
                    placeholder={t("Nhập nghề nghiệp", "Your occupation")}
                    className="mt-2 h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
                  />
                ) : null}
              </div>

              <div>
                <label className="mb-1.5 block text-[12px] font-medium text-muted">
                  {t("Đơn vị tiền tệ (tích chọn)", "Currency (pick one)")}
                </label>
                <div className="grid grid-cols-3 gap-2">
                  {CURRENCY_OPTIONS.map((cur) => (
                    <button
                      key={cur}
                      type="button"
                      onClick={() => setProfile({ ...profile, currency: cur })}
                      className={`rounded-[12px] border py-2 text-[12px] font-semibold ${
                        profile.currency === cur
                          ? "border-rose bg-rose text-white"
                          : "border-hairline bg-blush-50 text-ink"
                      }`}
                    >
                      {cur}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}
        </section>

        {/* 2. Thu nhập */}
        <section className="rounded-[18px] border border-hairline bg-white p-4 shadow-sm">
          <h2 className="mb-3 text-[15px] font-bold text-ink">{t("2. Thu nhập", "2. Income")}</h2>

          {!editing ? (
            <div className="flex flex-col gap-2 text-[13px]">
              <div className="flex justify-between">
                <span className="text-muted">{t("Thu nhập TB/tháng", "Avg. monthly income")}</span>
                <span className="font-semibold text-ink">
                  {profile.monthlyIncome
                    ? `${Number(profile.monthlyIncome).toLocaleString("vi-VN")} ${profile.currency}`
                    : t("Chưa nhập", "Not set")}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted">{t("Chu kỳ nhận tiền", "Pay cycle")}</span>
                <span className="font-medium text-ink">
                  {serverText(profile.incomeCycle) || t("Chưa chọn", "Not selected")}
                </span>
              </div>
              <div>
                <span className="mb-1.5 block text-muted">{t("Nguồn thu nhập:", "Income sources:")}</span>
                <div className="flex flex-wrap gap-1.5">
                  {profile.incomeSources.length > 0 ? (
                    profile.incomeSources.map((s) => (
                      <span
                        key={s}
                        className="rounded-full bg-blush-50 px-3 py-1 text-[12px] font-medium text-rose-deep"
                      >
                        {serverText(s)}
                      </span>
                    ))
                  ) : (
                    <span className="text-muted">{t("Chưa chọn", "Not selected")}</span>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div className="flex flex-col gap-3">
              <div>
                <label className="mb-1 block text-[12px] font-medium text-muted">
                  {t("Thu nhập trung bình mỗi tháng", "Average monthly income")} ({profile.currency})
                </label>
                <input
                  type="number"
                  value={profile.monthlyIncome}
                  onChange={(e) =>
                    setProfile({ ...profile, monthlyIncome: e.target.value })
                  }
                  className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-[12px] font-medium text-muted">
                  {t("Nguồn thu nhập (tích chọn nhiều)", "Income sources (pick any)")}
                </label>
                <div className="flex flex-wrap gap-1.5">
                  {INCOME_SOURCE_OPTIONS.map((src) => {
                    const active = profile.incomeSources.includes(src);
                    return (
                      <button
                        key={src}
                        type="button"
                        onClick={() => toggleItem("incomeSources", src)}
                        className={`rounded-full border px-3 py-1.5 text-[12px] font-medium ${
                          active
                            ? "border-rose bg-rose text-white"
                            : "border-hairline bg-blush-50 text-ink"
                        }`}
                      >
                        {active ? "✓ " : ""}
                        {serverText(src)}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <label className="mb-1.5 block text-[12px] font-medium text-muted">
                  {t("Chu kỳ nhận tiền (tích chọn)", "Pay cycle (pick one)")}
                </label>
                <div className="grid grid-cols-3 gap-2">
                  {INCOME_CYCLE_OPTIONS.map((cycle) => (
                    <button
                      key={cycle}
                      type="button"
                      onClick={() => setProfile({ ...profile, incomeCycle: cycle })}
                      className={`rounded-[12px] border py-2 text-[12px] font-semibold ${
                        profile.incomeCycle === cycle
                          ? "border-rose bg-rose text-white"
                          : "border-hairline bg-blush-50 text-ink"
                      }`}
                    >
                      {serverText(cycle)}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}
        </section>

        {/* 3. Chi tiêu */}
        <section className="rounded-[18px] border border-hairline bg-white p-4 shadow-sm">
          <h2 className="mb-3 text-[15px] font-bold text-ink">{t("3. Chi tiêu", "3. Spending")}</h2>

          {!editing ? (
            profile.expenseCategories.length > 0 ? (
              <div className="flex flex-col gap-2 text-[13px]">
                {profile.expenseCategories.map((cat) => {
                  const budget = profile.categoryBudgets[cat];
                  return (
                    <div
                      key={cat}
                      className="flex items-center justify-between border-b border-hairline pb-1.5 last:border-b-0 last:pb-0"
                    >
                      <span className="font-medium text-ink">{serverText(cat)}</span>
                      <span className="text-muted">
                        {budget
                          ? `${Number(budget).toLocaleString("vi-VN")} ${profile.currency}`
                          : t("Chưa đặt ngân sách", "No budget set")}
                      </span>
                    </div>
                  );
                })}
              </div>
            ) : (
              <p className="text-[13px] text-muted">{t("Chưa chọn danh mục chi tiêu.", "No spending categories selected.")}</p>
            )
          ) : (
            <div className="flex flex-col gap-3">
              <div>
                <label className="mb-1.5 block text-[12px] font-medium text-muted">
                  {t("Danh mục chi tiêu thường xuyên (tích chọn)", "Regular spending categories (pick any)")}
                </label>
                <div className="flex flex-wrap gap-1.5">
                  {EXPENSE_CATEGORY_OPTIONS.map((cat) => {
                    const active = profile.expenseCategories.includes(cat);
                    return (
                      <button
                        key={cat}
                        type="button"
                        onClick={() => toggleItem("expenseCategories", cat)}
                        className={`rounded-full border px-3 py-1.5 text-[12px] font-medium ${
                          active
                            ? "border-rose bg-rose text-white"
                            : "border-hairline bg-blush-50 text-ink"
                        }`}
                      >
                        {active ? "✓ " : ""}
                        {serverText(cat)}
                      </button>
                    );
                  })}
                </div>
              </div>

              {profile.expenseCategories.length > 0 ? (
                <div className="flex flex-col gap-2 border-t border-hairline pt-2.5">
                  <p className="text-[12px] font-medium text-muted">
                    {t("Ngân sách dự kiến", "Planned budget")} ({profile.currency}):
                  </p>
                  {profile.expenseCategories.map((cat) => (
                    <div key={cat} className="flex items-center justify-between gap-2">
                      <span className="text-[13px] text-ink">{cat}</span>
                      <input
                        type="number"
                        value={profile.categoryBudgets[cat] ?? ""}
                        onChange={(e) =>
                          setProfile({
                            ...profile,
                            categoryBudgets: {
                              ...profile.categoryBudgets,
                              [cat]: e.target.value,
                            },
                          })
                        }
                        placeholder={t("Nhập ngân sách", "Budget")}
                        className="h-9 w-36 rounded-[10px] border border-hairline-strong bg-canvas px-2.5 text-right text-[12px] text-ink outline-none focus:border-rose"
                      />
                    </div>
                  ))}
                </div>
              ) : null}
            </div>
          )}
        </section>

        {/* 4. Mục tiêu tài chính */}
        <section className="rounded-[18px] border border-hairline bg-white p-4 shadow-sm">
          <h2 className="mb-3 text-[15px] font-bold text-ink">
            {t("4. Mục tiêu tài chính", "4. Financial goals")}
          </h2>

          {!editing ? (
            <div className="flex flex-col gap-2 text-[13px]">
              <div className="flex flex-wrap gap-1.5">
                {profile.goals.length > 0 ? (
                  profile.goals.map((g) => (
                    <span
                      key={g}
                      className="rounded-full bg-blush-50 px-3 py-1 text-[12px] font-medium text-rose-deep"
                    >
                      {serverText(g)}
                    </span>
                  ))
                ) : (
                  <span className="text-muted">{t("Chưa chọn mục tiêu", "No goals selected")}</span>
                )}
              </div>
              <div className="mt-1 flex justify-between">
                <span className="text-muted">{t("Số tiền muốn tiết kiệm", "Amount to save")}</span>
                <span className="font-semibold text-ink">
                  {profile.goalAmount
                    ? `${Number(profile.goalAmount).toLocaleString("vi-VN")} ${profile.currency}`
                    : t("Chưa nhập", "Not set")}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted">{t("Thời hạn đạt mục tiêu", "Target date")}</span>
                <span className="font-medium text-ink">
                  {profile.goalDeadline || t("Chưa đặt", "Not set")}
                </span>
              </div>
            </div>
          ) : (
            <div className="flex flex-col gap-3">
              <div>
                <label className="mb-1.5 block text-[12px] font-medium text-muted">
                  {t("Mục tiêu (tích chọn nhiều)", "Goals (pick any)")}
                </label>
                <div className="flex flex-wrap gap-1.5">
                  {GOAL_OPTIONS.map((goal) => {
                    const active = profile.goals.includes(goal);
                    return (
                      <button
                        key={goal}
                        type="button"
                        onClick={() => toggleItem("goals", goal)}
                        className={`rounded-full border px-3 py-1.5 text-[12px] font-medium ${
                          active
                            ? "border-rose bg-rose text-white"
                            : "border-hairline bg-blush-50 text-ink"
                        }`}
                      >
                        {active ? "✓ " : ""}
                        {serverText(goal)}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <label className="mb-1 block text-[12px] font-medium text-muted">
                  {t("Số tiền muốn tiết kiệm", "Amount to save")} ({profile.currency})
                </label>
                <input
                  type="number"
                  value={profile.goalAmount}
                  onChange={(e) =>
                    setProfile({ ...profile, goalAmount: e.target.value })
                  }
                  className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <label className="mb-1 block text-[12px] font-medium text-muted">
                  {t("Thời hạn đạt mục tiêu", "Target date")}
                </label>
                <input
                  type="date"
                  value={profile.goalDeadline}
                  onChange={(e) =>
                    setProfile({ ...profile, goalDeadline: e.target.value })
                  }
                  className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
                />
              </div>
            </div>
          )}
        </section>
          </>
        ) : null}

        {/* 7 nhóm cài đặt */}
        <SettingsAccordion
          persona={persona}
          settings={settings}
          onChange={handleSettingsChange}
          pinStatusState={pinStatus.status}
          pinIsSet={pinIsSet}
          onOpenSetPin={() => {
            setPinErr(null);
            setShowPinPad(true);
          }}
          onOpenChangePin={() => {
            setPinErr(null);
            setShowChangePinForm(true);
          }}
          showChangePinForm={showChangePinForm}
          onRequestResetSession={() => setConfirmKind("reset")}
          onLogout={handleLogout}
          pinFormSlot={
            <div className="mt-3 flex flex-col gap-2.5 border-t border-hairline pt-3">
              <div>
                <label className="mb-1 block text-[12px] font-medium text-muted">
                  {t("Mã PIN hiện tại (6 chữ số)", "Current PIN (6 digits)")}
                </label>
                <input
                  type="password"
                  inputMode="numeric"
                  maxLength={6}
                  value={currentPin}
                  disabled={pinBusy}
                  onChange={(e) =>
                    setCurrentPin(e.target.value.replace(/\D/g, "").slice(0, 6))
                  }
                  placeholder="••••••"
                  className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[15px] tracking-[0.3em] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <label className="mb-1 block text-[12px] font-medium text-muted">
                  {t("Mã PIN mới (6 chữ số, tránh dãy dễ đoán như 123456)", "New PIN (6 digits, avoid easy ones like 123456)")}
                </label>
                <input
                  type="password"
                  inputMode="numeric"
                  maxLength={6}
                  value={newPin}
                  disabled={pinBusy}
                  onChange={(e) =>
                    setNewPin(e.target.value.replace(/\D/g, "").slice(0, 6))
                  }
                  placeholder="••••••"
                  className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[15px] tracking-[0.3em] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <label className="mb-1 block text-[12px] font-medium text-muted">
                  {t("Nhập lại mã PIN mới", "Repeat the new PIN")}
                </label>
                <input
                  type="password"
                  inputMode="numeric"
                  maxLength={6}
                  value={confirmNewPin}
                  disabled={pinBusy}
                  onChange={(e) =>
                    setConfirmNewPin(e.target.value.replace(/\D/g, "").slice(0, 6))
                  }
                  placeholder="••••••"
                  className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[15px] tracking-[0.3em] text-ink outline-none focus:border-rose"
                />
              </div>

              {pinErr ? (
                <p role="alert" className="text-[12px] font-medium text-danger">
                  {pinErr}
                </p>
              ) : null}

              <div className="mt-1 grid grid-cols-2 gap-2">
                <button
                  type="button"
                  disabled={pinBusy}
                  onClick={() => {
                    setShowChangePinForm(false);
                    setCurrentPin("");
                    setNewPin("");
                    setConfirmNewPin("");
                    setPinErr(null);
                  }}
                  className="h-10 rounded-full border border-hairline-strong bg-white text-[13px] font-semibold text-muted"
                >
                  {t("Hủy", "Cancel")}
                </button>
                <button
                  type="button"
                  disabled={
                    pinBusy ||
                    currentPin.length !== 6 ||
                    newPin.length !== 6 ||
                    confirmNewPin.length !== 6
                  }
                  onClick={() => void handleChangePin()}
                  className="h-10 rounded-full bg-rose text-[13px] font-semibold text-white disabled:opacity-50"
                >
                  {pinBusy ? "Đang lưu..." : "Lưu mã PIN"}
                </button>
              </div>
            </div>
          }
        />

        {/* Logout */}
        <button
          type="button"
          onClick={handleLogout}
          className="mt-1 inline-flex h-11 w-full items-center justify-center rounded-full border border-hairline-strong bg-white text-[14px] font-semibold text-danger"
        >
          {settings.general.language === "en"
            ? "Sign out / Switch account"
            : "Đăng xuất / Đổi tài khoản"}
        </button>
      </div>

      <ConfirmDialog
        open={confirmKind !== null}
        title={
          confirmKind === "reset"
            ? t("Xác nhận đặt lại dữ liệu?", "Reset all data?")
            : t("Xác nhận lưu thông tin cá nhân?", "Save your profile?")
        }
        description={
          confirmKind === "reset"
            ? t(
                "Toàn bộ giao dịch tự ghi, chỉnh sửa/xóa, heo đất và chuyển khoản mô phỏng sẽ quay về trạng thái gốc.",
                "All recorded, edited or deleted transactions, piggy banks and simulated transfers go back to the original state.",
              )
            : t("Lưu các thay đổi hồ sơ tài chính cá nhân của bạn?", "Save the changes to your financial profile?")
        }
        confirmLabel={confirmKind === "reset" ? t("Đặt lại", "Reset") : t("Lưu thay đổi", "Save changes")}
        tone={confirmKind === "reset" ? "danger" : "primary"}
        onConfirm={executeConfirm}
        onCancel={() => setConfirmKind(null)}
      />

      {showPinPad ? (
        <PinPad
          mode="set"
          summary={t("Đặt mã PIN demo 6 số cho phiên hiện tại", "Set a 6-digit demo PIN for this session")}
          busy={pinBusy}
          error={pinErr}
          onSubmit={(pin) => void handleSetFirstPin(pin)}
          onCancel={closePinPad}
        />
      ) : null}
    </div>
  );
}
