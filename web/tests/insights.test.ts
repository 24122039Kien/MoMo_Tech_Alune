import { describe, expect, it } from "vitest";

import { detectAnomalies, isExpense, isIncome } from "@/lib/insights";
import type { Transaction } from "@/lib/types";

function tx(amount: number, category: string, id = `t${amount}${category}`): Transaction {
  return {
    tx_id: id,
    ts: "2026-11-20T12:00:00+07:00",
    amount,
    category,
    counterparty: "x",
    counterparty_type: "merchant",
    note: "",
  } as Transaction;
}

describe("income and spending", () => {
  it("does not count money moved into or out of the piggy bank", () => {
    // The piggy bank is still the user's money: moving it is neither spending nor income
    expect(isExpense(tx(-50_000, "piggy_in"))).toBe(false);
    expect(isIncome(tx(50_000, "piggy_out"))).toBe(false);
    expect(isExpense(tx(-50_000, "food"))).toBe(true);
    expect(isIncome(tx(3_000_000, "income_parttime"))).toBe(true);
  });
});

describe("unusual spending", () => {
  it("needs at least three expenses", () => {
    expect(detectAnomalies([tx(-900_000, "shopping"), tx(-30_000, "food")])).toEqual([]);
  });

  it("flags an expense far above the average, never a piggy deposit", () => {
    const txs = [
      ...Array.from({ length: 6 }, (_, i) => tx(-40_000, "food", `f${i}`)),
      tx(-1_500_000, "shopping"),
      tx(-2_000_000, "piggy_in"),
    ];
    const flagged = detectAnomalies(txs);
    expect(flagged.map((a) => a.tx.category)).toEqual(["shopping"]);
  });
});
