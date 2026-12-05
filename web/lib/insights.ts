import { CATEGORY_LABEL } from "@/lib/categories";
import { formatDayMonth, SIM_TODAY } from "@/lib/format";
import type { Category, Transaction } from "@/lib/types";

import { t } from "@/lib/i18n";
export type Granularity = "day" | "month" | "year";

const MONTH_SHORT_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export interface SeriesPoint {
  key: string;
  label: string;
  expense: number;
  income: number;
}

export interface CategorySlice {
  category: Category;
  label: string;
  total: number;
  pct: number;
  count: number;
}

export interface AnomalyItem {
  tx: Transaction;
  ratioToAvg: number;
}

export interface MonthPrediction {
  spentSoFar: number;
  dayOfMonth: number;
  daysInMonth: number;
  dailyBurn: number;
  projectedTotal: number;
  budget: number;
  overBudget: boolean;
  diffFromBudget: number;
}

export interface MonthComparison {
  month: string;
  label: string;
  expense: number;
  income: number;
}

export interface BudgetAdjustment {
  categoryLabel: string;
  actual: number;
  suggested: number;
  reason: string;
}

export interface OptimizationSummary {
  monthlyIncome: number;
  monthlyExpense: number;
  savingsAmount: number;
  savingsRatePct: number;
  savingsGrade: "Tốt" | "Trung bình" | "Cần cải thiện";
  isBudgetOptimal: boolean;
  plannedBudgetTotal: number;
  plannedBudgetPct: number;
  isPlannedOverIncome: boolean;
  isPlannedOverOptimal: boolean;
  allocation: {
    needs: number; // 50%
    wants: number; // 30%
    savings: number; // 20%
  };
  cutSuggestions: { label: string; current: number; cutAmount: number; tip: string }[];
  adjustments: BudgetAdjustment[];
  habitTips: string[];
}

/** Real expense: excludes piggy bank deposits (still your own money). */
export function isExpense(tx: Transaction): boolean {
  return tx.amount < 0 && tx.category !== "piggy_in";
}

/** Real income: excludes withdrawals from the piggy bank back to the wallet. */
export function isIncome(tx: Transaction): boolean {
  return tx.amount > 0 && tx.category !== "piggy_out";
}

export function buildPeriodSeries(
  txs: Transaction[],
  granularity: Granularity,
): SeriesPoint[] {
  const end = new Date(`${SIM_TODAY}T00:00:00Z`);
  const map = new Map<string, { label: string; expense: number; income: number }>();

  if (granularity === "day") {
    for (let i = 13; i >= 0; i--) {
      const d = new Date(end);
      d.setUTCDate(end.getUTCDate() - i);
      const iso = d.toISOString().slice(0, 10);
      map.set(iso, { label: formatDayMonth(iso), expense: 0, income: 0 });
    }
    for (const tx of txs) {
      const entry = map.get(tx.ts.slice(0, 10));
      if (!entry) continue;
      if (isIncome(tx)) entry.income += tx.amount;
      else if (isExpense(tx)) entry.expense += Math.abs(tx.amount);
    }
  } else if (granularity === "month") {
    const endYear = end.getUTCFullYear();
    const endMonth = end.getUTCMonth(); // 0-based
    for (let i = 5; i >= 0; i--) {
      const d = new Date(Date.UTC(endYear, endMonth - i, 1));
      const key = `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}`;
      const label = t(`T${d.getUTCMonth() + 1}`, MONTH_SHORT_EN[d.getUTCMonth()]);
      map.set(key, { label, expense: 0, income: 0 });
    }
    for (const tx of txs) {
      const entry = map.get(tx.ts.slice(0, 7));
      if (!entry) continue;
      if (isIncome(tx)) entry.income += tx.amount;
      else if (isExpense(tx)) entry.expense += Math.abs(tx.amount);
    }
  } else {
    const endYear = end.getUTCFullYear();
    for (let y = endYear - 2; y <= endYear; y++) {
      map.set(String(y), { label: String(y), expense: 0, income: 0 });
    }
    for (const tx of txs) {
      const entry = map.get(tx.ts.slice(0, 4));
      if (!entry) continue;
      if (isIncome(tx)) entry.income += tx.amount;
      else if (isExpense(tx)) entry.expense += Math.abs(tx.amount);
    }
  }

  return Array.from(map.entries()).map(([key, v]) => ({
    key,
    label: v.label,
    expense: v.expense,
    income: v.income,
  }));
}

