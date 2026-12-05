"use client";

import { useSyncExternalStore } from "react";

import { findPersona } from "@/lib/data";
import { buildRegisteredPersona, getRegisteredUsers } from "@/lib/profile";
import type { Persona } from "@/lib/types";

const STORAGE_KEY = "alune.persona";
const listeners = new Set<() => void>();

function subscribe(callback: () => void): () => void {
  listeners.add(callback);
  window.addEventListener("storage", callback);
  return () => {
    listeners.delete(callback);
    window.removeEventListener("storage", callback);
  };
}

function readCookie(name: string): string | null {
  try {
    const prefix = `${encodeURIComponent(name)}=`;
    for (const part of document.cookie.split(";")) {
      const trimmed = part.trim();
      if (trimmed.startsWith(prefix)) {
        return decodeURIComponent(trimmed.slice(prefix.length)) || null;
      }
    }
  } catch {
    // Ignore if cookies are unavailable.
  }
  return null;
}

function writeCookie(name: string, value: string | null): void {
  try {
    if (value) {
      document.cookie = `${encodeURIComponent(name)}=${encodeURIComponent(value)}; path=/; max-age=2592000; SameSite=Lax`;
    } else {
      document.cookie = `${encodeURIComponent(name)}=; path=/; max-age=0; SameSite=Lax`;
    }
  } catch {
    // Ignore if cookies are blocked.
  }
}

function readPersonaId(): string | null {
  try {
    const fromLocal = window.localStorage.getItem(STORAGE_KEY);
    if (fromLocal) return fromLocal;
  } catch {
    // Fallback to sessionStorage/cookie below.
  }
  try {
    const fromSession = window.sessionStorage.getItem(STORAGE_KEY);
    if (fromSession) return fromSession;
  } catch {
    // Fallback to cookie.
  }
  return readCookie(STORAGE_KEY);
}

/** Persist the active persona (localStorage + sessionStorage + cookie for reliability across mobile browsers). */
export function setPersonaId(id: string | null): void {
  try {
    if (id) window.localStorage.setItem(STORAGE_KEY, id);
    else window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    // Browser blocked localStorage.
  }
  try {
    if (id) window.sessionStorage.setItem(STORAGE_KEY, id);
    else window.sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // Browser blocked sessionStorage.
  }
  writeCookie(STORAGE_KEY, id);
  listeners.forEach((listener) => listener());
}

/** `undefined` while unknown (SSR or hydrating), `null` when none is selected. */
export function usePersonaId(): string | null | undefined {
  return useSyncExternalStore(subscribe, readPersonaId, () => undefined);
}

export type PersonaState =
  | { status: "loading" }
  | { status: "none" }
  | { status: "ready"; persona: Persona };

function findAnyPersona(id: string): Persona | undefined {
  const demo = findPersona(id);
  if (demo) return demo;
  const reg = getRegisteredUsers().find((u) => u.persona_id === id);
  if (reg) return buildRegisteredPersona(reg);
  return undefined;
}

export function usePersona(): PersonaState {
  const id = usePersonaId();
  if (id === undefined) return { status: "loading" };
  const persona = id ? findAnyPersona(id) : undefined;
  if (!persona) return { status: "none" };
  return { status: "ready", persona };
}
