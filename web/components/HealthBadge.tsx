"use client";

import { useEffect, useState } from "react";

import { API_URL, getHealth, type HealthResponse } from "@/lib/api";

type State =
  | { status: "loading" }
  | { status: "ok"; data: HealthResponse }
  | { status: "error" };

export function HealthBadge() {
  const [state, setState] = useState<State>({ status: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    getHealth(controller.signal)
      .then((data) => setState({ status: "ok", data }))
      .catch(() => {
        if (!controller.signal.aborted) setState({ status: "error" });
      });
    return () => controller.abort();
  }, []);

  if (state.status === "loading") {
    return <p className="text-sm text-zinc-500">Đang kiểm tra kết nối backend…</p>;
  }
  if (state.status === "error") {
    return (
      <p className="text-sm text-red-600">
        Không kết nối được backend tại <code>{API_URL}</code>
      </p>
    );
  }
  return (
    <p className="text-sm text-emerald-600">
      Backend OK · v{state.data.version} · ML: {state.data.ml_impl}
    </p>
  );
}
