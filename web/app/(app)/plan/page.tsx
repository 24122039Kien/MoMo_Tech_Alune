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
import { useLanguage } from "@/lib/i18n";
import { evaluateSavingsAndAllocation } from "@/lib/insights";
import {
  EXPENSE_CATEGORY_OPTIONS,
  getUserProfile,
  saveUserProfile,
} from "@/lib/profile";
import { usePersona } from "@/lib/session";
import { useResource } from "@/lib/useResource";

type Mode = "plan" | "optimize" | "scam";

const STATUS_META = {
  approve: { label: "Đủ điều kiện", tone: "success" as const },
  counter_offer: { label: "Cần trả trước một phần", tone: "warning" as const },
  save_first: { label: "Nên tích lũy trước", tone: "rose" as const },
};

const RISK_META = {
  low: { label: "Rủi ro thấp", tone: "success" as const },
  medium: { label: "Cần cảnh giác", tone: "warning" as const },
  high: { label: "Nguy cơ lừa đảo cao", tone: "rose" as const },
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
  const [item, setItem] = useState("Tai nghe không dây");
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
      setPlanError("Vui lòng nhập tên món và giá tiền hợp lệ (> 0).");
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
    setAppliedNotice(`Đã tạo ngân sách "${newBudgetCat}": ${formatVND(Math.round(num))}.`);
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
      setAppliedNotice("Đã áp dụng ngân sách đề xuất vào Tài khoản cá nhân.");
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
        `Đã cập nhật ngân sách "${budgetConfirm.cat}" thành ${formatVND(budgetConfirm.amt)}.`,
      );
    } else if (budgetConfirm.kind === "delete") {
      const nextBudgets = { ...current.categoryBudgets };
      delete nextBudgets[budgetConfirm.cat];
      saveUserProfile(persona.persona_id, {
        ...current,
        categoryBudgets: nextBudgets,
      });
      setAppliedNotice(`Đã xóa ngân sách "${budgetConfirm.cat}".`);
    }

    setBudgetTick((t) => t + 1);
    setBudgetConfirm(null);
    setTimeout(() => setAppliedNotice(null), 3500);
  }

  async function handleScamSubmit(e: FormEvent) {
    e.preventDefault();
    if (!scamText.trim()) {
      setScamError("Vui lòng dán nội dung tin nhắn cần kiểm tra.");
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
                    Đánh giá cho {persona.display_name} (Bậc {planResult.decision.tier})
                  </p>
                  <Badge tone={STATUS_META[planResult.decision.status].tone}>
                    {STATUS_META[planResult.decision.status].label}
                  </Badge>
                </div>
                <p className="mt-2 text-[12px] text-muted">
                  Hạn mức tối đa hiện tại:{" "}
                  <span className="font-semibold text-ink">
                    {formatVND(planResult.decision.max_limit)}
                  </span>
                </p>
                {planResult.decision.reasons.length > 0 ? (
                  <ul className="mt-2.5 flex flex-col gap-1.5 text-[12px] text-body">
                    {planResult.decision.reasons.map((r, i) => (
                      <li key={i} className="rounded-[10px] bg-canvas px-3 py-2">
                        • {r.text_vi}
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
                      So sánh {filteredOptions.length} phương án phù hợp nhất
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
                              {opt.title_vi}
                            </p>
                            <Badge tone={opt.affordable ? "success" : "warning"}>
                              {isBest
                                ? "Đề xuất tốt nhất"
                                : opt.type === "pay_now"
                                  ? opt.affordable
                                    ? "Đủ số dư"
                                    : "Chưa đủ số dư"
                                  : opt.affordable
                                    ? "Phù hợp"
                                    : "Áp lực cao"}
                            </Badge>
                          </div>

                          {opt.type === "wait" ? (
                            <p className="mt-2 text-[12px] text-muted">
                              Tạm hoãn mua món này để bảo toàn quỹ dự phòng và tránh áp lực dòng tiền.
                            </p>
                          ) : opt.type === "pay_now" ? (
                            <div className="mt-2 flex flex-col gap-1 text-[12px] text-muted">
                              <div className="flex items-center justify-between">
                                <span>Thanh toán 1 lần:</span>
                                <span className="font-semibold text-ink">
                                  {formatVND(opt.total_cost)}
                                </span>
                              </div>
                              <p className="text-[11px]">
                                {opt.affordable
                                  ? "Số dư ví hiện tại đủ để trả thẳng ngay, không tốn phí hay chia kỳ."
                                  : "Số dư ví hiện tại chưa đủ để trả thẳng 1 lần — cân nhắc phương án tích lũy hoặc trả góp bên trên."}
                              </p>
                            </div>
                          ) : opt.type === "snpl" ? (
                            <div className="mt-2.5 flex flex-col gap-2">
                              <div className="grid grid-cols-2 gap-2 text-[12px] text-muted">
                                <div>
                                  Tích lũy trước (30%):{" "}
                                  <span className="font-semibold text-rose-deep">
                                    {formatVND(snplDeposit)}
                                  </span>
                                </div>
                                <div>
                                  Để dành / tháng:{" "}
                                  <span className="font-semibold text-ink">
                                    {formatVND(opt.monthly_payment)}
                                  </span>
                                </div>
                                <div>
                                  Thời gian đạt mốc:{" "}
                                  <span className="font-semibold text-ink">
                                    {opt.months > 0 ? `${opt.months} tháng` : "Dưới 1 tháng"}
                                  </span>
                                </div>
                                <div>
                                  Phần còn lại khi mua:{" "}
                                  <span className="font-semibold text-ink">
                                    {formatVND(Math.max(0, opt.total_cost - snplDeposit))}
                                  </span>
                                </div>
                              </div>
                              <Link
                                href="/goal"
                                className="inline-flex h-8 self-start items-center rounded-full border border-rose bg-white px-3 text-[11px] font-semibold text-rose-deep"
                              >
                                🐷 Tạo heo đất tích lũy ngay ›
                              </Link>
                            </div>
                          ) : (
                            <div className="mt-2.5 grid grid-cols-2 gap-2 text-[12px] text-muted">
                              <div>
                                Trả mỗi tháng:{" "}
                                <span className="font-semibold text-ink">
                                  {formatVND(opt.monthly_payment)}
                                </span>
                              </div>
                              <div>
                                Kỳ hạn:{" "}
                                <span className="font-semibold text-ink">
                                  {opt.months} tháng
                                </span>
                              </div>
                              {opt.down_payment > 0 ? (
                                <div>
                                  Cần trả trước:{" "}
                                  <span className="font-semibold text-rose-deep">
                                    {formatVND(opt.down_payment)}
                                  </span>
                                </div>
                              ) : null}
                              <div>
                                Tổng chi phí:{" "}
                                <span className="font-semibold text-ink">
                                  {formatVND(opt.total_cost)}
                                </span>
                              </div>
                              <div className="col-span-2 text-[11px]">
                                Khoản trả hàng tháng chiếm{" "}
                                <strong className={opt.affordable ? "text-success" : "text-danger"}>
                                  {Math.round(opt.payment_to_min_income * 100)}%
                                </strong>{" "}
                                thu nhập tháng thấp nhất{" "}
                                {opt.affordable ? "(trong ngưỡng an toàn ≤ 30%)." : "(vượt ngưỡng an toàn 30%)."}
                              </div>
                            </div>
                          )}

                          {opt.cashflow && opt.cashflow.length > 0 ? (
                            <div className="mt-3 border-t border-hairline pt-2.5">
                              <p className="mb-1.5 text-[11px] font-semibold text-muted">
                                Dòng tiền dự kiến ({opt.cashflow.length} tháng):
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
                                            ? `Thiếu ${formatVND(Math.abs(m.leftover))}`
                                            : `Dư ${formatVND(m.leftover)}`}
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
          {!optSummary ? (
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
                <h2 className="mb-2.5 text-[15px] font-bold text-ink">
                  Ngân sách theo danh mục
                </h2>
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
                        {c}
                      </option>
                    ))}
                  </select>
                  <input
                    type="number"
                    min={10000}
                    step={1}
                    value={newBudgetAmt}
                    onChange={(e) => setNewBudgetAmt(e.target.value)}
                    placeholder="Hạn mức (VND)"
                    className="h-9 rounded-[10px] border border-hairline-strong bg-canvas px-2.5 text-[12px] text-ink outline-none focus:border-rose"
                  />
                  <button
                    type="submit"
                    className="h-9 rounded-full bg-rose px-3.5 text-[12px] font-semibold text-white"
                  >
                    + Tạo
                  </button>
                </form>

                {Object.keys(currentBudgets).length === 0 ? (
                  <p className="text-[12px] text-muted">
                    Chưa có ngân sách danh mục nào. Chọn danh mục ở trên để tạo.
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
                            <span className="font-semibold text-ink">{cat}</span>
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
                              Lưu
                            </button>
                            <button
                              type="button"
                              onClick={() => setEditingBudgetCat(null)}
                              className="text-muted"
                            >
                              Huỷ
                            </button>
                          </div>
                        ) : (
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-medium text-ink">{cat}</span>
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
                                Sửa
                              </button>
                              <button
                                type="button"
                                onClick={() =>
                                  setBudgetConfirm({ kind: "delete", cat })
                                }
                                className="font-semibold text-danger"
                              >
                                Xóa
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
                    Đánh giá khả năng tiết kiệm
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
                    {optSummary.savingsGrade} ({optSummary.savingsRatePct}%)
                  </Badge>
                </div>
                <div className="mt-3 grid grid-cols-2 gap-2.5 rounded-[14px] bg-canvas p-3 text-[12px]">
                  <div>
                    <p className="text-muted">Thu nhập tháng</p>
                    <p className="mt-0.5 font-bold text-ink">
                      {formatVND(optSummary.monthlyIncome)}
                    </p>
                  </div>
                  <div>
                    <p className="text-muted">Còn dư / tiết kiệm</p>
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
                  Gợi ý phân bổ thu nhập (50 / 30 / 20)
                </h2>
                <p className="mt-0.5 text-[12px] text-muted">
                  Dựa trên thu nhập {formatVND(optSummary.monthlyIncome)}/tháng
                </p>
                <div className="mt-3 flex flex-col gap-2.5 text-[12px]">
                  {[
                    {
                      label: "50% Thiết yếu (ăn uống, nhà ở, học tập, hóa đơn)",
                      amount: optSummary.allocation.needs,
                      pct: 50,
                      bar: "bg-rose",
                    },
                    {
                      label: "30% Mong muốn (mua sắm, giải trí, cà phê)",
                      amount: optSummary.allocation.wants,
                      pct: 30,
                      bar: "bg-warning",
                    },
                    {
                      label: "20% Tiết kiệm & Quỹ khẩn cấp (heo đất)",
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
                      ✅ Ngân sách hiện tại đang ổn định
                    </h2>
                    <Badge tone="success">Đã tối ưu</Badge>
                  </div>
                  <p className="mt-1.5 text-[12px] leading-relaxed text-body">
                    Hạn mức ngân sách các danh mục trong hồ sơ hiện đã phù hợp với mục
                    tiêu tiết kiệm của bạn. Không cần điều chỉnh thêm — hãy tiếp tục
                    phát huy và duy trì chi tiêu theo kế hoạch nhé!
                  </p>
                </section>
              ) : (
                <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
                  <div className="mb-2.5 flex items-center justify-between gap-2">
                    <h2 className="text-[15px] font-bold text-ink">
                      Đề xuất điều chỉnh ngân sách
                    </h2>
                    <button
                      type="button"
                      onClick={() => setBudgetConfirm({ kind: "apply_all" })}
                      className="rounded-full bg-rose px-3 py-1 text-[11px] font-semibold text-white"
                    >
                      Áp dụng vào hồ sơ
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
                            {adj.categoryLabel}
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
                    Gợi ý cắt giảm chi tiêu
                  </h2>
                  <ul className="flex flex-col gap-2">
                    {optSummary.cutSuggestions.map((c) => (
                      <li
                        key={c.label}
                        className="rounded-[12px] border border-hairline bg-blush-50/70 p-3 text-[12px]"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-ink">{c.label}</span>
                          <Badge tone="success">
                            Tiết kiệm ~{formatVND(c.cutAmount)}/tháng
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
                  Gợi ý thay đổi thói quen chi tiêu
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
                Nội dung tin nhắn nghi ngờ
              </label>
              <textarea
                rows={4}
                value={scamText}
                onChange={(e) => setScamText(e.target.value)}
                placeholder="Dán tin nhắn mời vay, việc nhẹ lương cao, yêu cầu chuyển phí..."
                className="w-full rounded-[12px] border border-hairline-strong bg-canvas p-3 text-[13px] text-ink outline-none focus:border-rose"
              />
            </div>

            <button
              type="button"
              onClick={() =>
                setScamText(
                  "Vay duyệt trong 5 phút không cần thẩm định, chuyển phí hồ sơ 500k vào STK cá nhân để nhận giải ngân ngay",
                )
              }
              className="self-start text-[12px] font-medium text-rose-deep underline"
            >
              Dùng mẫu tin nhắn lừa đảo để thử
            </button>

            <button
              type="submit"
              disabled={scamLoading}
              className="inline-flex h-11 w-full items-center justify-center rounded-full bg-rose text-[14px] font-semibold text-white disabled:opacity-60"
            >
              {scamLoading ? "Đang quét dấu hiệu..." : "Kiểm tra ngay (Scam Guard)"}
            </button>
          </form>

          {scamError ? <ErrorNote message={scamError} /> : null}

          {scamResult ? (
            <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
              <div className="flex items-center justify-between gap-2">
                <p className="text-[14px] font-bold text-ink">Kết quả Scam Guard</p>
                <Badge tone={RISK_META[scamResult.risk].tone}>
                  {RISK_META[scamResult.risk].label} ({Math.round(scamResult.score * 100)}%)
                </Badge>
              </div>
              <p className="mt-2.5 text-[13px] leading-relaxed text-ink">
                {scamResult.advice_vi}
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
                    Dấu hiệu phát hiện ({scamResult.signals.length}):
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
                          {sig.source === "llm" ? "AI phát hiện" : "Quy tắc"}
                        </span>
                      </div>
                      <p className="mt-0.5 text-body">{sig.reason_vi}</p>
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
            ? "Xác nhận xóa ngân sách?"
            : "Xác nhận thay đổi ngân sách?"
        }
        description={
          budgetConfirm?.kind === "delete"
            ? `Bạn có chắc muốn xóa hạn mức ngân sách cho danh mục "${budgetConfirm.cat}"?`
            : budgetConfirm?.kind === "edit"
              ? `Cập nhật hạn mức ngân sách "${budgetConfirm.cat}" thành ${formatVND(budgetConfirm.amt)}?`
              : "Áp dụng toàn bộ hạn mức ngân sách đề xuất vào Tài khoản cá nhân của bạn?"
        }
        confirmLabel={budgetConfirm?.kind === "delete" ? "Xóa ngân sách" : "Xác nhận"}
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
