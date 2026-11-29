"use client";

import Link from "next/link";
import { useEffect } from "react";
import { useRouter } from "next/navigation";

import { Badge, ErrorNote, SkeletonBlock } from "@/components/ui";
import { getCreditReadiness } from "@/lib/api";
import { usePersona } from "@/lib/session";
import { useResource } from "@/lib/useResource";

export default function CreditPage() {
  const session = usePersona();
  const router = useRouter();

  useEffect(() => {
    if (session.status === "none") router.replace("/");
  }, [session.status, router]);

  const userId = session.status === "ready" ? session.persona.user_id : null;
  const readiness = useResource(userId, getCreditReadiness);

  if (session.status !== "ready") {
    return (
      <div className="flex flex-col gap-4 px-5 pt-6" aria-busy="true">
        <SkeletonBlock className="h-12" />
        <SkeletonBlock className="h-44" />
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto bg-canvas px-4 pb-8 pt-6">
      <div className="mb-4 flex items-center gap-3">
        <Link
          href="/wallet"
          className="inline-flex h-9 items-center rounded-full border border-hairline bg-white px-3.5 text-[13px] font-medium text-ink"
        >
          ← Tổng quan
        </Link>
        <h1 className="font-display text-[20px] font-bold text-ink">
          Sẵn sàng tín dụng
        </h1>
      </div>

      {readiness.status === "loading" ? (
        <div className="flex flex-col gap-3">
          <SkeletonBlock className="h-36" />
          <SkeletonBlock className="h-48" />
        </div>
      ) : readiness.status === "error" ? (
        <ErrorNote message="Không kết nối được backend tín dụng. Hãy đảm bảo FastAPI đang chạy." />
      ) : (
        <div className="flex flex-col gap-4">
          {/* Tier Summary */}
          <section className="rounded-[20px] border border-hairline bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <p className="text-[13px] text-muted">Bậc hiện tại của bạn</p>
              <Badge tone={readiness.data.credit.tier === "T0" ? "warning" : "success"}>
                Bậc {readiness.data.credit.tier}
              </Badge>
            </div>
            <p className="mt-1 font-display text-[36px] font-bold text-ink">
              {readiness.data.credit.scorecard_points}{" "}
              <span className="text-[14px] font-normal text-muted">điểm</span>
            </p>
            <p className="mt-1 text-[12px] text-muted">
              Mô hình: {readiness.data.credit.model_version} · Xác suất rủi ro:{" "}
              <span className="font-semibold text-ink">
                {Math.round(readiness.data.credit.pd * 100)}%
              </span>
            </p>
          </section>

          {/* Giải thích các bậc T0 / T1 / T2 */}
          <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
            <h2 className="mb-2.5 text-[14px] font-bold text-ink">
              Bậc T0, T1, T2 nghĩa là gì?
            </h2>
            <ul className="flex flex-col gap-2 text-[12px] leading-relaxed text-body">
              <li className="rounded-[12px] bg-canvas px-3 py-2">
                <strong className="text-ink">Bậc T0 (Chưa mở hạn mức):</strong>{" "}
                Thu nhập chưa đều hoặc chi tiêu còn biến động — nên tích lũy trước
                và nạp heo đất đều để lên bậc.
              </li>
              <li className="rounded-[12px] bg-canvas px-3 py-2">
                <strong className="text-ink">Bậc T1 (Cơ bản · đến 3 triệu):</strong>{" "}
                Đủ điều kiện trả góp các khoản nhỏ (tối đa 3 kỳ) với điều kiện khoản
                trả mỗi tháng ≤ 30% thu nhập tháng thấp nhất.
              </li>
              <li className="rounded-[12px] bg-canvas px-3 py-2">
                <strong className="text-ink">Bậc T2 (Tốt · đến 8 triệu):</strong>{" "}
                Lịch sử trả đúng hạn tốt, dòng tiền ổn định — mở rộng hạn mức trả
                góp linh hoạt 3–6 kỳ.
              </li>
            </ul>
          </section>

          {/* Factors */}
          <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
            <h2 className="mb-3 text-[15px] font-bold text-ink">
              Yếu tố ảnh hưởng
            </h2>
            <ul className="flex flex-col gap-2.5">
              {readiness.data.credit.factors.map((f) => (
                <li
                  key={f.evidence_id}
                  className="rounded-[14px] border border-hairline bg-canvas p-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[13px] font-semibold text-ink">
                      {f.label_vi}
                    </span>
                    <Badge tone={f.direction === "+" ? "success" : "rose"}>
                      {f.direction === "+" ? "Điểm cộng" : "Cần cải thiện"}
                    </Badge>
                  </div>
                  <p className="mt-1 text-[12px] text-muted">{f.sentence_vi}</p>
                </li>
              ))}
            </ul>
          </section>

          {/* What-if paths */}
          {readiness.data.what_if.length > 0 ? (
            <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
              <h2 className="mb-3 text-[15px] font-bold text-ink">
                Lộ trình lên bậc {readiness.data.what_if[0].resulting_tier}
              </h2>
              {readiness.data.what_if.map((path, idx) => (
                <div key={idx} className="flex flex-col gap-2">
                  <p className="text-[12px] text-muted">
                    Dự kiến khoảng{" "}
                    <span className="font-semibold text-rose-deep">
                      {path.weeks_needed} tuần
                    </span>
                    :
                  </p>
                  <ul className="flex flex-col gap-2">
                    {path.changes.map((c) => (
                      <li
                        key={c.feature}
                        className="rounded-[12px] bg-blush-50 px-3.5 py-2.5 text-[13px] text-ink"
                      >
                        ✓ {c.action_vi}
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </section>
          ) : null}
        </div>
      )}
    </div>
  );
}
