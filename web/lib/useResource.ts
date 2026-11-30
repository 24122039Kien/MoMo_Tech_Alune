"use client";

import { useEffect, useRef, useState } from "react";

export type Resource<T> =
  | { status: "loading" }
  | { status: "error" }
  | { status: "ready"; data: T };

type Entry<T> = { key: string; data?: T; error?: boolean };

/**
 * Tải dữ liệu theo `key` (ví dụ user_id). `key = null` nghĩa là chưa tải.
 * Chỉ tải lại khi `key` đổi: muốn làm mới thì đổi key (ví dụ thêm số lần refresh).
 */
export function useResource<T>(
  key: string | null,
  loader: (key: string) => Promise<T>,
): Resource<T> {
  const [entry, setEntry] = useState<Entry<T> | null>(null);

  // `loader` thường được viết ngay trong component nên đổi sau mỗi lần render. Nếu để nó
  // trong danh sách phụ thuộc thì mỗi lần tải xong lại tải tiếp, gọi server không ngừng.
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