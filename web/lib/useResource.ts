"use client";

import { useEffect, useState } from "react";

export type Resource<T> =
  | { status: "loading" }
  | { status: "error" }
  | { status: "ready"; data: T };

type Entry<T> = { key: string; data?: T; error?: boolean };

/**
 * Tải dữ liệu theo `key` (ví dụ user_id). `key = null` nghĩa là chưa tải.
 * `loader` phải là hàm cố định (khai báo ở module), không tạo mới mỗi lần render.
 */
export function useResource<T>(
  key: string | null,
  loader: (key: string) => Promise<T>,
): Resource<T> {
  const [entry, setEntry] = useState<Entry<T> | null>(null);

  useEffect(() => {
    if (!key) return;
    let cancelled = false;
    loader(key)
      .then((data) => {
        if (!cancelled) setEntry({ key, data });
      })
      .catch(() => {
        if (!cancelled) setEntry({ key, error: true });
      });
    return () => {
      cancelled = true;
    };
  }, [key, loader]);

  if (!key || !entry || entry.key !== key) return { status: "loading" };
  if (entry.error) return { status: "error" };
  return { status: "ready", data: entry.data as T };
}