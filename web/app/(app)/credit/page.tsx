"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { HomeBackButton } from "@/components/HomeBackButton";
import { Badge, ErrorNote, SkeletonBlock } from "@/components/ui";
import { TransactionRow } from "@/components/wallet/TransactionRow";
import { getCreditReadiness, getEvidenceDetail } from "@/lib/api";
import { loadTransactions } from "@/lib/data";
import { t, useLanguage } from "@/lib/i18n";
import { usePersona } from "@/lib/session";
import type { Category, Transaction } from "@/lib/types";
import { useResource } from "@/lib/useResource";

import { serverText } from "@/lib/serverText";
import {
  guidanceForFactor,
  relatedTransactionsForFactor,
  t2Rule,
  TIER_STEPS,
} from "@/features/credit/logic";

export default function CreditPage() {
  const en = useLanguage() === "en";
  const session = usePersona();
  const router = useRouter();
  const [expandedId, setExpandedId] = useState<string | null>(null);

  useEffect(() => {
    if (session.status === "none") router.replace("/");
  }, [session.status, router]);

  const userId = session.status === "ready" ? session.persona.user_id : null;
  const readiness = useResource(userId, getCreditReadiness);
  const txs = useResource(userId, loadTransactions);
  const factorEvidence = useResource(
    userId && expandedId ? `${userId}:ev:${expandedId}` : null,
    () => getEvidenceDetail(userId!, expandedId!),
  );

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
        <HomeBackButton />
        <h1 className="font-display text-[20px] font-bold text-ink">
          {en ? "Credit Readiness" : "Sẵn sàng tín dụng"}
        </h1>
      </div>

      {readiness.status === "loading" ? (
        <div className="flex flex-col gap-3">
          <SkeletonBlock className="h-36" />
          <SkeletonBlock className="h-48" />
        </div>
      ) : readiness.status === "error" ? (
        <ErrorNote message={t("Không kết nối được backend tín dụng. Hãy đảm bảo FastAPI đang chạy.", "Could not reach the credit service. Make sure the backend is running.")} />
      ) : (
        <div className="flex flex-col gap-4">
          {/* Tier Summary + Progress bar */}
          {(() => {
            const { credit } = readiness.data;
            const onTimePct = Math.round((1 - credit.pd) * 100);
            const scoreMax = 850;
            const scoreMin = 300;
            const scoreFillPct = Math.min(
              100,
              Math.max(4, Math.round(((credit.scorecard_points - scoreMin) / (scoreMax - scoreMin)) * 100)),
            );
            const scoreBandLabel =
              credit.scorecard_points >= 740
                ? t("Rất tốt", "Excellent")
                : credit.scorecard_points >= 670
                  ? t("Tốt", "Good")
                  : credit.scorecard_points >= 580
                    ? t("Trung bình", "Fair")
                    : t("Cần cải thiện", "Needs work");

            // Count how many T1 conditions are met from actual backend data
            const factorMap = new Map(credit.factors.map((f) => [f.feature, f]));
            const t1Checks = [
              {
                label: t("Thu nhập đều ≥ 5/6 tháng", "Income in ≥ 5/6 months"),
                ok: factorMap.get("income_months_active")?.direction !== "-",
              },
              {
                label: t("Tối đa 1 tháng chi > thu", "At most 1 negative month"),
                ok: factorMap.get("negative_cashflow_months")?.direction !== "-",
              },
              {
                label: t("Tối đa 1 hóa đơn trễ hạn", "At most 1 late bill"),
                ok: factorMap.get("late_bills_6m")?.direction !== "-",
              },
              {
                label: t("Khả năng trả đúng hạn ≥ 78%", "On-time chance ≥ 78%"),
                ok: onTimePct >= 78,
              },
            ];
            const t1PassedCount = t1Checks.filter((c) => c.ok).length;

            const tierIdx = TIER_STEPS.indexOf(credit.tier);
            const nextTierMsg =
              credit.tier === "T0"
                ? t(
                    `Bạn đã đạt ${t1PassedCount}/4 điều kiện để tự động lên bậc T1 (trả góp đến 3 triệu).`,
                    `You met ${t1PassedCount}/4 conditions to automatically move up to T1 (up to 3M).`,
                  )
                : credit.tier === "T1"
                  ? t(
                      `Đã đủ điều kiện T1 (${t1PassedCount}/4). Để lên T2 (đến 8 triệu, 3–6 kỳ): ${t2Rule()}.`,
                      `T1 conditions met (${t1PassedCount}/4). To reach T2 (up to 8M, 3–6 months): ${t2Rule()}.`,
                    )
                  : t(
                      "Bạn đang ở bậc cao nhất (T2). Duy trì thói quen tốt để không bị hạ bậc.",
                      "You are at the highest tier (T2). Keep up good habits to maintain it.",
                    );
            return (
              <section className="rounded-[20px] border border-hairline bg-white p-5 shadow-sm">
                <div className="flex items-center justify-between">
                  <p className="text-[13px] text-muted">{t("Bậc hiện tại của bạn", "Your current tier")}</p>
                  <Badge tone={credit.tier === "T0" ? "warning" : "success"}>
                    {t("Bậc", "Tier")} {credit.tier}
                  </Badge>
                </div>
                <div className="mt-1 flex items-baseline gap-2">
                  <p className="font-display text-[36px] font-bold tabular-nums text-ink">
                    {credit.scorecard_points}
                    <span className="text-[16px] font-semibold text-muted"> / {scoreMax}</span>
                  </p>
                  <span className="rounded-full bg-blush-50 px-2.5 py-0.5 text-[11px] font-semibold text-rose-deep">
                    {scoreBandLabel}
                  </span>
                </div>

                {/* Scorecard bar 300 -> 850 */}
                <div className="mt-2">
                  <div className="h-2 w-full overflow-hidden rounded-full bg-blush-100">
                    <div
                      className="h-full rounded-full bg-rose transition-all"
                      style={{ width: `${scoreFillPct}%` }}
                    />
                  </div>
                  <div className="mt-1 flex justify-between text-[10px] text-muted tabular-nums">
                    <span>300</span>
                    <span>580</span>
                    <span>670</span>
                    <span>740</span>
                    <span>850</span>
                  </div>
                </div>

                <p className="mt-2 text-[12px] text-muted">
                  {t("Khả năng trả đúng hạn:", "Chance of paying on time:")}{" "}
                  <span className="font-semibold text-success">{onTimePct}%</span>
                  <span className="ml-1 text-[11px]">
                    ({t("mốc mở T1: ≥ 78%", "T1 threshold: ≥ 78%")})
                  </span>
                </p>

                {/* Tier progress meter T0 -> T1 -> T2 */}
                <div className="mt-3 border-t border-hairline pt-3">
                  <div className="mb-1 grid grid-cols-3 text-[10px] font-semibold text-muted">
                    <span className={credit.tier === "T0" ? "text-rose-deep" : ""}>{t("T0 · chưa mở", "T0 · not open")}</span>
                    <span className={`text-center ${credit.tier === "T1" ? "text-rose-deep" : ""}`}>
                      {t("T1 · đến 3 triệu", "T1 · up to 3 million")}
                    </span>
                    <span className={`text-right ${credit.tier === "T2" ? "text-success" : ""}`}>
                      {t("T2 · đến 8 triệu", "T2 · up to 8 million")}
                    </span>
                  </div>
                  <div className="grid h-2.5 w-full grid-cols-3 gap-1">
                    {TIER_STEPS.map((step, i) => (
                      <div
                        key={step}
                        className={`h-full rounded-full ${i <= tierIdx ? "bg-rose" : "bg-blush-100"}`}
                      />
                    ))}
                  </div>
                  <p className="mt-2 text-[11.5px] font-medium leading-relaxed text-ink">
                    {nextTierMsg}
                  </p>

                  {/* Visual checklist of the 4 criteria to reach T1 */}
                  <div className="mt-2.5 grid grid-cols-2 gap-1.5">
                    {t1Checks.map((chk) => (
                      <div
                        key={chk.label}
                        className={`flex items-center gap-1.5 rounded-[10px] px-2.5 py-1.5 text-[11px] font-medium ${
                          chk.ok
                            ? "bg-success-soft/60 text-success"
                            : "bg-blush-50 text-danger"
                        }`}
                      >
                        <span aria-hidden>{chk.ok ? "✓" : "✕"}</span>
                        <span className="truncate">{chk.label}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </section>
            );
          })()}

          {/* When moving up / down tiers T0, T1, T2 */}
          <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
            <h2 className="mb-2.5 text-[14px] font-bold text-ink">
              {t("Khi nào lên hoặc xuống bậc T0 · T1 · T2?", "When do you move between T0 · T1 · T2?")}
            </h2>
            <div className="grid grid-cols-1 gap-2.5 text-[12px]">
              <div className="rounded-[14px] border border-success/30 bg-success-soft/35 p-3">
                <p className="font-bold text-success">{t("📈 Điều kiện giúp LÊN bậc", "📈 What moves you UP")}</p>
                <ul className="mt-1.5 flex flex-col gap-1 text-body">
                  <li>• <strong className="text-ink">{t("Lên T1", "Reach T1")}</strong>{t(", cần đủ cả 4 điều kiện:", ", all 4 conditions needed:")}</li>
                  <li className="pl-3">– {t("Có thu nhập ít nhất 5 trong 6 tháng gần nhất.", "Income in at least 5 of the last 6 months.")}</li>
                  <li className="pl-3">– {t("Tối đa 1 tháng chi nhiều hơn thu.", "At most 1 month spending more than income.")}</li>
                  <li className="pl-3">– {t("Tối đa 1 hóa đơn trễ hạn trong 6 tháng.", "At most 1 late bill in 6 months.")}</li>
                  <li className="pl-3">– {t("Mô hình ước tính khả năng trả đúng hạn từ khoảng 78% trở lên.", "The model estimates an on-time repayment chance of about 78% or more.")}</li>
                  <li>• <strong className="text-ink">{t("Lên T2", "Reach T2")}</strong>: {t2Rule()}.</li>
                </ul>
              </div>
              <div className="rounded-[14px] border border-danger/25 bg-blush-50/70 p-3">
                <p className="font-bold text-danger">{t("📉 Nguyên nhân khiến bị XUỐNG bậc", "📉 What moves you DOWN")}</p>
                <ul className="mt-1.5 flex flex-col gap-1 text-body">
                  <li>• {t("Từ 2 hóa đơn trễ hạn trở lên trong 6 tháng.", "2 or more late bills in 6 months.")}</li>
                  <li>• {t("Từ 2 tháng chi nhiều hơn thu trở lên.", "2 or more months spending more than income.")}</li>
                  <li>• {t("Thu nhập gián đoạn: dưới 5 trong 6 tháng có thu nhập.", "Irregular income: fewer than 5 of 6 months with income.")}</li>
                  <li>• {t("Khả năng trả đúng hạn ước tính giảm xuống dưới khoảng 78%.", "Estimated on-time repayment chance falls below about 78%.")}</li>
                </ul>
                <p className="mt-1.5 text-[11px] text-muted">
                  {t(
                    "Heo đất và chi tiêu hợp lý không phải điều kiện xét bậc, nhưng giúp bạn có quỹ dự phòng và tránh tháng chi nhiều hơn thu.",
                    "Piggy banks and sensible spending are not tier conditions, but they give you an emergency fund and help avoid months spending more than income.",
                  )}
                </p>
              </div>
            </div>
            <details className="mt-2.5">
              <summary className="cursor-pointer select-none text-[12px] font-semibold text-rose-deep">
                {t("Xem chi tiết quyền lợi từng bậc T0 / T1 / T2", "See what each tier T0 / T1 / T2 gives you")}
              </summary>
              <ul className="mt-2 flex flex-col gap-2 text-[12px] leading-relaxed text-body">
                <li className="rounded-[12px] bg-canvas px-3 py-2">
                  <strong className="text-ink">{t("Bậc T0 (Chưa mở hạn mức):", "Tier T0 (no limit yet):")}</strong>{" "}
                  {t("Nên tích lũy trước và nạp heo đất đều để lên bậc.", "Save first; meet the conditions above to move up.")}
                </li>
                <li className="rounded-[12px] bg-canvas px-3 py-2">
                  <strong className="text-ink">{t("Bậc T1 (Cơ bản · đến 3 triệu):", "Tier T1 (Basic · up to 3 million):")}</strong>{" "}
                  {t("Trả góp tối đa 3 kỳ, khoản trả/tháng ≤ 30% thu nhập thấp nhất.", "Up to 3 installments, monthly payment ≤ 30% of your lowest income.")}
                </li>
                <li className="rounded-[12px] bg-canvas px-3 py-2">
                  <strong className="text-ink">{t("Bậc T2 (Tốt · đến 8 triệu):", "Tier T2 (Good · up to 8 million):")}</strong>{" "}
                  {t("Mở rộng hạn mức trả góp linh hoạt 3–6 kỳ.", "A larger limit with flexible 3–6 month installments.")}
                </li>
              </ul>
            </details>
          </section>

          {/* Interactive Factors (tap to see where the issue is + evidence transactions) */}
          <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
            <div className="mb-3 flex items-center justify-between gap-2">
              <h2 className="text-[15px] font-bold text-ink">
                {t("Yếu tố ảnh hưởng", "Factors")}
              </h2>
              <span className="text-[11px] text-muted">{t("Nhấn vào để xem chi tiết", "Tap for details")}</span>
            </div>
            <ul className="flex flex-col gap-2.5">
              {readiness.data.credit.factors.map((f) => {
                const isOpen = expandedId === f.evidence_id;
                const ev = readiness.data.evidence[f.evidence_id];
                const guide = guidanceForFactor(f);
                const relTxs: Transaction[] = (() => {
                  if (!isOpen) return [];
                  if (
                    factorEvidence.status === "ready" &&
                    factorEvidence.data.transactions &&
                    factorEvidence.data.transactions.length > 0
                  ) {
                    return factorEvidence.data.transactions.slice(0, 5).map((t) => ({
                      tx_id: t.tx_id,
                      ts: t.ts,
                      amount: t.amount,
                      category: t.category as Category,
                      counterparty: t.counterparty,
                      counterparty_type: t.counterparty_type,
                      note: t.note ?? "",
                      cash: t.cash,
                    }));
                  }
                  return txs.status === "ready"
                    ? relatedTransactionsForFactor(f, ev, txs.data)
                    : [];
                })();
                return (
                  <li
                    key={f.evidence_id}
                    className={`rounded-[14px] border transition-colors ${
                      isOpen
                        ? "border-rose/40 bg-blush-50/40"
                        : "border-hairline bg-canvas"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() =>
                        setExpandedId(isOpen ? null : f.evidence_id)
                      }
                      aria-expanded={isOpen}
                      className="w-full p-3 text-left"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[13px] font-semibold text-ink">
                          {serverText(f.label_vi)}
                        </span>
                        <div className="flex items-center gap-1.5">
                          <Badge tone={f.direction === "+" ? "success" : "rose"}>
                            {f.direction === "+" ? t("Điểm cộng", "Plus") : t("Cần cải thiện", "Needs work")}
                          </Badge>
                          <span className="text-[11px] font-bold text-muted">
                            {isOpen ? "▲" : "▼"}
                          </span>
                        </div>
                      </div>
                      <p className="mt-1 text-[12px] text-muted">{serverText(f.sentence_vi)}</p>
                    </button>

                    {isOpen ? (
                      <div className="border-t border-hairline bg-white px-3 pb-3 pt-2.5 rounded-b-[14px]">
                        {ev ? (
                          <div className="mb-2 rounded-[10px] bg-canvas px-2.5 py-2 text-[11px]">
                            <span className="font-semibold text-ink">
                              {t("📊 Số liệu ghi nhận:", "📊 Recorded data:")}{" "}
                            </span>
                            <span className="text-body">{serverText(ev.label_vi)}</span>
                          </div>
                        ) : null}

                        <p className="text-[12px] font-semibold text-ink">
                          {f.direction === "-" ? t("🔍 Vấn đề nằm ở đâu:", "🔍 Where the problem is:") : t("✅ Điểm mạnh của bạn:", "✅ Your strength:")}
                        </p>
                        <p className="mt-0.5 text-[12px] leading-relaxed text-body">
                          {guide.where}
                        </p>

                        <p className="mt-2 text-[12px] font-semibold text-rose-deep">
                          {t("💡 Cách cải thiện:", "💡 How to improve:")}
                        </p>
                        <p className="mt-0.5 text-[12px] leading-relaxed text-body">
                          {guide.action}
                        </p>

                        {relTxs.length > 0 ? (
                          <div className="mt-2.5 border-t border-hairline pt-2">
                            <p className="mb-1 text-[11px] font-semibold text-muted">
                              {t("Giao dịch liên quan", "Related transactions")} ({relTxs.length}):
                            </p>
                            <ul>
                              {relTxs.map((tx) => (
                                <TransactionRow key={tx.tx_id} tx={tx} showDate />
                              ))}
                            </ul>
                          </div>
                        ) : null}

                        <Link
                          href={guide.href}
                          className="mt-2.5 inline-flex h-8 items-center rounded-full bg-rose px-3.5 text-[11px] font-semibold text-white"
                        >
                          {guide.cta} ›
                        </Link>
                      </div>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          </section>

          {/* What-if paths */}
          {readiness.data.what_if.length > 0 ? (
            <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
              <h2 className="mb-3 text-[15px] font-bold text-ink">
                {t("Lộ trình lên bậc", "Path to tier")} {readiness.data.what_if[0].resulting_tier}
              </h2>
              {readiness.data.what_if.map((path, idx) => (
                <div key={idx} className="flex flex-col gap-2">
                  <p className="text-[12px] text-muted">
                    {t("Dự kiến khoảng", "About")}{" "}
                    <span className="font-semibold text-rose-deep">
                      {path.weeks_needed} {t("tuần", "weeks")}
                    </span>
                    :
                  </p>
                  <ul className="flex flex-col gap-2">
                    {path.changes.map((c) => (
                      <li
                        key={c.feature}
                        className="rounded-[12px] bg-blush-50 px-3.5 py-2.5 text-[13px] text-ink"
                      >
                        ✓ {serverText(c.action_vi)}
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