export function computeCategoryBreakdown(txs: Transaction[]): CategorySlice[] {
  const totals = new Map<Category, { total: number; count: number }>();
  let grandTotal = 0;

  for (const tx of txs) {
    if (!isExpense(tx)) continue;
    const abs = Math.abs(tx.amount);
    grandTotal += abs;
    const prev = totals.get(tx.category) ?? { total: 0, count: 0 };
    totals.set(tx.category, { total: prev.total + abs, count: prev.count + 1 });
  }

  return Array.from(totals.entries())
    .map(([category, v]) => ({
      category,
      label: CATEGORY_LABEL[category] ?? category,
      total: v.total,
      pct: grandTotal > 0 ? Math.round((v.total / grandTotal) * 100) : 0,
      count: v.count,
    }))
    .sort((a, b) => b.total - a.total);
}

export function detectAnomalies(txs: Transaction[]): AnomalyItem[] {
  const expenses = txs.filter(isExpense);
  if (expenses.length < 3) return [];
  const avg =
    expenses.reduce((s, t) => s + Math.abs(t.amount), 0) / expenses.length;
  const threshold = Math.max(avg * 1.9, 200_000);

  return expenses
    .filter((t) => Math.abs(t.amount) >= threshold)
    .map((tx) => ({
      tx,
      ratioToAvg: Number((Math.abs(tx.amount) / Math.max(avg, 1)).toFixed(1)),
    }))
    .sort((a, b) => Math.abs(b.tx.amount) - Math.abs(a.tx.amount))
    .slice(0, 4);
}

export function predictMonthEndSpending(
  txs: Transaction[],
  budgetOverride?: number,
): MonthPrediction {
  const thisMonth = SIM_TODAY.slice(0, 7);
  const [y, m, d] = SIM_TODAY.split("-").map(Number);
  const daysInMonth = new Date(Date.UTC(y, m, 0)).getUTCDate();
  const dayOfMonth = Math.max(1, d);

  let spentSoFar = 0;
  let incomeThisMonth = 0;
  for (const tx of txs) {
    if (tx.ts.slice(0, 7) !== thisMonth) continue;
    if (isIncome(tx)) incomeThisMonth += tx.amount;
    else if (isExpense(tx)) spentSoFar += Math.abs(tx.amount);
  }

  const dailyBurn = Math.round(spentSoFar / dayOfMonth);
  const projectedTotal = Math.round(dailyBurn * daysInMonth);
  const budget = budgetOverride && budgetOverride > 0 ? budgetOverride : incomeThisMonth || 3_000_000;
  const diffFromBudget = projectedTotal - budget;

  return {
    spentSoFar,
    dayOfMonth,
    daysInMonth,
    dailyBurn,
    projectedTotal,
    budget,
    overBudget: projectedTotal > budget,
    diffFromBudget,
  };
}

export function buildMonthComparisons(txs: Transaction[]): MonthComparison[] {
  return buildPeriodSeries(txs, "month")
    .slice(-4)
    .map((p) => ({
      month: p.key,
      label: p.label,
      expense: p.expense,
      income: p.income,
    }));
}

