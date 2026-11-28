"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import {
  createEmptyProfile,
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

const STEP_TITLES = [
  "Thông tin cơ bản",
  "Thu nhập",
  "Chi tiêu",
  "Mục tiêu tài chính",
] as const;

export default function OnboardingPage() {
  const session = usePersona();
  const router = useRouter();
  const [step, setStep] = useState(1);
  const [profile, setProfile] = useState<UserProfile>(() => createEmptyProfile());
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    if (session.status === "none") router.replace("/");
  }, [session, router]);

  // Load the stored profile once, while rendering (react.dev: you might not need an effect)
  if (session.status === "ready" && !loaded) {
    const existing = getUserProfile(session.persona.persona_id);
    setProfile({
      ...existing,
      nickname: existing.nickname || session.persona.display_name,
    });
    setLoaded(true);
  }

  if (session.status !== "ready") {
    return (
      <div className="flex flex-1 items-center justify-center bg-canvas text-sm text-muted">
        Đang tải...
      </div>
    );
  }

  const personaId = session.persona.persona_id;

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
    router.push("/wallet");
  }

  return (
    <div className="flex flex-1 flex-col overflow-y-auto bg-canvas px-5 pb-8 pt-8">
      {/* Progress */}
      <div className="mb-6">
        <div className="mb-2 flex items-center justify-between text-[12px]">
          <span className="font-semibold text-rose-deep">
            Bước {step} / 4
          </span>
          <span className="text-muted">{STEP_TITLES[step - 1]}</span>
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
                Thông tin cơ bản
              </h1>
              <p className="mt-1 text-[13px] text-muted">
                Giúp Alune xưng hô thân thiện và hiểu đặc điểm dòng tiền của bạn.
              </p>
            </div>

            <div>
              <label className="mb-1.5 block text-[13px] font-medium text-ink">
                Biệt danh muốn được gọi
              </label>
              <input
                type="text"
                value={profile.nickname}
                onChange={(e) =>
                  setProfile({ ...profile, nickname: e.target.value })
                }
                placeholder="Ví dụ: Minh, Mèo, Ken..."
                className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
              />
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <label className="text-[13px] font-medium text-ink">
                  Độ tuổi <span className="font-normal text-muted">(có thể bỏ qua)</span>
                </label>
              </div>
              <input
                type="number"
                min={10}
                max={99}
                value={profile.age}
                onChange={(e) => setProfile({ ...profile, age: e.target.value })}
                placeholder="Ví dụ: 20"
                className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
              />
            </div>

            <div>
              <label className="mb-2 block text-[13px] font-medium text-ink">
                Nghề nghiệp / tình trạng công việc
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
                      {occ}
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
                  placeholder="Nhập nghề nghiệp của bạn"
                  className="mt-2.5 h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
                />
              ) : null}
            </div>

            <div>
              <label className="mb-2 block text-[13px] font-medium text-ink">
                Đơn vị tiền tệ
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
                Thu nhập
              </h1>
              <p className="mt-1 text-[13px] text-muted">
                Cho Alune biết mức thu nhập và chu kỳ nhận tiền của bạn.
              </p>
            </div>

            <div>
              <label className="mb-1.5 block text-[13px] font-medium text-ink">
                Thu nhập trung bình mỗi tháng ({profile.currency})
              </label>
              <input
                type="number"
                min={0}
                value={profile.monthlyIncome}
                onChange={(e) =>
                  setProfile({ ...profile, monthlyIncome: e.target.value })
                }
                placeholder="Ví dụ: 5000000"
                className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
              />
            </div>

            <div>
              <label className="mb-2 block text-[13px] font-medium text-ink">
                Nguồn thu nhập <span className="font-normal text-muted">(chọn nhiều)</span>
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
                      {src}
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <label className="mb-2 block text-[13px] font-medium text-ink">
                Chu kỳ nhận tiền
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
                      {cycle}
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
                Chi tiêu thường xuyên
              </h1>
              <p className="mt-1 text-[13px] text-muted">
                Chọn các danh mục bạn hay chi và nhập ngân sách dự kiến nếu muốn.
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
                    {cat}
                  </button>
                );
              })}
            </div>

            {profile.expenseCategories.length > 0 ? (
              <div className="mt-2 flex flex-col gap-2.5 border-t border-hairline pt-3">
                <p className="text-[12px] font-semibold text-ink">
                  Ngân sách dự kiến cho từng danh mục ({profile.currency}):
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
                      placeholder="Không bắt buộc"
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
                Mục tiêu tài chính
              </h1>
              <p className="mt-1 text-[13px] text-muted">
                Dữ liệu này giúp AI tư vấn kế hoạch phù hợp nhất với bạn.
              </p>
            </div>

            <div>
              <label className="mb-2 block text-[13px] font-medium text-ink">
                Bạn muốn ưu tiên điều gì? <span className="font-normal text-muted">(chọn nhiều)</span>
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
                      {goal}
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <label className="mb-1.5 block text-[13px] font-medium text-ink">
                Số tiền muốn tiết kiệm ({profile.currency})
              </label>
              <input
                type="number"
                min={0}
                value={profile.goalAmount}
                onChange={(e) =>
                  setProfile({ ...profile, goalAmount: e.target.value })
                }
                placeholder="Ví dụ: 10000000"
                className="h-11 w-full rounded-[14px] border border-hairline-strong bg-canvas px-4 text-[14px] text-ink outline-none focus:border-rose"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-[13px] font-medium text-ink">
                Thời hạn đạt mục tiêu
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
            Quay lại
          </button>
        ) : null}

        {step < 4 ? (
          <button
            type="button"
            onClick={() => setStep((s) => s + 1)}
            className="inline-flex h-12 flex-[2] items-center justify-center rounded-full bg-rose text-[14px] font-semibold text-white"
          >
            Tiếp tục
          </button>
        ) : (
          <button
            type="button"
            onClick={handleFinish}
            className="inline-flex h-12 flex-[2] items-center justify-center rounded-full bg-rose text-[14px] font-semibold text-white"
          >
            Hoàn tất & vào Alune
          </button>
        )}
      </div>
    </div>
  );
}
