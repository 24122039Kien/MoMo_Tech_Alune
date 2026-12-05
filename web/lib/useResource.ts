"use client";

import { useEffect, useRef, useState } from "react";

export type Resource<T> =
  | { status: "loading" }
  | { status: "error" }
  | { status: "ready"; data: T };

type Entry<T> = { key: string; data?: T; error?: boolean };

/**
 * Fetch data keyed by `key` (e.g. user_id). `key = null` skips fetching.
 * Only refetches when `key` changes: to refresh, change the key (e.g. append a refresh counter).
 */
export function useResource<T>(
  key: string | null,
  loader: (key: string) => Promise<T>,
): Resource<T> {
  const [entry, setEntry] = useState<Entry<T> | null>(null);

  // `loader` is usually defined inline in a component and changes on every render. Putting it
  // in the dependency array would trigger an infinite refetch loop.
  const loaderRef = useRef(loader);
  useEffect(() => {
    loaderRef.current = loader;
  }, [loader]);

  useEffect(() => {
    if (!key) return;
    let cancelled = false;
    loaderRef
      .current(key)
      .then((data) => {
        if (!cancelled) setEntry({ key, data });
      })
      .catch(() => {
        if (!cancelled) setEntry({ key, error: true });
      });
    return () => {
      cancelled = true;
    };
  }, [key]);

  if (!key || !entry || entry.key !== key) return { status: "loading" };
  if (entry.error) return { status: "error" };
  return { status: "ready", data: entry.data as T };
}