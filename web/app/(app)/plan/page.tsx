"use client";

import Link from "next/link";
import { Suspense, useEffect, useMemo, useState, type FormEvent } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import { HighlightedScamText } from "@/components/HighlightedScamText";
import { Badge, ErrorNote, SkeletonBlock } from "@/components/ui";
import {
  checkScam,
  createPurchasePlan,
  type PlanResponse,
  type ScamResult,
} from "@/lib/api";
import { loadTransactions } from "@/lib/data";
import { formatVND } from "@/lib/format";
import { t, useLanguage } from "@/lib/i18n";
import { evaluateSavingsAndAllocation } from "@/lib/insights";
import {
  EXPENSE_CATEGORY_OPTIONS,
  getUserProfile,
  isDemoProfileId,
  resetDemoCategoryBudgets,
  saveUserProfile,
} from "@/lib/profile";
import { usePersona } from "@/lib/session";
import { useResource } from "@/lib/useResource";

import { serverText } from "@/lib/serverText";
type Mode = "plan" | "optimize" | "scam";

const STATUS_META = {
  approve: { label: () => t("Đủ điều kiện", "Eligible"), tone: "success" as const },
  counter_offer: {
    label: () => t("Cần trả trước một phần", "Partial down payment needed"),
    tone: "warning" as const,
  },
  save_first: { label: () => t("Nên tích lũy trước", "Save first"), tone: "rose" as const },
};

const RISK_META = {
  low: { label: () => t("Rủi ro thấp", "Low risk"), tone: "success" as const },
  medium: { label: () => t("Cần cảnh giác", "Be careful"), tone: "warning" as const },
  high: { label: () => t("Nguy cơ lừa đảo cao", "High scam risk"), tone: "rose" as const },
};

