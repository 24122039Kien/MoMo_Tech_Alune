"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import { resetOverlay } from "@/lib/actions";
import {
  changeUserPin,
  CURRENCY_OPTIONS,
  DEFAULT_PIN,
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
import type { Persona } from "@/lib/types";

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
        Đang tải...
      </div>
    );
  }

  return <ProfileContent key={session.persona.persona_id} persona={session.persona} />;
}

function ProfileContent({ persona }: { persona: Persona }) {
  const router = useRouter();
  const [editing, setEditing] = useState(false);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [confirmKind, setConfirmKind] = useState<"save" | "reset" | null>(null);
  const [profile, setProfile] = useState<UserProfile>(() =>
    getUserProfile(persona.persona_id),
  );
  // Đổi mã PIN giao dịch
  const [showPinForm, setShowPinForm] = useState(false);
  const [currentPin, setCurrentPin] = useState("");
  const [newPin, setNewPin] = useState("");
  const [confirmNewPin, setConfirmNewPin] = useState("");
  const [pinErr, setPinErr] = useState<string | null>(null);

  function handleChangePin() {
    setPinErr(null);
    if (newPin !== confirmNewPin) {
      setPinErr("Mã PIN mới nhập lại không khớp.");
      return;
    }
    const res = changeUserPin(persona.persona_id, currentPin, newPin);
    if (!res.ok) {
      setPinErr(res.error);
      return;
    }
    setCurrentPin("");
    setNewPin("");
    setConfirmNewPin("");
    setShowPinForm(false);
    setSavedNotice("Đã cập nhật mã PIN giao dịch thành công.");
    setTimeout(() => setSavedNotice(null), 3500);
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
      setEditing(false);
      setSavedNotice("Đã lưu thay đổi thông tin cá nhân.");
    } else if (confirmKind === "reset") {
      resetOverlay(persona.user_id);
      setSavedNotice("Đã đặt lại toàn bộ dữ liệu mô phỏng về trạng thái ban đầu.");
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
      : profile.occupation || "Chưa cập nhật";

  return (
    <div className="flex-1 overflow-y-auto bg-canvas px-4 pb-8 pt-6">
      {/* Header */}
      <div className="mb-4 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <Link
            href="/wallet"
            className="inline-flex h-9 items-center rounded-full border border-hairline bg-white px-3 text-[13px] font-medium text-ink"
          >
            ← Ví
          </Link>
          <h1 className="font-display text-[20px] font-bold text-ink">
            Tài khoản cá nhân
          </h1>
        </div>

        {!editing ? (
          <button
            type="button"
            onClick={() => {
              setSavedNotice(null);
              setEditing(true);
            }}
            className="inline-flex h-9 items-center rounded-full bg-rose px-4 text-[13px] font-semibold text-white"
          >
            Chỉnh sửa
          </button>
        ) : (
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => {
                setProfile(getUserProfile(persona.persona_id));
                setEditing(false);
              }}
              className="inline-flex h-9 items-center rounded-full border border-hairline bg-white px-3 text-[13px] font-medium text-muted"
            >
              Hủy
            </button>
            <button
              type="button"
              onClick={handleSave}
              className="inline-flex h-9 items-center rounded-full bg-rose px-4 text-[13px] font-semibold text-white"
            >
              Lưu
            </button>
          </div>
        )}
      </div>

      {savedNotice ? (
        <p className="mb-3 rounded-[14px] bg-success-soft px-4 py-2.5 text-[13px] text-success">
          {savedNotice}
        </p>
      ) : null}

      <div className="flex flex-col gap-3">
        {/* 1. Thông tin cơ bản */}
        <section className="rounded-[18px] border border-hairline bg-white p-4 shadow-sm">
          <h2 className="mb-3 text-[15px] font-bold text-ink">
            1. Thông tin cơ bản
          </h2>

          {!editing ? (
            <dl className="grid grid-cols-2 gap-y-2.5 text-[13px]">
              <dt className="text-muted">Biệt danh</dt>
              <dd className="text-right font-semibold text-ink">
                {profile.nickname || persona.display_name}
              </dd>
              <dt className="text-muted">Độ tuổi</dt>
              <dd className="text-right font-medium text-ink">
                {profile.age || "Chưa nhập"}
              </dd>
              <dt className="text-muted">Nghề nghiệp</dt>
              <dd className="text-right font-medium text-ink">{displayOcc}</dd>
              <dt className="text-muted">Đơn vị tiền tệ</dt>
              <dd className="text-right font-semibold text-rose-deep">
                {profile.currency || "VND"}
              </dd>
            </dl>
          ) : (
            <div className="flex flex-col gap-3">
              <div>
                <label className="mb-1 block text-[12px] font-medium text-muted">
                  Biệt danh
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
                  Độ tuổi (có thể để trống)
                </label>
                <input
                  type="number"
                  value={profile.age}
                  onChange={(e) => setProfile({ ...profile, age: e.target.value })}
                  className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-[12px] font-medium text-muted">
                  Nghề nghiệp (tích chọn)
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
                      {occ}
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
                    placeholder="Nhập nghề nghiệp"
                    className="mt-2 h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
                  />
                ) : null}
              </div>

              <div>
                <label className="mb-1.5 block text-[12px] font-medium text-muted">
                  Đơn vị tiền tệ (tích chọn)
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
          <h2 className="mb-3 text-[15px] font-bold text-ink">2. Thu nhập</h2>

          {!editing ? (
            <div className="flex flex-col gap-2 text-[13px]">
              <div className="flex justify-between">
                <span className="text-muted">Thu nhập TB/tháng</span>
                <span className="font-semibold text-ink">
                  {profile.monthlyIncome
                    ? `${Number(profile.monthlyIncome).toLocaleString("vi-VN")} ${profile.currency}`
                    : "Chưa nhập"}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted">Chu kỳ nhận tiền</span>
                <span className="font-medium text-ink">
                  {profile.incomeCycle || "Chưa chọn"}
                </span>
              </div>
              <div>
                <span className="mb-1.5 block text-muted">Nguồn thu nhập:</span>
                <div className="flex flex-wrap gap-1.5">
                  {profile.incomeSources.length > 0 ? (
                    profile.incomeSources.map((s) => (
                      <span
                        key={s}
                        className="rounded-full bg-blush-50 px-3 py-1 text-[12px] font-medium text-rose-deep"
                      >
                        {s}
                      </span>
                    ))
                  ) : (
                    <span className="text-muted">Chưa chọn</span>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div className="flex flex-col gap-3">
              <div>
                <label className="mb-1 block text-[12px] font-medium text-muted">
                  Thu nhập trung bình mỗi tháng ({profile.currency})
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
                  Nguồn thu nhập (tích chọn nhiều)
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
                        {src}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <label className="mb-1.5 block text-[12px] font-medium text-muted">
                  Chu kỳ nhận tiền (tích chọn)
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
                      {cycle}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}
        </section>

        {/* 3. Chi tiêu */}
        <section className="rounded-[18px] border border-hairline bg-white p-4 shadow-sm">
          <h2 className="mb-3 text-[15px] font-bold text-ink">3. Chi tiêu</h2>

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
                      <span className="font-medium text-ink">{cat}</span>
                      <span className="text-muted">
                        {budget
                          ? `${Number(budget).toLocaleString("vi-VN")} ${profile.currency}`
                          : "Chưa đặt ngân sách"}
                      </span>
                    </div>
                  );
                })}
              </div>
            ) : (
              <p className="text-[13px] text-muted">Chưa chọn danh mục chi tiêu.</p>
            )
          ) : (
            <div className="flex flex-col gap-3">
              <div>
                <label className="mb-1.5 block text-[12px] font-medium text-muted">
                  Danh mục chi tiêu thường xuyên (tích chọn)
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
                        {cat}
                      </button>
                    );
                  })}
                </div>
              </div>

              {profile.expenseCategories.length > 0 ? (
                <div className="flex flex-col gap-2 border-t border-hairline pt-2.5">
                  <p className="text-[12px] font-medium text-muted">
                    Ngân sách dự kiến ({profile.currency}):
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
                        placeholder="Nhập ngân sách"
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
            4. Mục tiêu tài chính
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
                      {g}
                    </span>
                  ))
                ) : (
                  <span className="text-muted">Chưa chọn mục tiêu</span>
                )}
              </div>
              <div className="mt-1 flex justify-between">
                <span className="text-muted">Số tiền muốn tiết kiệm</span>
                <span className="font-semibold text-ink">
                  {profile.goalAmount
                    ? `${Number(profile.goalAmount).toLocaleString("vi-VN")} ${profile.currency}`
                    : "Chưa nhập"}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted">Thời hạn đạt mục tiêu</span>
                <span className="font-medium text-ink">
                  {profile.goalDeadline || "Chưa đặt"}
                </span>
              </div>
            </div>
          ) : (
            <div className="flex flex-col gap-3">
              <div>
                <label className="mb-1.5 block text-[12px] font-medium text-muted">
                  Mục tiêu (tích chọn nhiều)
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
                        {goal}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <label className="mb-1 block text-[12px] font-medium text-muted">
                  Số tiền muốn tiết kiệm ({profile.currency})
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
                  Thời hạn đạt mục tiêu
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

        {/* 5. Bảo mật & Mã PIN giao dịch */}
        <section className="rounded-[18px] border border-hairline bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="text-[15px] font-bold text-ink">
                5. Mã PIN giao dịch
              </h2>
              <p className="mt-0.5 text-[12px] text-muted">
                Dùng khi xác nhận trả góp, nạp heo đất &gt; 200.000đ hoặc đập heo.
              </p>
            </div>
            {!showPinForm ? (
              <button
                type="button"
                onClick={() => {
                  setShowPinForm(true);
                  setPinErr(null);
                }}
                className="shrink-0 rounded-full border border-rose bg-blush-50 px-3.5 py-1.5 text-[12px] font-semibold text-rose-deep"
              >
                Đổi mã PIN
              </button>
            ) : null}
          </div>

          {showPinForm ? (
            <div className="mt-3 flex flex-col gap-2.5 border-t border-hairline pt-3">
              <div>
                <label className="mb-1 block text-[12px] font-medium text-muted">
                  Mã PIN hiện tại (mặc định: {DEFAULT_PIN})
                </label>
                <input
                  type="password"
                  inputMode="numeric"
                  maxLength={6}
                  value={currentPin}
                  onChange={(e) =>
                    setCurrentPin(e.target.value.replace(/\D/g, "").slice(0, 6))
                  }
                  placeholder="••••••"
                  className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[15px] tracking-[0.3em] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <label className="mb-1 block text-[12px] font-medium text-muted">
                  Mã PIN mới (6 chữ số)
                </label>
                <input
                  type="password"
                  inputMode="numeric"
                  maxLength={6}
                  value={newPin}
                  onChange={(e) =>
                    setNewPin(e.target.value.replace(/\D/g, "").slice(0, 6))
                  }
                  placeholder="••••••"
                  className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[15px] tracking-[0.3em] text-ink outline-none focus:border-rose"
                />
              </div>

              <div>
                <label className="mb-1 block text-[12px] font-medium text-muted">
                  Nhập lại mã PIN mới
                </label>
                <input
                  type="password"
                  inputMode="numeric"
                  maxLength={6}
                  value={confirmNewPin}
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
                  onClick={() => {
                    setShowPinForm(false);
                    setCurrentPin("");
                    setNewPin("");
                    setConfirmNewPin("");
                    setPinErr(null);
                  }}
                  className="h-10 rounded-full border border-hairline-strong bg-white text-[13px] font-semibold text-muted"
                >
                  Hủy
                </button>
                <button
                  type="button"
                  disabled={
                    currentPin.length !== 6 ||
                    newPin.length !== 6 ||
                    confirmNewPin.length !== 6
                  }
                  onClick={handleChangePin}
                  className="h-10 rounded-full bg-rose text-[13px] font-semibold text-white disabled:opacity-50"
                >
                  Lưu mã PIN
                </button>
              </div>
            </div>
          ) : null}
        </section>

        {/* Reset & Logout */}
        <button
          type="button"
          onClick={() => setConfirmKind("reset")}
          className="mt-2 inline-flex h-11 w-full items-center justify-center rounded-full border border-hairline-strong bg-white text-[14px] font-semibold text-ink"
        >
          Đặt lại dữ liệu mô phỏng
        </button>

        <button
          type="button"
          onClick={handleLogout}
          className="inline-flex h-11 w-full items-center justify-center rounded-full border border-hairline-strong bg-white text-[14px] font-semibold text-danger"
        >
          Đăng xuất / Đổi tài khoản
        </button>
      </div>

      <ConfirmDialog
        open={confirmKind !== null}
        title={
          confirmKind === "reset"
            ? "Xác nhận đặt lại dữ liệu?"
            : "Xác nhận lưu thông tin cá nhân?"
        }
        description={
          confirmKind === "reset"
            ? "Toàn bộ giao dịch tự ghi, chỉnh sửa/xóa, heo đất và chuyển khoản mô phỏng sẽ quay về trạng thái gốc."
            : "Lưu các thay đổi hồ sơ tài chính cá nhân của bạn?"
        }
        confirmLabel={confirmKind === "reset" ? "Đặt lại" : "Lưu thay đổi"}
        tone={confirmKind === "reset" ? "danger" : "primary"}
        onConfirm={executeConfirm}
        onCancel={() => setConfirmKind(null)}
      />
    </div>
  );
}
