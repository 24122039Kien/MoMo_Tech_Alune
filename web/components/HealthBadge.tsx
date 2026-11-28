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
    return (
      <p className="flex items-center gap-2 text-sm text-muted">
        <span aria-hidden="true" className="h-2 w-2 rounded-full bg-blush-200" />
        Đang kiểm tra kết nối backend…
      </p>
    );
  }
  if (state.status === "error") {
    return (
      <p className="flex items-start gap-2 text-sm text-danger">
        <span
          aria-hidden="true"
          className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-danger"
        />
        <span>
          Chưa kết nối được backend tại <code className="break-all">{API_URL}</code>
        </span>
      </p>
    );
  }
  return (
    <p className="flex items-center gap-2 text-sm text-success">
      <span aria-hidden="true" className="h-2 w-2 rounded-full bg-success" />
      Backend hoạt động, phiên bản {state.data.version}, ML: {state.data.ml_impl}
    </p>
  );
}