function PlanContent() {
  const session = usePersona();
  const router = useRouter();
  const searchParams = useSearchParams();
  const en = useLanguage() === "en";
  const tabParam = searchParams.get("tab");
  const resolvedMode: Mode =
    tabParam === "optimize"
      ? "optimize"
      : tabParam === "scam"
        ? "scam"
        : "plan";

  const [mode, setMode] = useState<Mode>(resolvedMode);
  const [prevTabParam, setPrevTabParam] = useState(tabParam);
  if (tabParam !== prevTabParam) {
    setPrevTabParam(tabParam);
    setMode(resolvedMode);
  }

  // Plan state
  const [item, setItem] = useState(() => t("Tai nghe không dây", "Wireless headphones"));
  const [amount, setAmount] = useState("1800000");
  const [planLoading, setPlanLoading] = useState(false);
  const [planError, setPlanError] = useState<string | null>(null);
  const [planResult, setPlanResult] = useState<PlanResponse | null>(null);

  // Optimize & Custom Budget CRUD state
  const [appliedNotice, setAppliedNotice] = useState<string | null>(null);
  const [budgetTick, setBudgetTick] = useState(0);
  const [newBudgetCat, setNewBudgetCat] = useState<string>(EXPENSE_CATEGORY_OPTIONS[0]);
  const [newBudgetAmt, setNewBudgetAmt] = useState("1000000");
  const [editingBudgetCat, setEditingBudgetCat] = useState<string | null>(null);
  const [editingBudgetAmt, setEditingBudgetAmt] = useState("");
  const [budgetConfirm, setBudgetConfirm] = useState<
    | { kind: "apply_all" }
    | { kind: "edit"; cat: string; amt: number }
    | { kind: "delete"; cat: string }
    | null
  >(null);

  // Scam Guard state
  const [scamText, setScamText] = useState("");
  const [scamLoading, setScamLoading] = useState(false);
  const [scamError, setScamError] = useState<string | null>(null);
  const [scamResult, setScamResult] = useState<ScamResult | null>(null);

  const userId = session.status === "ready" ? session.persona.user_id : null;
  const txs = useResource(userId, loadTransactions);

  useEffect(() => {
    if (session.status === "none") router.replace("/");
  }, [session.status, router]);

  const currentBudgets = useMemo(() => {
    void budgetTick;
    if (session.status !== "ready") return {} as Record<string, string>;
    return getUserProfile(session.persona.persona_id).categoryBudgets;
  }, [session, budgetTick]);

  const optSummary = useMemo(() => {
    void budgetTick;
    if (session.status !== "ready" || txs.status !== "ready") return null;
    const profile = getUserProfile(session.persona.persona_id);
    const profIncome = profile.monthlyIncome ? Number(profile.monthlyIncome) : undefined;
    return evaluateSavingsAndAllocation(txs.data, profIncome, profile.categoryBudgets);
  }, [session, txs, budgetTick]);

  if (session.status !== "ready") {
    return (
      <div className="flex flex-col gap-4 px-5 pt-6" aria-busy="true">
        <SkeletonBlock className="h-12" />
        <SkeletonBlock className="h-44" />
      </div>
    );
  }

  const { persona } = session;

  async function handlePlanSubmit(e: FormEvent) {
    e.preventDefault();
    const numeric = Number(amount);
    if (!item.trim() || !Number.isFinite(numeric) || numeric <= 0) {
      setPlanError(t("Vui lòng nhập tên món và giá tiền hợp lệ (> 0).", "Please enter an item name and a valid price (> 0)."));
      return;
    }
    setPlanError(null);
    setPlanLoading(true);
    try {
      const res = await createPurchasePlan(
        persona.user_id,
        Math.round(numeric),
        item.trim(),
      );
      setPlanResult(res);
    } catch (err) {
      setPlanError(
        err instanceof Error ? err.message : "Không thể tính kế hoạch mua.",
      );
    } finally {
      setPlanLoading(false);
    }
  }

  function handleCreateBudget(e: FormEvent) {
    e.preventDefault();
    const num = Number(newBudgetAmt);
    if (!newBudgetCat.trim() || !Number.isFinite(num) || num < 10_000) return;
    const current = getUserProfile(persona.persona_id);
    const nextCats = new Set(current.expenseCategories);
    nextCats.add(newBudgetCat);
    saveUserProfile(persona.persona_id, {
      ...current,
      expenseCategories: Array.from(nextCats),
      categoryBudgets: {
        ...current.categoryBudgets,
        [newBudgetCat]: String(Math.round(num)),
      },
    });
    setBudgetTick((t) => t + 1);
    setAppliedNotice(t(`Đã tạo ngân sách "${newBudgetCat}": ${formatVND(Math.round(num))}.`, `Budget "${serverText(newBudgetCat)}" created: ${formatVND(Math.round(num))}.`));
    setTimeout(() => setAppliedNotice(null), 3500);
  }

  function executeBudgetConfirm() {
    if (!budgetConfirm) return;
    const current = getUserProfile(persona.persona_id);

    if (budgetConfirm.kind === "apply_all" && optSummary) {
      const nextBudgets = { ...current.categoryBudgets };
      const nextCats = new Set(current.expenseCategories);
      for (const adj of optSummary.adjustments) {
        nextBudgets[adj.categoryLabel] = String(adj.suggested);
        nextCats.add(adj.categoryLabel);
      }
      saveUserProfile(persona.persona_id, {
        ...current,
        expenseCategories: Array.from(nextCats),
        categoryBudgets: nextBudgets,
      });
      setAppliedNotice(t("Đã áp dụng ngân sách đề xuất vào Tài khoản cá nhân.", "The suggested budgets were applied to your profile."));
    } else if (budgetConfirm.kind === "edit") {
      saveUserProfile(persona.persona_id, {
        ...current,
        categoryBudgets: {
          ...current.categoryBudgets,
          [budgetConfirm.cat]: String(budgetConfirm.amt),
        },
      });
      setEditingBudgetCat(null);
      setAppliedNotice(
        t(`Đã cập nhật ngân sách "${budgetConfirm.cat}" thành ${formatVND(budgetConfirm.amt)}.`, `Budget "${serverText(budgetConfirm.cat)}" set to ${formatVND(budgetConfirm.amt)}.`),
      );
    } else if (budgetConfirm.kind === "delete") {
      const nextBudgets = { ...current.categoryBudgets };
      delete nextBudgets[budgetConfirm.cat];
      saveUserProfile(persona.persona_id, {
        ...current,
        categoryBudgets: nextBudgets,
      });
      setAppliedNotice(t(`Đã xóa ngân sách "${budgetConfirm.cat}".`, `Budget "${serverText(budgetConfirm.cat)}" deleted.`));
    }

    setBudgetTick((t) => t + 1);
    setBudgetConfirm(null);
    setTimeout(() => setAppliedNotice(null), 3500);
  }

  async function handleScamSubmit(e: FormEvent) {
    e.preventDefault();
    if (!scamText.trim()) {
      setScamError(t("Vui lòng dán nội dung tin nhắn cần kiểm tra.", "Please paste the message to check."));
      return;
    }
    setScamError(null);
    setScamLoading(true);
    try {
      const res = await checkScam(scamText.trim(), undefined, persona.user_id);
      setScamResult(res);
    } catch (err) {
      setScamError(
        err instanceof Error ? err.message : "Không thể kiểm tra tin nhắn.",
      );
    } finally {
      setScamLoading(false);
    }
  }

  return (
    <div className="flex-1 overflow-y-auto bg-canvas px-4 pb-8 pt-6">
      <h1 className="font-display text-[22px] font-bold text-ink">
        {en ? "Budget & Safety" : "Ngân sách & An toàn"}
      </h1>
      <p className="mt-1 text-[13px] text-muted">
        {en
          ? "Plan purchases, optimize income allocation, and scan suspicious messages."
          : "Lập kế hoạch mua, tối ưu phân bổ thu nhập và kiểm tra tin nhắn lừa đảo."}
      </p>

      {/* 3 Mode Switch */}
      <div className="mt-4 grid grid-cols-3 gap-1 rounded-full border border-hairline bg-white p-1">
        {(
          [
            ["plan", en ? "Buy Plan" : "Kế hoạch mua"],
            ["optimize", en ? "Optimize" : "Tối ưu ngân sách"],
            ["scam", "Scam Guard"],
          ] as const
        ).map(([m, label]) => (
          <button
            key={m}
            type="button"
            onClick={() => setMode(m)}
            className={`rounded-full py-2 text-[12px] font-semibold transition-colors ${
              mode === m ? "bg-rose text-white" : "text-muted"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {mode === "plan" ? (
        <div className="mt-4 flex flex-col gap-4">
          <form
            onSubmit={handlePlanSubmit}
            className="flex flex-col gap-3 rounded-[20px] border border-hairline bg-white p-4 shadow-sm"
          >
            <div>
              <label className="mb-1 block text-[12px] font-medium text-ink">
                {en ? "Item to buy" : "Món muốn mua"}
              </label>
              <input
                type="text"
                value={item}
                onChange={(e) => setItem(e.target.value)}
                placeholder={en ? "e.g. Headphones, Laptop..." : "Ví dụ: Tai nghe, Laptop..."}
                className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
              />
            </div>

            <div>
              <label className="mb-1 block text-[12px] font-medium text-ink">
                {en ? "Price (VND)" : "Giá tiền (VND)"}
              </label>
              <input
                type="number"
                min={1000}
                step={1}
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                placeholder={en ? "Enter any amount (e.g. 1850000)" : "Nhập bất kỳ mức giá nào (vd: 1850000)"}
                className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
              />
              <div className="mt-2 flex flex-wrap gap-1.5">
                {[
                  { label: "500k", val: "500000" },
                  { label: en ? "1.8M" : "1,8 triệu", val: "1800000" },
                  { label: en ? "5M" : "5 triệu", val: "5000000" },
                  { label: en ? "15M" : "15 triệu", val: "15000000" },
                ].map((preset) => (
                  <button
                    key={preset.val}
                    type="button"
                    onClick={() => setAmount(preset.val)}
                    className="rounded-full border border-hairline bg-blush-50 px-2.5 py-1 text-[11px] font-medium text-rose-deep"
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            </div>

            <button
              type="submit"
              disabled={planLoading}
              className="mt-1 inline-flex h-11 w-full items-center justify-center rounded-full bg-rose text-[14px] font-semibold text-white disabled:opacity-60"
            >
              {planLoading
                ? en
                  ? "Analyzing..."
                  : "Đang phân tích..."
                : en
                  ? "Analyze Purchase Plan"
                  : "Phân tích phương án"}
            </button>
          </form>

          {planError ? <ErrorNote message={planError} /> : null}

          {planResult ? (
            <>
              <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-[14px] font-bold text-ink">
                    {t("Đánh giá cho", "Assessment for")} {persona.display_name} ({t("Bậc", "Tier")} {planResult.decision.tier})
                  </p>
                  <Badge tone={STATUS_META[planResult.decision.status].tone}>
                    {STATUS_META[planResult.decision.status].label()}
                  </Badge>
                </div>
                <p className="mt-2 text-[12px] text-muted">
                  {t("Hạn mức tối đa hiện tại:", "Current maximum limit:")}{" "}
                  <span className="font-semibold text-ink">
                    {formatVND(planResult.decision.max_limit)}
                  </span>
                </p>
                {planResult.decision.reasons.length > 0 ? (
                  <ul className="mt-2.5 flex flex-col gap-1.5 text-[12px] text-body">
                    {planResult.decision.reasons.map((r, i) => (
                      <li key={i} className="rounded-[10px] bg-canvas px-3 py-2">
                        • {serverText(r.text_vi)}
                      </li>
                    ))}
                  </ul>
                ) : null}
              </section>

              {(() => {
                const hasAffordableDirectOrInst = planResult.options.some(
                  (o) => (o.type === "pay_now" || o.type === "installment") && o.affordable,
                );
                // Lọc bỏ phương án không phù hợp/lạc quẻ (vd: "Hoãn mua" khi bạn đã đủ khả năng mua an toàn)
                // và sắp xếp phương án tốt nhất / phù hợp nhất lên đầu
                const filteredOptions = planResult.options
                  .filter((o) => {
                    if (o.type === "wait" && hasAffordableDirectOrInst) return false;
                    return true;
                  })
                  .sort((a, b) => {
                    // Phương án do backend đề xuất (cùng quy tắc với AI Chat) luôn đứng đầu.
                    const rank = (o: typeof a) => {
                      if (o.option_id === planResult.recommended_option_id) return 0;
                      if (o.type === "pay_now" && o.affordable) return 1;
                      if (o.type === "installment" && o.affordable) return 2;
                      if (o.type === "snpl") return 3;
                      if (o.type === "installment") return 4;
                      if (o.type === "wait") return 5;
                      return 6; // pay_now nhưng chưa đủ số dư -> đẩy xuống cuối
                    };
                    return rank(a) - rank(b);
                  });

                return (
                  <section className="flex flex-col gap-2.5">
                    <h2 className="text-[14px] font-bold text-ink">
                      {t(`So sánh ${filteredOptions.length} phương án phù hợp nhất`, `Comparing the ${filteredOptions.length} best options`)}
                    </h2>
                    {filteredOptions.map((opt) => {
                      const isBest = opt.option_id === planResult.recommended_option_id;
                      const snplDeposit = Math.round(opt.total_cost * 0.3);
                      return (
                        <div
                          key={opt.option_id}
                          className={`rounded-[18px] border p-4 shadow-sm ${
                            isBest
                              ? "border-rose/50 bg-blush-50/35"
                              : "border-hairline bg-white"
                          }`}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <p className="text-[14px] font-semibold text-ink">
                              {isBest ? "⭐ " : ""}
                              {serverText(opt.title_vi)}
                            </p>
                            <Badge tone={opt.affordable ? "success" : "warning"}>
                              {isBest
                                ? t("Đề xuất tốt nhất", "Best option")
                                : opt.type === "pay_now"
                                  ? opt.affordable
                                    ? t("Đủ số dư", "Enough balance")
                                    : t("Chưa đủ số dư", "Not enough balance")
                                  : opt.affordable
                                    ? t("Phù hợp", "Affordable")
                                    : t("Áp lực cao", "High pressure")}
                            </Badge>
                          </div>

                          {opt.type === "wait" ? (
                            <p className="mt-2 text-[12px] text-muted">
                              {t("Tạm hoãn mua món này để bảo toàn quỹ dự phòng và tránh áp lực dòng tiền.", "Put this purchase off to protect your emergency fund and cash flow.")}
                            </p>
                          ) : opt.type === "pay_now" ? (
                            <div className="mt-2 flex flex-col gap-1 text-[12px] text-muted">
                              <div className="flex items-center justify-between">
                                <span>{t("Thanh toán 1 lần:", "One-time payment:")}</span>
                                <span className="font-semibold text-ink">
                                  {formatVND(opt.total_cost)}
                                </span>
                              </div>
                              <p className="text-[11px]">
                                {opt.affordable
                                  ? t("Số dư ví hiện tại đủ để trả thẳng ngay, không tốn phí hay chia kỳ.", "Your wallet balance covers paying in full now, with no fees or installments.")
                                  : t("Số dư ví hiện tại chưa đủ để trả thẳng 1 lần — cân nhắc phương án tích lũy hoặc trả góp bên trên.", "Your wallet balance cannot cover it in one go — consider saving first or an installment above.")}
                              </p>
                            </div>
                          ) : opt.type === "snpl" ? (
                            <div className="mt-2.5 flex flex-col gap-2">
                              <div className="grid grid-cols-2 gap-2 text-[12px] text-muted">
                                <div>
                                  {t("Tích lũy trước (30%):", "Save first (30%):")}{" "}
                                  <span className="font-semibold text-rose-deep">
                                    {formatVND(snplDeposit)}
                                  </span>
                                </div>
                                <div>
                                  {t("Để dành / tháng:", "Save per month:")}{" "}
                                  <span className="font-semibold text-ink">
                                    {formatVND(opt.monthly_payment)}
                                  </span>
                                </div>
                                <div>
                                  {t("Thời gian đạt mốc:", "Time to reach it:")}{" "}
                                  <span className="font-semibold text-ink">
                                    {opt.months > 0 ? `${opt.months} ${t("tháng", "months")}` : t("Dưới 1 tháng", "Under 1 month")}
                                  </span>
                                </div>
                                <div>
                                  {t("Phần còn lại khi mua:", "Remaining at purchase:")}{" "}
                                  <span className="font-semibold text-ink">
                                    {formatVND(Math.max(0, opt.total_cost - snplDeposit))}
                                  </span>
                                </div>
                              </div>
                              <Link
                                href="/goal"
                                className="inline-flex h-8 self-start items-center rounded-full border border-rose bg-white px-3 text-[11px] font-semibold text-rose-deep"
                              >
                                {t("🐷 Tạo heo đất tích lũy ngay ›", "🐷 Create a savings piggy bank ›")}
                              </Link>
                            </div>
                          ) : (
                            <div className="mt-2.5 grid grid-cols-2 gap-2 text-[12px] text-muted">
                              <div>
                                {t("Trả mỗi tháng:", "Monthly payment:")}{" "}
                                <span className="font-semibold text-ink">
                                  {formatVND(opt.monthly_payment)}
                                </span>
                              </div>
                              <div>
                                {t("Kỳ hạn:", "Term:")}{" "}
                                <span className="font-semibold text-ink">
                                  {opt.months} {t("tháng", "months")}
                                </span>
                              </div>
                              {opt.down_payment > 0 ? (
                                <div>
                                  {t("Cần trả trước:", "Down payment:")}{" "}
                                  <span className="font-semibold text-rose-deep">
                                    {formatVND(opt.down_payment)}
                                  </span>
                                </div>
                              ) : null}
                              <div>
                                {t("Tổng chi phí:", "Total cost:")}{" "}
                                <span className="font-semibold text-ink">
                                  {formatVND(opt.total_cost)}
                                </span>
                              </div>
                              <div className="col-span-2 text-[11px]">
                                {t("Khoản trả hàng tháng chiếm", "The monthly payment is")}{" "}
                                <strong className={opt.affordable ? "text-success" : "text-danger"}>
                                  {Math.round(opt.payment_to_min_income * 100)}%
                                </strong>{" "}
                                {t("thu nhập tháng thấp nhất", "of your lowest monthly income")}{" "}
                                {opt.affordable
                                  ? t("(trong ngưỡng an toàn ≤ 30%).", "(within the safe ≤ 30%).")
                                  : t("(vượt ngưỡng an toàn 30%).", "(above the safe 30%).")}
                              </div>
                            </div>
                          )}

                          {opt.cashflow && opt.cashflow.length > 0 ? (
                            <div className="mt-3 border-t border-hairline pt-2.5">
                              <p className="mb-1.5 text-[11px] font-semibold text-muted">
                                {t("Dòng tiền dự kiến", "Projected cash flow")} ({opt.cashflow.length} {t("tháng", "months")}):
                              </p>
                              <div className="flex flex-col gap-1.5">
                                {opt.cashflow.slice(0, 6).map((m) => {
                                  const tight = m.leftover < 0;
                                  const ratio =
                                    m.income_min > 0
                                      ? Math.min(
                                          100,
                                          Math.round(
                                            ((m.essentials_avg + m.payment) / m.income_min) *
                                              100,
                                          ),
                                        )
                                      : 100;
                                  return (
                                    <div key={m.month} className="text-[11px]">
                                      <div className="flex items-center justify-between">
                                        <span className="font-medium text-ink">
                                          {m.month}
                                        </span>
                                        <span
                                          className={
                                            tight
                                              ? "font-semibold text-danger"
                                              : "text-muted"
                                          }
                                        >
                                          {tight
                                            ? `${t("Thiếu", "Short")} ${formatVND(Math.abs(m.leftover))}`
                                            : `${t("Dư", "Left")} ${formatVND(m.leftover)}`}
                                        </span>
                                      </div>
                                      <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-blush-100">
                                        <div
                                          className={`h-full rounded-full ${
                                            tight ? "bg-danger" : "bg-rose"
                                          }`}
                                          style={{ width: `${ratio}%` }}
                                        />
                                      </div>
                                    </div>
                                  );
                                })}
                              </div>
                            </div>
                          ) : null}
                        </div>
                      );
                    })}
                  </section>
                );
              })()}
            </>
          ) : null}
        </div>
      ) : mode === "optimize" ? (
        <div className="mt-4 flex flex-col gap-4">
          {txs.status === "error" ? (
            <ErrorNote
              message={t(
                "Không tải được dữ liệu giao dịch từ máy chủ. Hãy kiểm tra backend đang chạy (và đặt APP_ENV=dev nếu chạy SQLite trên máy local).",
                "Could not load transactions from the server. Please check that the backend is running.",
              )}
            />
          ) : !optSummary ? (
            <SkeletonBlock className="h-48" />
          ) : (
            <>
              {appliedNotice ? (
                <p className="rounded-[14px] bg-success-soft px-4 py-2.5 text-[12px] font-semibold text-success">
                  ✓ {appliedNotice}
                </p>
              ) : null}

              {/* 0. Tạo & Điều chỉnh ngân sách trực tiếp */}
              <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
                <div className="mb-2.5 flex items-center justify-between gap-2">
                  <h2 className="text-[15px] font-bold text-ink">
                    {t("Ngân sách theo danh mục", "Category budgets")}
                  </h2>
                  {isDemoProfileId(persona.persona_id) ? (
                    <button
                      type="button"
                      onClick={() => {
                        resetDemoCategoryBudgets(persona.persona_id);
                        setBudgetTick((x) => x + 1);
                        setAppliedNotice(
                          t(
                            "Đã đặt lại ngân sách danh mục về mức mặc định hợp lý.",
                            "Category budgets reset to clean defaults.",
                          ),
                        );
                        setTimeout(() => setAppliedNotice(null), 3500);
                      }}
                      className="rounded-full border border-hairline bg-canvas px-2.5 py-1 text-[11px] font-semibold text-muted hover:text-ink"
                    >
                      ↺ {t("Về mặc định", "Reset defaults")}
                    </button>
                  ) : null}
                </div>

                {/* Rào cảnh báo Tổng ngân sách danh mục vs Thu nhập tháng */}
                {optSummary.plannedBudgetTotal > 0 ? (
                  <div className="mb-3 rounded-[14px] border border-hairline bg-canvas p-3">
                    <div className="flex items-center justify-between gap-2 text-[12px]">
                      <span className="font-medium text-muted">
                        {t("Tổng hạn mức / Thu nhập tháng", "Total budgets / Monthly income")}
                      </span>
                      <span
                        className={`font-bold tabular-nums ${
                          optSummary.isPlannedOverIncome
                            ? "text-danger"
                            : optSummary.isPlannedOverOptimal
                              ? "text-warning"
                              : "text-success"
                        }`}
                      >
                        {formatVND(optSummary.plannedBudgetTotal)} /{" "}
                        {formatVND(optSummary.monthlyIncome)} ({optSummary.plannedBudgetPct}%)
                      </span>
                    </div>
                    <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-blush-100">
                      <div
                        className={`h-full rounded-full transition-all ${
                          optSummary.isPlannedOverIncome
                            ? "bg-danger"
                            : optSummary.isPlannedOverOptimal
                              ? "bg-warning"
                              : "bg-success"
                        }`}
                        style={{
                          width: `${Math.min(100, optSummary.plannedBudgetPct)}%`,
                        }}
                      />
                    </div>
                    {optSummary.isPlannedOverIncome ? (
                      <p
                        role="alert"
                        className="mt-2 rounded-[10px] border border-danger/30 bg-[#fff0f2] px-2.5 py-1.5 text-[11.5px] font-medium leading-snug text-danger"
                      >
                        🚨{" "}
                        {t(
                          `Tổng ngân sách các danh mục đang vượt thu nhập tháng ${formatVND(optSummary.plannedBudgetTotal - optSummary.monthlyIncome)}! Nếu chi hết hạn mức này bạn sẽ bị âm tiền — hãy giảm bớt danh mục không thiết yếu.`,
                          `Total category budgets exceed monthly income by ${formatVND(optSummary.plannedBudgetTotal - optSummary.monthlyIncome)}! Trim non-essential categories to avoid running a deficit.`,
                        )}
                      </p>
                    ) : optSummary.isPlannedOverOptimal ? (
                      <p
                        role="status"
                        className="mt-2 rounded-[10px] border border-warning/35 bg-warning-soft px-2.5 py-1.5 text-[11.5px] font-medium leading-snug text-warning"
                      >
                        ⚠️{" "}
                        {t(
                          `Tổng ngân sách đang chiếm ${optSummary.plannedBudgetPct}% thu nhập (vượt mốc tối ưu 80%). Nên giữ tổng hạn mức ≤ ${formatVND(Math.round(optSummary.monthlyIncome * 0.8))} để để dành tối thiểu 20%.`,
                          `Total budgets take ${optSummary.plannedBudgetPct}% of income (above the optimal 80%). Keep total limits ≤ ${formatVND(Math.round(optSummary.monthlyIncome * 0.8))} to save at least 20%.`,
                        )}
                      </p>
                    ) : (
                      <p className="mt-1.5 text-[11px] font-medium text-success">
                        ✅{" "}
                        {t(
                          `Kế hoạch ngân sách an toàn (${optSummary.plannedBudgetPct}% thu nhập) — giữ được ≥ 20% để tiết kiệm.`,
                          `Healthy budget plan (${optSummary.plannedBudgetPct}% of income) — leaves ≥ 20% for savings.`,
                        )}
                      </p>
                    )}
                  </div>
                ) : null}
                <form
                  onSubmit={handleCreateBudget}
                  className="mb-3 grid grid-cols-[1fr_1fr_auto] gap-2"
                >
                  <select
                    value={newBudgetCat}
                    onChange={(e) => setNewBudgetCat(e.target.value)}
                    className="h-9 rounded-[10px] border border-hairline-strong bg-canvas px-2 text-[12px] text-ink outline-none focus:border-rose"
                  >
                    {EXPENSE_CATEGORY_OPTIONS.map((c) => (
                      <option key={c} value={c}>
                        {serverText(c)}
                      </option>
                    ))}
                  </select>
                  <input
                    type="number"
                    min={10000}
                    step={1}
                    value={newBudgetAmt}
                    onChange={(e) => setNewBudgetAmt(e.target.value)}
                    placeholder={t("Hạn mức (VND)", "Limit (VND)")}
                    className="h-9 rounded-[10px] border border-hairline-strong bg-canvas px-2.5 text-[12px] text-ink outline-none focus:border-rose"
                  />
                  <button
                    type="submit"
                    className="h-9 rounded-full bg-rose px-3.5 text-[12px] font-semibold text-white"
                  >
                    {t("+ Tạo", "+ Add")}
                  </button>
                </form>

                {Object.keys(currentBudgets).length === 0 ? (
                  <p className="text-[12px] text-muted">
                    {t("Chưa có ngân sách danh mục nào. Chọn danh mục ở trên để tạo.", "No category budgets yet. Pick a category above to add one.")}
                  </p>
                ) : (
                  <ul className="flex flex-col gap-2">
                    {Object.entries(currentBudgets).map(([cat, val]) => (
                      <li
                        key={cat}
                        className="rounded-[12px] bg-canvas px-3 py-2 text-[12px]"
                      >
                        {editingBudgetCat === cat ? (
                          <div className="flex items-center gap-2">
                            <span className="font-semibold text-ink">{serverText(cat)}</span>
                            <input
                              type="number"
                              min={10000}
                              step={1}
                              value={editingBudgetAmt}
                              onChange={(e) => setEditingBudgetAmt(e.target.value)}
                              className="h-8 flex-1 rounded-[8px] border border-hairline-strong bg-white px-2 text-[12px] text-ink"
                            />
                            <button
                              type="button"
                              onClick={() => {
                                const n = Number(editingBudgetAmt);
                                if (Number.isFinite(n) && n >= 10_000) {
                                  setBudgetConfirm({
                                    kind: "edit",
                                    cat,
                                    amt: Math.round(n),
                                  });
                                }
                              }}
                              className="font-semibold text-rose-deep"
                            >
                              {t("Lưu", "Save")}
                            </button>
                            <button
                              type="button"
                              onClick={() => setEditingBudgetCat(null)}
                              className="text-muted"
                            >
                              {t("Huỷ", "Cancel")}
                            </button>
                          </div>
                        ) : (
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-medium text-ink">{serverText(cat)}</span>
                            <div className="flex items-center gap-2.5">
                              <span className="font-bold text-ink tabular-nums">
                                {formatVND(Number(val) || 0)}
                              </span>
                              <button
                                type="button"
                                onClick={() => {
                                  setEditingBudgetCat(cat);
                                  setEditingBudgetAmt(val);
                                }}
                                className="font-semibold text-rose-deep"
                              >
                                {t("Sửa", "Edit")}
                              </button>
                              <button
                                type="button"
                                onClick={() =>
                                  setBudgetConfirm({ kind: "delete", cat })
                                }
                                className="font-semibold text-danger"
                              >
                                {t("Xóa", "Delete")}
                              </button>
                            </div>
                          </div>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              </section>

              {/* 1. Đánh giá khả năng tiết kiệm */}
              <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="text-[15px] font-bold text-ink">
                    {t("Đánh giá khả năng tiết kiệm", "Savings assessment")}
                  </h2>
                  <Badge
                    tone={
                      optSummary.savingsGrade === "Tốt"
                        ? "success"
                        : optSummary.savingsGrade === "Trung bình"
                          ? "warning"
                          : "rose"
                    }
                  >
                    {serverText(optSummary.savingsGrade)} ({optSummary.savingsRatePct}%)
                  </Badge>
                </div>
                <div className="mt-3 grid grid-cols-2 gap-2.5 rounded-[14px] bg-canvas p-3 text-[12px]">
                  <div>
                    <p className="text-muted">{t("Thu nhập tháng", "Monthly income")}</p>
                    <p className="mt-0.5 font-bold text-ink">
                      {formatVND(optSummary.monthlyIncome)}
                    </p>
                  </div>
                  <div>
                    <p className="text-muted">{t("Còn dư / tiết kiệm", "Left over / saved")}</p>
                    <p
                      className={`mt-0.5 font-bold ${
                        optSummary.savingsAmount >= 0 ? "text-success" : "text-danger"
                      }`}
                    >
                      {optSummary.savingsAmount >= 0
                        ? formatVND(optSummary.savingsAmount)
                        : `−${formatVND(Math.abs(optSummary.savingsAmount))}`}
                    </p>
                  </div>
                </div>
              </section>

              {/* 2. Gợi ý phân bổ thu nhập 50/30/20 */}
              <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
                <h2 className="text-[15px] font-bold text-ink">
                  {t("Gợi ý phân bổ thu nhập (50 / 30 / 20)", "Suggested income split (50 / 30 / 20)")}
                </h2>
                <p className="mt-0.5 text-[12px] text-muted">
                  {t("Dựa trên thu nhập", "Based on an income of")} {formatVND(optSummary.monthlyIncome)}/{t("tháng", "month")}
                </p>
                <div className="mt-3 flex flex-col gap-2.5 text-[12px]">
                  {[
                    {
                      label: t("50% Thiết yếu (ăn uống, nhà ở, học tập, hóa đơn)", "50% Needs (food, housing, study, bills)"),
                      amount: optSummary.allocation.needs,
                      pct: 50,
                      bar: "bg-rose",
                    },
                    {
                      label: t("30% Mong muốn (mua sắm, giải trí, cà phê)", "30% Wants (shopping, fun, coffee)"),
                      amount: optSummary.allocation.wants,
                      pct: 30,
                      bar: "bg-warning",
                    },
                    {
                      label: t("20% Tiết kiệm & Quỹ khẩn cấp (heo đất)", "20% Savings & emergency fund (piggy bank)"),
                      amount: optSummary.allocation.savings,
                      pct: 20,
                      bar: "bg-success",
                    },
                  ].map((row) => (
                    <div key={row.label}>
                      <div className="mb-1 flex items-center justify-between gap-2">
                        <span className="text-ink">{row.label}</span>
                        <span className="shrink-0 font-bold text-ink tabular-nums">
                          {formatVND(row.amount)}
                        </span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-blush-100">
                        <div
                          className={`h-full rounded-full ${row.bar}`}
                          style={{ width: `${row.pct}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </section>

              {/* 3. Đề xuất điều chỉnh ngân sách */}
              {optSummary.isBudgetOptimal || optSummary.adjustments.length === 0 ? (
                <section className="rounded-[20px] border border-success/30 bg-success-soft/40 p-4 shadow-sm">
                  <div className="flex items-center justify-between gap-2">
                    <h2 className="text-[15px] font-bold text-ink">
                      {t("✅ Ngân sách hiện tại đang ổn định", "✅ Your budget is on track")}
                    </h2>
                    <Badge tone="success">{t("Đã tối ưu", "Optimized")}</Badge>
                  </div>
                  <p className="mt-1.5 text-[12px] leading-relaxed text-body">
                    {t(
                      "Hạn mức ngân sách các danh mục trong hồ sơ hiện đã phù hợp với mục tiêu tiết kiệm của bạn. Không cần điều chỉnh thêm — hãy tiếp tục phát huy và duy trì chi tiêu theo kế hoạch nhé!",
                      "Your category budgets already fit your savings goal. No changes needed — keep spending to plan!",
                    )}
                  </p>
                </section>
              ) : (
                <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
                  <div className="mb-2.5 flex items-center justify-between gap-2">
                    <h2 className="text-[15px] font-bold text-ink">
                      {t("Đề xuất điều chỉnh ngân sách", "Suggested budget changes")}
                    </h2>
                    <button
                      type="button"
                      onClick={() => setBudgetConfirm({ kind: "apply_all" })}
                      className="rounded-full bg-rose px-3 py-1 text-[11px] font-semibold text-white"
                    >
                      {t("Áp dụng vào hồ sơ", "Apply to profile")}
                    </button>
                  </div>
                  <ul className="flex flex-col gap-2">
                    {optSummary.adjustments.map((adj) => (
                      <li
                        key={adj.categoryLabel}
                        className="rounded-[12px] bg-canvas p-3 text-[12px]"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-ink">
                            {serverText(adj.categoryLabel)}
                          </span>
                          <span className="tabular-nums">
                            <span className="text-muted line-through">
                              {formatVND(adj.actual)}
                            </span>{" "}
                            →{" "}
                            <strong className="text-rose-deep">
                              {formatVND(adj.suggested)}
                            </strong>
                          </span>
                        </div>
                        <p className="mt-0.5 text-muted">{adj.reason}</p>
                      </li>
                    ))}
                  </ul>
                </section>
              )}

              {/* 4. Gợi ý cắt giảm các khoản chi */}
              {optSummary.cutSuggestions.length > 0 ? (
                <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
                  <h2 className="mb-2.5 text-[15px] font-bold text-ink">
                    {t("Gợi ý cắt giảm chi tiêu", "Ways to cut spending")}
                  </h2>
                  <ul className="flex flex-col gap-2">
                    {optSummary.cutSuggestions.map((c) => (
                      <li
                        key={c.label}
                        className="rounded-[12px] border border-hairline bg-blush-50/70 p-3 text-[12px]"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-ink">{serverText(c.label)}</span>
                          <Badge tone="success">
                            {t("Tiết kiệm", "Save")} ~{formatVND(c.cutAmount)}/{t("tháng", "mo")}
                          </Badge>
                        </div>
                        <p className="mt-1 text-body">{c.tip}</p>
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}

              {/* 5. Gợi ý thay đổi thói quen chi tiêu */}
              <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
                <h2 className="mb-2 text-[15px] font-bold text-ink">
                  {t("Gợi ý thay đổi thói quen chi tiêu", "Spending habit tips")}
                </h2>
                <ul className="flex flex-col gap-2 text-[12px] leading-relaxed text-body">
                  {optSummary.habitTips.map((tip, idx) => (
                    <li key={idx} className="rounded-[12px] bg-canvas px-3 py-2">
                      ✨ {tip}
                    </li>
                  ))}
                </ul>
              </section>
            </>
          )}
        </div>
      ) : (
        <div className="mt-4 flex flex-col gap-4">
          <form
            onSubmit={handleScamSubmit}
            className="flex flex-col gap-3 rounded-[20px] border border-hairline bg-white p-4 shadow-sm"
          >
            <div>
              <label className="mb-1 block text-[12px] font-medium text-ink">
                {t("Nội dung tin nhắn nghi ngờ", "Suspicious message")}
              </label>
              <textarea
                rows={4}
                value={scamText}
                onChange={(e) => setScamText(e.target.value)}
                placeholder={t("Dán tin nhắn mời vay, việc nhẹ lương cao, yêu cầu chuyển phí...", "Paste a loan offer, an easy-job offer, a fee request...")}
                className="w-full rounded-[12px] border border-hairline-strong bg-canvas p-3 text-[13px] text-ink outline-none focus:border-rose"
              />
            </div>

            <button
              type="button"
              onClick={() =>
                setScamText(
                  t(
                    "Vay duyệt trong 5 phút không cần thẩm định, chuyển phí hồ sơ 500k vào STK cá nhân để nhận giải ngân ngay",
                    "Loan approved in 5 minutes with no checks, transfer a 500k processing fee to this account 5556667778 to receive the money",
                  ),
                )
              }
              className="self-start text-[12px] font-medium text-rose-deep underline"
            >
              {t("Dùng mẫu tin nhắn lừa đảo để thử", "Try a sample scam message")}
            </button>

            <button
              type="submit"
              disabled={scamLoading}
              className="inline-flex h-11 w-full items-center justify-center rounded-full bg-rose text-[14px] font-semibold text-white disabled:opacity-60"
            >
              {scamLoading ? t("Đang quét dấu hiệu...", "Scanning...") : t("Kiểm tra ngay (Scam Guard)", "Check now (Scam Guard)")}
            </button>
          </form>

          {scamError ? <ErrorNote message={scamError} /> : null}

          {scamResult ? (
            <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
              <div className="flex items-center justify-between gap-2">
                <p className="text-[14px] font-bold text-ink">{t("Kết quả Scam Guard", "Scam Guard result")}</p>
                <Badge tone={RISK_META[scamResult.risk].tone}>
                  {RISK_META[scamResult.risk].label()} ({Math.round(scamResult.score * 100)}%)
                </Badge>
              </div>
              <p className="mt-2.5 text-[13px] leading-relaxed text-ink">
                {serverText(scamResult.advice_vi)}
              </p>

              {scamText.trim() && scamResult.signals.length > 0 ? (
                <div className="mt-3 rounded-[14px] border border-danger/25 bg-canvas p-3">
                  <p className="mb-1 text-[11px] font-semibold text-muted">
                    {en
                      ? "Original message (suspicious phrases highlighted):"
                      : "Tin nhắn gốc (tô đậm cụm từ nghi ngờ):"}
                  </p>
                  <HighlightedScamText
                    text={scamText}
                    quotes={scamResult.signals.map((s) => s.quote)}
                    className="text-[12.5px] text-ink"
                  />
                </div>
              ) : null}

              {scamResult.signals.length > 0 ? (
                <div className="mt-3 flex flex-col gap-2">
                  <p className="text-[12px] font-semibold text-rose-deep">
                    {t("Dấu hiệu phát hiện", "Signs found")} ({scamResult.signals.length}):
                  </p>
                  {scamResult.signals.map((sig, idx) => (
                    <div
                      key={`${sig.code}_${idx}`}
                      className="rounded-[12px] border border-hairline bg-blush-50 p-3 text-[12px]"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <p className="font-semibold text-rose-deep">
                          “{sig.quote}”
                        </p>
                        <span className="shrink-0 rounded-full border border-hairline bg-white px-2 py-0.5 text-[10px] font-medium text-muted">
                          {sig.source === "llm" ? t("AI phát hiện", "Found by AI") : t("Quy tắc", "Rule")}
                        </span>
                      </div>
                      <p className="mt-0.5 text-body">{serverText(sig.reason_vi)}</p>
                    </div>
                  ))}
                </div>
              ) : null}
            </section>
          ) : null}
        </div>
      )}
      <ConfirmDialog
        open={budgetConfirm !== null}
        title={
          budgetConfirm?.kind === "delete"
            ? t("Xác nhận xóa ngân sách?", "Delete this budget?")
            : t("Xác nhận thay đổi ngân sách?", "Save budget changes?")
        }
        description={
          budgetConfirm?.kind === "delete"
            ? t(`Bạn có chắc muốn xóa hạn mức ngân sách cho danh mục "${budgetConfirm.cat}"?`, `Delete the budget for "${serverText(budgetConfirm.cat)}"?`)
            : budgetConfirm?.kind === "edit"
              ? t(`Cập nhật hạn mức ngân sách "${budgetConfirm.cat}" thành ${formatVND(budgetConfirm.amt)}?`, `Set the "${serverText(budgetConfirm.cat)}" budget to ${formatVND(budgetConfirm.amt)}?`)
              : t("Áp dụng toàn bộ hạn mức ngân sách đề xuất vào Tài khoản cá nhân của bạn?", "Apply all suggested budgets to your profile?")
        }
        confirmLabel={budgetConfirm?.kind === "delete" ? t("Xóa ngân sách", "Delete budget") : t("Xác nhận", "Confirm")}
        tone={budgetConfirm?.kind === "delete" ? "danger" : "primary"}
        onConfirm={executeBudgetConfirm}
        onCancel={() => setBudgetConfirm(null)}
      />
    </div>
  );
}

export default function PlanPage() {
  return (
    <Suspense
      fallback={
        <div className="flex flex-col gap-4 px-5 pt-6">
          <SkeletonBlock className="h-12" />
          <SkeletonBlock className="h-44" />
        </div>
      }
    >
      <PlanContent />
    </Suspense>
  );
}