export function evaluateSavingsAndAllocation(
  txs: Transaction[],
  profileMonthlyIncome?: number,
  currentBudgets?: Record<string, string>,
): OptimizationSummary {
  const thisMonth = SIM_TODAY.slice(0, 7);
  let monthIncome = 0;
  let monthExpense = 0;
  let piggyCount = 0;
  let smallExpenseCount = 0;

  for (const tx of txs) {
    if (tx.category === "piggy_in") piggyCount += 1;
    if (tx.ts.slice(0, 7) !== thisMonth) continue;
    if (isIncome(tx)) monthIncome += tx.amount;
    else if (isExpense(tx)) {
      const abs = Math.abs(tx.amount);
      monthExpense += abs;
      if (abs <= 80_000) smallExpenseCount += 1;
    }
  }

  const monthlyIncome =
    monthIncome > 0
      ? monthIncome
      : profileMonthlyIncome && profileMonthlyIncome > 0
        ? profileMonthlyIncome
        : 3_000_000;
  const savingsAmount = monthlyIncome - monthExpense;
  const savingsRatePct =
    monthlyIncome > 0 ? Math.round((savingsAmount / monthlyIncome) * 100) : 0;

  const savingsGrade: OptimizationSummary["savingsGrade"] =
    savingsRatePct >= 20
      ? "Tốt"
      : savingsRatePct >= 10
        ? "Trung bình"
        : "Cần cải thiện";

  const allocation = {
    needs: Math.round(monthlyIncome * 0.5),
    wants: Math.round(monthlyIncome * 0.3),
    savings: Math.round(monthlyIncome * 0.2),
  };

  // Only count current-month spending: the figures below are labeled "/month" and compared to monthly income,
  // so we must not sum the entire transaction history.
  const breakdown = computeCategoryBreakdown(txs.filter((tx) => tx.ts.slice(0, 7) === thisMonth));
  const discretionary: Category[] = ["shopping", "entertainment", "food", "p2p_out"];
  const wantCategories: Category[] = ["shopping", "entertainment", "p2p_out"];
  const wantsSpent = breakdown
    .filter((b) => wantCategories.includes(b.category))
    .reduce((sum, b) => sum + b.total, 0);

  const plannedBudgetTotal = Object.values(currentBudgets ?? {}).reduce(
    (sum, v) => sum + (Number(v) > 0 ? Number(v) : 0),
    0,
  );
  const plannedBudgetPct =
    monthlyIncome > 0 ? Math.round((plannedBudgetTotal / monthlyIncome) * 100) : 0;
  const isPlannedOverIncome = plannedBudgetTotal > monthlyIncome;
  const isPlannedOverOptimal = plannedBudgetTotal > monthlyIncome * 0.8;

  // Budget is optimal if savings >= 20%, actual total spending <= 80% of income,
  // discretionary spending <= 30%, AND total planned category limits do not exceed 80% of income
  const isBudgetOptimal =
    savingsRatePct >= 20 &&
    monthExpense <= monthlyIncome * 0.8 &&
    wantsSpent <= allocation.wants &&
    !isPlannedOverOptimal;

  const cutSuggestions = isBudgetOptimal
    ? []
    : breakdown
        .filter((b) => discretionary.includes(b.category) && b.total > 0)
        .slice(0, 3)
        .map((b) => {
          const rate = b.category === "shopping" || b.category === "entertainment" ? 0.25 : 0.15;
          const cutAmount = Math.round((b.total * rate) / 10_000) * 10_000;
          const tip =
            b.category === "shopping"
              ? t("Áp dụng quy tắc chờ 48 giờ trước khi đặt mua các món không cấp thiết.", "Wait 48 hours before buying anything non-essential.")
              : b.category === "entertainment"
                ? t("Đặt hạn mức cố định cho giải trí mỗi tuần thay vì chi theo cảm hứng.", "Set a fixed weekly entertainment budget instead of spending on impulse.")
                : b.category === "food"
                  ? t("Tự nấu hoặc mang nước 3–4 buổi/tuần để giảm chi ăn ngoài.", "Cook or bring drinks 3–4 times a week to spend less eating out.")
                  : t("Rà soát lại các khoản chuyển khoản nhỏ lẻ trong tháng.", "Review this month's small transfers.");
          return {
            label: b.label,
            current: b.total,
            cutAmount: Math.max(cutAmount, 20_000),
            tip,
          };
        });

  const adjustments: BudgetAdjustment[] = isBudgetOptimal
    ? []
    : breakdown
        .slice(0, 4)
        .map((b) => {
          const isWant = discretionary.includes(b.category);
          const suggested = isWant
            ? Math.max(50_000, Math.round((b.total * 0.85) / 50_000) * 50_000)
            : Math.max(50_000, Math.round((b.total * 1.05) / 50_000) * 50_000);
          return {
            categoryLabel: b.label,
            actual: b.total,
            suggested,
            reason: isWant
              ? t("Giảm 15% so với mức chi hiện tại để tăng phần tiết kiệm.", "15% less than now, to save more.")
              : t("Giữ thêm 5% đệm an toàn cho chi phí thiết yếu.", "A 5% buffer for essential costs."),
          };
        })
        .filter((adj) => {
          if (Math.abs(adj.suggested - adj.actual) < 50_000) return false;
          // Skip suggesting an adjustment if the user already applied or set a budget matching the recommendation
          const savedRaw = currentBudgets?.[adj.categoryLabel];
          const savedVal = savedRaw ? Number(savedRaw) : NaN;
          if (Number.isFinite(savedVal) && savedVal > 0) {
            if (Math.abs(savedVal - adj.suggested) < 50_000) return false;
            if (adj.suggested < adj.actual && savedVal <= adj.suggested) return false;
          }
          return true;
        });

  const effectiveOptimal =
    (isBudgetOptimal || adjustments.length === 0) && !isPlannedOverOptimal;

  const habitTips: string[] = [];
  if (smallExpenseCount >= 3) {
    habitTips.push(
      t(
        `Bạn có ${smallExpenseCount} khoản chi nhỏ (≤ 80k) trong tháng — gộp ngân sách tiêu vặt theo tuần sẽ dễ kiểm soát hơn.`,
        `You made ${smallExpenseCount} small purchases (≤ 80k) this month — a weekly pocket-money budget makes them easier to control.`,
      ),
    );
  }
  if (piggyCount === 0) {
    habitTips.push(
      t(
        "Chưa có lần nạp heo đất nào gần đây: hãy trích tự động 50k–100k ngay khi vừa nhận thu nhập.",
        "No recent piggy bank deposits: set aside 50k–100k as soon as you get paid.",
      ),
    );
  } else {
    habitTips.push(
      t(
        `Bạn đã nạp heo đất ${piggyCount} lần — hãy giữ nhịp đều mỗi tuần để quỹ dự phòng tăng dần.`,
        `You have saved in your piggy bank ${piggyCount} times — keep a weekly rhythm so your emergency fund keeps growing.`,
      ),
    );
  }
  if (savingsRatePct < 20) {
    habitTips.push(
      t(
        "Tỷ lệ tiết kiệm hiện dưới mốc 20% khuyến nghị — ưu tiên trích tiền tiết kiệm trước khi chi cho mua sắm.",
        "Your savings rate is below the recommended 20% — put money aside before shopping.",
      ),
    );
  } else {
    habitTips.push(
      t(
        `Tỷ lệ tiết kiệm đạt ${savingsRatePct}% (≥ 20%) — bạn đang duy trì kỷ luật tài chính rất tốt.`,
        `Your savings rate is ${savingsRatePct}% (≥ 20%) — great financial discipline.`,
      ),
    );
  }

  return {
    monthlyIncome,
    monthlyExpense: monthExpense,
    savingsAmount,
    savingsRatePct,
    savingsGrade,
    isBudgetOptimal: effectiveOptimal,
    plannedBudgetTotal,
    plannedBudgetPct,
    isPlannedOverIncome,
    isPlannedOverOptimal,
    allocation,
    cutSuggestions,
    adjustments,
    habitTips,
  };
}

