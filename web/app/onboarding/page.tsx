"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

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
import { usePersona } from "@/lib/session";
import type { Persona } from "@/lib/types";

import { t } from "@/lib/i18n";
import { serverText } from "@/lib/serverText";
const STEP_TITLES = [
  "Thông tin cơ bản",
  "Thu nhập",
  "Chi tiêu",
  "Mục tiêu tài chính",
] as const;

export default function OnboardingPage() {
  const session = usePersona();
  const router = useRouter();

  useEffect(() => {
    if (session.status === "none") {
      router.replace("/");
    }
  }, [session.status, router]);

  if (session.status !== "ready") {
    return (
      <div className="flex flex-1 items-center justify-center text-sm text-muted">
        {t("Đang tải...", "Loading...")}
      </div>
    );
  }

  return <OnboardingContent key={session.persona.persona_id} persona={session.persona} />;
}

function OnboardingContent({ persona }: { persona: Persona }) {
  const router = useRouter();
  const [step, setStep] = useState(1);
  const [profile, setProfile] = useState<UserProfile>(() => {
    const existing = getUserProfile(persona.persona_id);
    return {
      ...existing,
      nickname: existing.nickname || persona.display_name,
    };
  });

  const personaId = persona.persona_id;

  function toggleArrayItem(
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

  function handleFinish() {
    saveUserProfile(personaId, {
      ...profile,
      onboarded: true,
    });
    if (profile.birthday) {
      const currentFestive = loadFestiveSettings();
      saveFestiveSettings({
        ...currentFestive,
        birthday: profile.birthday,
      });
    }
    router.push("/wallet");
  }

  return (
    <div className="flex flex-1 flex-col overflow-y-auto bg-canvas px-5 pb-8 pt-8 md:max-w-[560px] md:px-8 md:m-auto md:max-h-[calc(100dvh-3rem)] md:w-full md:flex-none md:rounded-[32px] md:border md:border-hairline-strong md:shadow-lg">
      {/* Progress */}
      <div className="mb-6">
        <div className="mb-2 flex items-center justify-between text-[12px]">
          <span className="font-semibold text-rose-deep">
            {t("Bước", "Step")} {step} / 4
          </span>
          <span className="text-muted">{serverText(STEP_TITLES[step - 1])}</span>
        </div>
        <div className="grid grid-cols-4 gap-1.5">
          {[1, 2, 3, 4].map((idx) => (
            <div
              key={idx}
              className={`h-1.5 rounded-full transition-colors ${
                idx <= step ? "bg-rose" : "bg-blush-100"
              }`}
            />
          ))}
        </div>
      </div>

      {/* Step Content */}
      <div className="flex-1 rounded-[24px] border border-hairline bg-white p-5 shadow-sm">
        {step === 1 ? (
          <div className="flex flex-col gap-4">
            <div>
              <h1 className="font-display text-[22px] font-bold text-ink">
                {t("Thông tin cơ bản", "Basic info")}
              </h1>
              <p className="mt-1 text-[13px] text-muted">
                {t("Giúp Alune xưng hô thân thiện và hiểu đặc điểm dòng tiền của bạn.", "Helps Alune address you warmly and understand your cash flow.")}
              </p>
            </div>

            <div>
              <label className="mb-1.5 block text-[13px] font-medium text-ink">
                {t("Biệt danh muốn được gọi", "What should we call you?")}
              </label>
              <input
                type="text"
                value={profile.nickname}
                onChange={(e) =>
                  setProfile({ ...profile, nickname: e.target.value })
                }
                placeholder={t("Ví dụ: Minh, Mèo, Ken...", "e.g. Minh, Ken...")}
                className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
              />
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <label className="text-[13px] font-medium text-ink">
                  {t("Độ tuổi", "Age")} <span className="font-normal text-muted">{t("(có thể bỏ qua)", "(optional)")}</span>
                </label>
              </div>
              <input
                type="number"
                min={10}
                max={99}
                value={profile.age}
                onChange={(e) => setProfile({ ...profile, age: e.target.value })}
                placeholder={t("Ví dụ: 20", "e.g. 20")}
                className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-[13px] font-medium text-ink">
                🎂 {t("Ngày sinh", "Birthday")}{" "}
                <span className="font-normal text-muted">
                  {t("(có thể bỏ qua)", "(optional)")}
                </span>
              </label>
              <input
                type="date"
                value={profile.birthday ?? ""}
                onChange={(e) => setProfile({ ...profile, birthday: e.target.value })}
                className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
              />
            </div>

            <div>
              <label className="mb-2 block text-[13px] font-medium text-ink">
                {t("Nghề nghiệp / tình trạng công việc", "Occupation / work status")}
              </label>
              <div className="flex flex-wrap gap-2">
                {OCCUPATION_OPTIONS.map((occ) => {
                  const selected = profile.occupation === occ;
                  return (
                    <button
                      key={occ}
                      type="button"
                      onClick={() => setProfile({ ...profile, occupation: occ })}
                      className={`rounded-full border px-3.5 py-2 text-[13px] font-medium transition-colors ${
                        selected
                          ? "border-rose bg-rose text-white"
                          : "border-hairline bg-blush-50 text-ink"
                      }`}
                    >
                      {serverText(occ)}
                    </button>
                  );
                })}
              </div>
              {profile.occupation === "Khác" ? (
                <input
                  type="text"
                  value={profile.occupationCustom}
                  onChange={(e) =>
                    setProfile({ ...profile, occupationCustom: e.target.value })
                  }
                  placeholder={t("Nhập nghề nghiệp của bạn", "Your occupation")}
                  className="mt-2.5 h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
                />
              ) : null}
            </div>

            <div>
              <label className="mb-2 block text-[13px] font-medium text-ink">
                {t("Đơn vị tiền tệ", "Currency")}
              </label>
              <div className="grid grid-cols-3 gap-2">
                {CURRENCY_OPTIONS.map((cur) => {
                  const selected = profile.currency === cur;
                  return (
                    <button
                      key={cur}
                      type="button"
                      onClick={() => setProfile({ ...profile, currency: cur })}
                      className={`rounded-[14px] border py-2.5 text-[13px] font-semibold transition-colors ${
                        selected
                          ? "border-rose bg-rose text-white"
                          : "border-hairline bg-blush-50 text-ink"
                      }`}
                    >
                      {cur}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        ) : step === 2 ? (
          <div className="flex flex-col gap-4">
            <div>
              <h1 className="font-display text-[22px] font-bold text-ink">
                {t("Thu nhập", "Income")}
              </h1>
              <p className="mt-1 text-[13px] text-muted">
                {t("Cho Alune biết mức thu nhập và chu kỳ nhận tiền của bạn.", "Tell Alune your income and how often you get paid.")}
              </p>
            </div>

            <div>
              <label className="mb-1.5 block text-[13px] font-medium text-ink">
                {t("Thu nhập trung bình mỗi tháng", "Average monthly income")} ({profile.currency})
              </label>
              <input
                type="number"
                min={0}
                value={profile.monthlyIncome}
                onChange={(e) =>
                  setProfile({ ...profile, monthlyIncome: e.target.value })
                }
                placeholder={t("Ví dụ: 5000000", "e.g. 5000000")}
                className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
              />
            </div>

            <div>
              <label className="mb-2 block text-[13px] font-medium text-ink">
                {t("Nguồn thu nhập", "Income sources")} <span className="font-normal text-muted">{t("(chọn nhiều)", "(pick any)")}</span>
              </label>
              <div className="flex flex-wrap gap-2">
                {INCOME_SOURCE_OPTIONS.map((src) => {
                  const active = profile.incomeSources.includes(src);
                  return (
                    <button
                      key={src}
                      type="button"
                      onClick={() => toggleArrayItem("incomeSources", src)}
                      className={`rounded-full border px-3.5 py-2 text-[13px] font-medium transition-colors ${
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
              <label className="mb-2 block text-[13px] font-medium text-ink">
                {t("Chu kỳ nhận tiền", "Pay cycle")}
              </label>
              <div className="grid grid-cols-3 gap-2">
                {INCOME_CYCLE_OPTIONS.map((cycle) => {
                  const selected = profile.incomeCycle === cycle;
                  return (
                    <button
                      key={cycle}
                      type="button"
                      onClick={() => setProfile({ ...profile, incomeCycle: cycle })}
                      className={`rounded-[14px] border px-2 py-2.5 text-[12px] font-semibold transition-colors ${
                        selected
                          ? "border-rose bg-rose text-white"
                          : "border-hairline bg-blush-50 text-ink"
                      }`}
                    >
                      {serverText(cycle)}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        ) : step === 3 ? (
          <div className="flex flex-col gap-4">
            <div>
              <h1 className="font-display text-[22px] font-bold text-ink">
                {t("Chi tiêu thường xuyên", "Regular spending")}
              </h1>
              <p className="mt-1 text-[13px] text-muted">
                {t("Chọn các danh mục bạn hay chi và nhập ngân sách dự kiến nếu muốn.", "Pick the categories you spend on and add a budget if you like.")}
              </p>
            </div>

            <div className="flex flex-wrap gap-2">
              {EXPENSE_CATEGORY_OPTIONS.map((cat) => {
                const active = profile.expenseCategories.includes(cat);
                return (
                  <button
                    key={cat}
                    type="button"
                    onClick={() => toggleArrayItem("expenseCategories", cat)}
                    className={`rounded-full border px-3.5 py-2 text-[13px] font-medium transition-colors ${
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

            {profile.expenseCategories.length > 0 ? (
              <div className="mt-2 flex flex-col gap-2.5 border-t border-hairline pt-3">
                <p className="text-[12px] font-semibold text-ink">
                  {t("Ngân sách dự kiến cho từng danh mục", "Planned budget per category")} ({profile.currency}):
                </p>
                {profile.expenseCategories.map((cat) => (
                  <div key={cat} className="flex items-center justify-between gap-3">
                    <span className="text-[13px] text-ink">{cat}</span>
                    <input
                      type="number"
                      min={0}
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
                      placeholder={t("Không bắt buộc", "Optional")}
                      className="h-9 w-40 rounded-[12px] border border-hairline-strong bg-canvas px-3 text-right text-[13px] text-ink outline-none focus:border-rose"
                    />
                  </div>
                ))}
              </div>
            ) : null}
          </div>
        ) : (
          <div className="flex flex-col gap-4">
            <div>
              <h1 className="font-display text-[22px] font-bold text-ink">
                {t("Mục tiêu tài chính", "Financial goals")}
              </h1>
              <p className="mt-1 text-[13px] text-muted">
                {t("Dữ liệu này giúp AI tư vấn kế hoạch phù hợp nhất với bạn.", "This helps the AI suggest the plan that fits you best.")}
              </p>
            </div>

            <div>
              <label className="mb-2 block text-[13px] font-medium text-ink">
                {t("Bạn muốn ưu tiên điều gì?", "What matters most to you?")} <span className="font-normal text-muted">{t("(chọn nhiều)", "(pick any)")}</span>
              </label>
              <div className="flex flex-wrap gap-2">
                {GOAL_OPTIONS.map((goal) => {
                  const active = profile.goals.includes(goal);
                  return (
                    <button
                      key={goal}
                      type="button"
                      onClick={() => toggleArrayItem("goals", goal)}
                      className={`rounded-full border px-3.5 py-2 text-[13px] font-medium transition-colors ${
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
              <label className="mb-1.5 block text-[13px] font-medium text-ink">
                {t("Số tiền muốn tiết kiệm", "Amount to save")} ({profile.currency})
              </label>
              <input
                type="number"
                min={0}
                value={profile.goalAmount}
                onChange={(e) =>
                  setProfile({ ...profile, goalAmount: e.target.value })
                }
                placeholder={t("Ví dụ: 10000000", "e.g. 10000000")}
                className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-[13px] font-medium text-ink">
                {t("Thời hạn đạt mục tiêu", "Target date")}
              </label>
              <input
                type="date"
                value={profile.goalDeadline}
                onChange={(e) =>
                  setProfile({ ...profile, goalDeadline: e.target.value })
                }
                className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
              />
            </div>
          </div>
        )}
      </div>

      {/* Footer Navigation */}
      <div className="mt-5 flex items-center gap-3">
        {step > 1 ? (
          <button
            type="button"
            onClick={() => setStep((s) => s - 1)}
            className="inline-flex h-12 flex-1 items-center justify-center rounded-full border border-hairline-strong bg-white text-[14px] font-semibold text-ink"
          >
            {t("Quay lại", "Back")}
          </button>
        ) : null}

        {step < 4 ? (
          <button
            type="button"
            onClick={() => setStep((s) => s + 1)}
            className="inline-flex h-12 flex-[2] items-center justify-center rounded-full bg-rose text-[14px] font-semibold text-white"
          >
            {t("Tiếp tục", "Continue")}
          </button>
        ) : (
          <button
            type="button"
            onClick={handleFinish}
            className="inline-flex h-12 flex-[2] items-center justify-center rounded-full bg-rose text-[14px] font-semibold text-white"
          >
            {t("Hoàn tất & vào Alune", "Finish & open Alune")}
          </button>
        )}
      </div>
    </div>
  );
}
