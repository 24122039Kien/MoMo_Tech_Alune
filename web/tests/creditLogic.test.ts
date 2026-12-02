import { describe, expect, it } from "vitest";

import { guidanceForFactor, relatedTransactionsForFactor } from "@/features/credit/logic";
import type { CreditFactor, EvidenceItem } from "@/lib/api";
import type { Transaction } from "@/lib/types";

function factor(feature: string, direction: "+" | "-"): CreditFactor {
  return {
    feature,
    label_vi: feature,
    direction,
    impact: 0.2,
    sentence_vi: "",
    evidence_id: `ev_feat_${feature}`,
  };
}

function tx(tx_id: string, amount: number, category: string): Transaction {
  return {
    tx_id,
    ts: "2026-11-20T12:00:00+07:00",
    amount,
    category,
    counterparty: "x",
    counterparty_type: "merchant",
    note: "",
  } as Transaction;
}

describe("guidance for a credit factor", () => {
  it("talks about bills for every bill feature of the model", () => {
    // A bill factor once got the advice for irregular income (bug found 01/12)
    for (const feature of ["late_bills_6m", "n_late_months", "pay_ratio_mean", "n_full_pay"]) {
      const bad = guidanceForFactor(factor(feature, "-"));
      expect(bad.where).toMatch(/hóa đơn/);
    }
  });

  it("praises a good factor and warns about a bad one", () => {
    const good = guidanceForFactor(factor("late_bills_6m", "+"));
    const bad = guidanceForFactor(factor("late_bills_6m", "-"));
    expect(good.where).not.toBe(bad.where);
  });
});

describe("transactions shown under a factor", () => {
  const all = [
    tx("a", -50_000, "food"),
    tx("b", -100_000, "bill_utility"),
    tx("c", 3_000_000, "income_parttime"),
    tx("d", -50_000, "piggy_in"),
  ];

  it("are the evidence's own transactions when it lists them", () => {
    const ev = { evidence_id: "e", kind: "feature", label_vi: "", tx_ids: ["c"] } as EvidenceItem;
    expect(relatedTransactionsForFactor(factor("late_bills_6m", "-"), ev, all).map((t) => t.tx_id)).toEqual(["c"]);
  });

  it("otherwise follow the feature: bills, income, piggy deposits", () => {
    const ids = (feature: string) =>
      relatedTransactionsForFactor(factor(feature, "+"), undefined, all).map((t) => t.tx_id);
    expect(ids("late_bills_6m")).toEqual(["b"]);
    expect(ids("income_months_active")).toEqual(["c"]);
    expect(ids("piggy_deposits_6m")).toEqual(["d"]);
  });
});