export interface FinancialHealthScore {
  score: number;
  grade: "Rất khỏe" | "Khá ổn" | "Cần chú ý";
  pillars: { label: string; score: number; max: number }[];
}

export function computeHealthScore(txs: Transaction[]): FinancialHealthScore {
  const opt = evaluateSavingsAndAllocation(txs);
  const pred = predictMonthEndSpending(txs);
  const anomalies = detectAnomalies(txs);
  const piggyCount = txs.filter((t) => t.category === "piggy_in").length;

  const savingsPts =
    opt.savingsRatePct >= 20
      ? 25
      : opt.savingsRatePct >= 10
        ? 18
        : opt.savingsRatePct > 0
          ? 12
          : 5;

  const budgetPts = !pred.overBudget
    ? 25
    : pred.diffFromBudget <= pred.budget * 0.15
      ? 15
      : 6;

  const stabilityPts =
    anomalies.length === 0 ? 25 : anomalies.length === 1 ? 18 : 10;

  const habitPts = piggyCount >= 3 ? 25 : piggyCount >= 1 ? 17 : 8;

  const score = savingsPts + budgetPts + stabilityPts + habitPts;
  const grade: FinancialHealthScore["grade"] =
    score >= 80 ? "Rất khỏe" : score >= 60 ? "Khá ổn" : "Cần chú ý";

  return {
    score,
    grade,
    pillars: [
      { label: "Tỷ lệ tiết kiệm", score: savingsPts, max: 25 },
      { label: "Tuân thủ ngân sách", score: budgetPts, max: 25 },
      { label: "Chi tiêu ổn định", score: stabilityPts, max: 25 },
      { label: "Kỷ luật heo đất", score: habitPts, max: 25 },
    ],
  };
}

