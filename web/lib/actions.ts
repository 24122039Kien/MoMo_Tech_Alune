"use client";

import type { Piggybank } from "@/lib/types";

export interface SimulatedInstallment {
  id: string;
  title: string;
  monthlyPayment: number;
  months: number;
  totalCost: number;
  createdAt: string;
}

export interface SimulatedTransfer {
  id: string;
  recipientName: string;
  recipientAccount: string;
  amount: number;
  note: string;
  level: "B" | "C";
  createdAt: string;
}

export interface SessionOverlay {
  extraPiggies: Piggybank[];
  piggyTopups: Record<string, number>;
  installments: SimulatedInstallment[];
  transfers: SimulatedTransfer[];
}

const EMPTY_OVERLAY: SessionOverlay = {
  extraPiggies: [],
  piggyTopups: {},
  installments: [],
  transfers: [],
};

function keyOf(userId: string): string {
  return `alune.overlay.${userId}`;
}

export function loadOverlay(userId: string): SessionOverlay {
  if (typeof window === "undefined") return EMPTY_OVERLAY;
  try {
    const raw = window.localStorage.getItem(keyOf(userId));
    if (!raw) return EMPTY_OVERLAY;
    const parsed = JSON.parse(raw) as Partial<SessionOverlay>;
    return {
      extraPiggies: parsed.extraPiggies ?? [],
      piggyTopups: parsed.piggyTopups ?? {},
      installments: parsed.installments ?? [],
      transfers: parsed.transfers ?? [],
    };
  } catch {
    return EMPTY_OVERLAY;
  }
}

export function saveOverlay(userId: string, overlay: SessionOverlay): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(keyOf(userId), JSON.stringify(overlay));
  } catch {
    // ignore storage errors
  }
}

export function resetOverlay(userId: string): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(keyOf(userId));
  } catch {
    // ignore
  }
}

export function addSimulatedPiggy(
  userId: string,
  goalName: string,
  goalAmount: number,
  initialSaved = 0,
): Piggybank {
  const overlay = loadOverlay(userId);
  const created: Piggybank = {
    piggy_id: `pg_sim_${Date.now().toString(36)}`,
    goal_name: goalName,
    goal_amount: Math.max(100_000, Math.round(goalAmount)),
    saved_amount: Math.max(0, Math.round(initialSaved)),
  };
  saveOverlay(userId, {
    ...overlay,
    extraPiggies: [created, ...overlay.extraPiggies],
  });
  return created;
}

export function removeSimulatedPiggy(userId: string, piggyId: string): void {
  const overlay = loadOverlay(userId);
  saveOverlay(userId, {
    ...overlay,
    extraPiggies: overlay.extraPiggies.filter((p) => p.piggy_id !== piggyId),
  });
}

export function topupPiggy(userId: string, piggyId: string, delta: number): void {
  const overlay = loadOverlay(userId);
  const current = overlay.piggyTopups[piggyId] ?? 0;
  saveOverlay(userId, {
    ...overlay,
    piggyTopups: {
      ...overlay.piggyTopups,
      [piggyId]: Math.max(0, current + delta),
    },
  });
}

export function recordInstallment(
  userId: string,
  item: Omit<SimulatedInstallment, "id" | "createdAt">,
): SimulatedInstallment {
  const overlay = loadOverlay(userId);
  const created: SimulatedInstallment = {
    ...item,
    id: `ins_${Date.now().toString(36)}`,
    createdAt: new Date().toISOString(),
  };
  saveOverlay(userId, {
    ...overlay,
    installments: [created, ...overlay.installments],
  });
  return created;
}

export function recordTransfer(
  userId: string,
  tx: Omit<SimulatedTransfer, "id" | "createdAt">,
): SimulatedTransfer {
  const overlay = loadOverlay(userId);
  const created: SimulatedTransfer = {
    ...tx,
    id: `tr_${Date.now().toString(36)}`,
    createdAt: new Date().toISOString(),
  };
  saveOverlay(userId, {
    ...overlay,
    transfers: [created, ...overlay.transfers],
  });
  return created;
}
