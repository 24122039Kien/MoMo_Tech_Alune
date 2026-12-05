"use client";

import type { ChatResponse } from "@/lib/api";
import type { Category } from "@/lib/types";

export interface QuickExpenseDraft {
  kind: "expense" | "income";
  amount: number;
  counterparty: string;
  category: Category;
  recordedTxId?: string;
}

export interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  text: string;
  time?: string;
  response?: ChatResponse;
  quickDraft?: QuickExpenseDraft;
  /** Piggy bank created from this turn's "create fund" suggestion card (so the card shows "Created") */
  createdPiggyId?: string;
  error?: string;
}

export interface ChatSession {
  id: string;
  conversationId?: string;
  title: string;
  updatedAt: string; // ISO
  messages: ChatTurn[];
}

const MAX_SESSIONS = 25;
const MAX_TURNS_PER_SESSION = 50;

function storageKey(userId: string): string {
  return `alune.chat.sessions.${userId}`;
}

export function makeChatId(prefix: string): string {
  return `${prefix}_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
}

export function autoTitleFromMessage(text: string): string {
  const clean = text.trim().replace(/\s+/g, " ");
  if (!clean) return "Cuộc trò chuyện mới";
  return clean.length > 44 ? `${clean.slice(0, 44)}…` : clean;
}

export function formatSessionTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const hh = String(d.getHours()).padStart(2, "0");
  const mm = String(d.getMinutes()).padStart(2, "0");
  const dd = String(d.getDate()).padStart(2, "0");
  const mo = String(d.getMonth() + 1).padStart(2, "0");
  return `${hh}:${mm} · ${dd}/${mo}`;
}

export function loadChatSessions(userId: string): ChatSession[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(storageKey(userId));
    if (raw) {
      const parsed = JSON.parse(raw) as unknown;
      if (Array.isArray(parsed)) {
        return (parsed as ChatSession[])
          .filter((s) => s && typeof s.id === "string" && Array.isArray(s.messages))
          .sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
      }
    }
    // Automatically migrate legacy chat data from sessionStorage (if present) into the sessions list
    const legacyRaw = window.sessionStorage.getItem(`alune.chat.${userId}`);
    if (legacyRaw) {
      const legacy = JSON.parse(legacyRaw) as {
        conversationId?: string;
        messages?: ChatTurn[];
      };
      if (Array.isArray(legacy.messages) && legacy.messages.length > 0) {
        const firstUser = legacy.messages.find((m) => m.role === "user")?.text ?? "";
        const migrated: ChatSession = {
          id: `cs_${Date.now()}`,
          conversationId: legacy.conversationId,
          title: autoTitleFromMessage(firstUser),
          updatedAt: new Date().toISOString(),
          messages: legacy.messages.slice(-MAX_TURNS_PER_SESSION),
        };
        saveChatSessions(userId, [migrated]);
        return [migrated];
      }
    }
  } catch {
    // ignore storage errors
  }
  return [];
}

export function saveChatSessions(userId: string, sessions: ChatSession[]): void {
  if (typeof window === "undefined") return;
  try {
    const trimmed = [...sessions]
      .sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
      .slice(0, MAX_SESSIONS)
      .map((s) => ({
        ...s,
        messages: s.messages.slice(-MAX_TURNS_PER_SESSION),
      }));
    window.localStorage.setItem(storageKey(userId), JSON.stringify(trimmed));
  } catch {
    // ignore storage quota errors
  }
}

export function upsertChatSession(
  userId: string,
  session: ChatSession,
): ChatSession[] {
  const existing = loadChatSessions(userId);
  const next = [session, ...existing.filter((s) => s.id !== session.id)];
  saveChatSessions(userId, next);
  return next.sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
}

export function renameChatSession(
  userId: string,
  sessionId: string,
  newTitle: string,
): ChatSession[] {
  const clean = newTitle.trim();
  if (!clean) return loadChatSessions(userId);
  const next = loadChatSessions(userId).map((s) =>
    s.id === sessionId ? { ...s, title: clean.slice(0, 60) } : s,
  );
  saveChatSessions(userId, next);
  return next;
}

export function deleteChatSession(
  userId: string,
  sessionId: string,
): ChatSession[] {
  const next = loadChatSessions(userId).filter((s) => s.id !== sessionId);
  saveChatSessions(userId, next);
  return next;
}