export interface DetectedSubscription {
  key: string;
  name: string;
  avgAmount: number;
  monthsCount: number;
  category: string;
  estimatedNextDate: string;
}

/** Automatically detect recurring expenses from transaction history (≥ 2 distinct months). */
export function detectRecurringSubscriptions(
  txs: Transaction[],
): DetectedSubscription[] {
  const groups = new Map<
    string,
    {
      name: string;
      months: Set<string>;
      amounts: number[];
      latestTs: string;
      category: Category;
    }
  >();

  for (const tx of txs) {
    if (!isExpense(tx)) continue;
    if (
      tx.category === "food" ||
      tx.category === "transport" ||
      tx.category === "p2p_out"
    ) {
      continue;
    }
    const norm = tx.counterparty.trim().toLowerCase();
    if (!norm) continue;
    const mo = tx.ts.slice(0, 7);
    const entry = groups.get(norm) ?? {
      name: tx.counterparty.trim(),
      months: new Set<string>(),
      amounts: [],
      latestTs: tx.ts,
      category: tx.category,
    };
    entry.months.add(mo);
    entry.amounts.push(Math.abs(tx.amount));
    if (tx.ts > entry.latestTs) entry.latestTs = tx.ts;
    groups.set(norm, entry);
  }

  const detected: DetectedSubscription[] = [];
  for (const [key, g] of groups.entries()) {
    if (g.months.size < 2) continue;
    const avg =
      Math.round(
        g.amounts.reduce((s, a) => s + a, 0) / g.amounts.length / 1000,
      ) * 1000;
    if (avg < 10_000) continue;

    const lastDate = new Date(`${g.latestTs.slice(0, 10)}T00:00:00Z`);
    if (!Number.isNaN(lastDate.getTime())) {
      lastDate.setUTCMonth(lastDate.getUTCMonth() + 1);
    }
    const estimatedNextDate = !Number.isNaN(lastDate.getTime())
      ? lastDate.toISOString().slice(0, 10)
      : SIM_TODAY;

    const catLabel =
      g.category === "bill_phone"
        ? "Viễn thông"
        : g.category === "entertainment"
          ? "Giải trí"
          : g.category === "tuition"
            ? "Học tập"
            : "Tiện ích";

    detected.push({
      key,
      name: g.name,
      avgAmount: avg,
      monthsCount: g.months.size,
      category: catLabel,
      estimatedNextDate,
    });
  }

  return detected.sort((a, b) => b.avgAmount - a.avgAmount);
}
