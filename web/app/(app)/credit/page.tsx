"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { Badge, ErrorNote, SkeletonBlock } from "@/components/ui";
import { TransactionRow } from "@/components/wallet/TransactionRow";
import {
  getCreditReadiness,
  getEvidenceDetail,
  type CreditFactor,
  type EvidenceItem,
} from "@/lib/api";
import { loadTransactions } from "@/lib/data";
import { useLanguage } from "@/lib/i18n";
import { usePersona } from "@/lib/session";
import type { Category, Transaction } from "@/lib/types";
import { useResource } from "@/lib/useResource";

// Khớp với quy tắc xét bậc ở backend (alune/ml/scoring/credit.py và alune/ml/toolbox.py).
const TIER_STEPS = ["T0", "T1", "T2"] as const;
const T1_RULES =
  "có thu nhập ít nhất 5/6 tháng, tối đa 1 tháng chi nhiều hơn thu, tối đa 1 hóa đơn trễ hạn " +
  "và khả năng trả đúng hạn ước tính từ khoảng 78% trở lên";
const T2_RULE = "trả đúng hạn 3 kỳ trả góp đầu tiên trên Alune";

interface FactorGuidance {
  where: string;
  action: string;
  href: string;
  cta: string;
}

function guidanceForFactor(f: CreditFactor): FactorGuidance {
  const key = f.feature.toLowerCase();
  if (key.includes("late_bill") || key.includes("bill")) {
    return {
      where:
        f.direction === "-"
          ? "Phát hiện hóa đơn điện/nước/điện thoại thanh toán trễ hạn trong 6 tháng gần đây."
          : "Bạn luôn thanh toán các hóa đơn định kỳ đúng hạn trong 6 tháng qua.",
      action:
        f.direction === "-"
          ? "Bật lịch nhắc thanh toán hóa đơn trước hạn 2–3 ngày và giữ sẵn khoản dự phòng trong ví."
          : "Tiếp tục duy trì thanh toán hóa đơn đúng hạn để giữ vững điểm tín dụng.",
      href: "/goal",
      cta: "Đặt lịch nhắc hóa đơn",
    };
  }
  if (key.includes("negative") || key.includes("cashflow")) {
    return {
      where:
        f.direction === "-"
          ? "Có tháng tổng chi tiêu vượt quá tổng thu nhập, khiến dòng tiền bị âm."
          : "Dòng tiền thu – chi hàng tháng ổn định, luôn có khoản dư cuối tháng.",
      action:
        f.direction === "-"
          ? "Rà soát các khoản chi lớn trong tháng âm tiền và đặt hạn mức chi tiêu theo danh mục."
          : "Duy trì chi tiêu dưới 80% thu nhập để tiếp tục tích lũy điểm lên bậc.",
      href: "/analytics",
      cta: "Xem biểu đồ thu – chi",
    };
  }
  if (key.includes("impulse") || key.includes("shopping") || key.includes("spend")) {
    return {
      where:
        f.direction === "-"
          ? "Tỷ lệ chi tiêu mua sắm / giải trí không thiết yếu đang vượt ngưỡng an toàn (> 20%)."
          : "Tỷ lệ chi tiêu bốc đồng được kiểm soát tốt dưới ngưỡng an toàn.",
      action:
        f.direction === "-"
          ? "Áp dụng quy tắc chờ 48 giờ trước khi mua sắm và đặt ngân sách cố định cho nhóm Mong muốn."
          : "Tiếp tục giữ kỷ luật chi tiêu hiện tại.",
      href: "/plan?tab=optimize",
      cta: "Tối ưu ngân sách",
    };
  }
  if (key.includes("piggy") || key.includes("save")) {
    return {
      where:
        f.direction === "-"
          ? "Tần suất nạp heo đất tiết kiệm còn thưa, chưa tạo được quỹ dự phòng đều đặn."
          : "Thói quen nạp heo đất đều đặn giúp tăng độ tin cậy tài chính rõ rệt.",
      action:
        f.direction === "-"
          ? "Nạp heo đất đều 50.000đ – 100.000đ mỗi tuần ngay khi có thu nhập."
          : "Duy trì nạp heo đất hàng tuần để sớm chạm mốc bậc tiếp theo.",
      href: "/goal",
      cta: "Mở Heo đất ngay",
    };
  }
  return {
    where:
      f.direction === "-"
        ? "Thu nhập hàng tháng còn biến động hoặc chưa đều trong 6 tháng gần đây."
        : "Nguồn thu nhập đều đặn trong 6 tháng qua là nền tảng tốt cho hạn mức trả góp.",
    action:
      f.direction === "-"
        ? "Ghi nhận đầy đủ các khoản thu nhập (làm thêm, gia đình gửi) vào ví và giữ quỹ dự phòng."
        : "Tiếp tục ghi nhận thu nhập đều qua ví để hệ thống cập nhật điểm chính xác.",
    href: "/transactions",
    cta: "Xem lịch sử giao dịch",
  };
}

function relatedTransactionsForFactor(
  f: CreditFactor,
  ev: EvidenceItem | undefined,
  allTxs: Transaction[],
): Transaction[] {
  if (ev?.tx_ids && ev.tx_ids.length > 0) {
    const exact = allTxs.filter((t) => ev.tx_ids?.includes(t.tx_id));
    if (exact.length > 0) return exact.slice(0, 5);
  }
  const key = f.feature.toLowerCase();
  if (key.includes("bill")) {
    return allTxs.filter((t) => t.category.startsWith("bill")).slice(0, 5);
  }
  if (key.includes("piggy")) {
    return allTxs.filter((t) => t.category === "piggy_in").slice(0, 5);
  }
  if (key.includes("impulse") || key.includes("shopping")) {
    return allTxs
      .filter((t) => t.category === "shopping" || t.category === "entertainment")
      .slice(0, 5);
  }
  if (key.includes("income")) {
    return allTxs.filter((t) => t.amount > 0).slice(0, 5);
  }
  return allTxs.filter((t) => t.amount < 0).slice(0, 4);
}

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
        <Link
          href="/wallet"
          className="inline-flex h-9 items-center rounded-full border border-hairline bg-white px-3.5 text-[13px] font-medium text-ink"
        >
          {en ? "← Overview" : "← Tổng quan"}
        </Link>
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
        <ErrorNote message="Không kết nối được backend tín dụng. Hãy đảm bảo FastAPI đang chạy." />
      ) : (
        <div className="flex flex-col gap-4">
          {/* Tier Summary + Progress bar */}
          {(() => {
            const { credit } = readiness.data;
            const onTimePct = Math.round((1 - credit.pd) * 100);
            // Bậc do backend quyết định bằng các điều kiện (ml/scoring/credit.py), không theo ngưỡng điểm,
            // nên thước đo hiển thị bậc chứ không hiển thị điểm.
            const tierIdx = TIER_STEPS.indexOf(credit.tier);
            const nextTierMsg =
              credit.tier === "T0"
                ? `Để lên T1 (trả góp đến 3 triệu): ${T1_RULES}.`
                : credit.tier === "T1"
                  ? `Để lên T2 (trả góp đến 8 triệu, 3 hoặc 6 kỳ): ${T2_RULE}.`
                  : "Bạn đang ở bậc cao nhất (T2). Duy trì thói quen tốt để không bị hạ bậc.";
            return (
              <section className="rounded-[20px] border border-hairline bg-white p-5 shadow-sm">
                <div className="flex items-center justify-between">
                  <p className="text-[13px] text-muted">Bậc hiện tại của bạn</p>
                  <Badge tone={credit.tier === "T0" ? "warning" : "success"}>
                    Bậc {credit.tier}
                  </Badge>
                </div>
                <p className="mt-1 font-display text-[36px] font-bold text-ink">
                  {credit.scorecard_points}{" "}
                  <span className="text-[14px] font-normal text-muted">điểm</span>
                </p>
                <p className="mt-1 text-[12px] text-muted">
                  Khả năng trả đúng hạn:{" "}
                  <span className="font-semibold text-success">{onTimePct}%</span>
                </p>
                <p className="mt-0.5 text-[11px] text-muted">
                  Điểm chỉ để tham khảo. Bậc được xét theo các điều kiện bên dưới.
                </p>

                {/* Thước đo bậc T0 -> T1 -> T2 */}
                <div className="mt-3">
                  <div className="mb-1 grid grid-cols-3 text-[10px] font-semibold text-muted">
                    <span className={credit.tier === "T0" ? "text-rose-deep" : ""}>T0 · chưa mở</span>
                    <span className={`text-center ${credit.tier === "T1" ? "text-rose-deep" : ""}`}>
                      T1 · đến 3 triệu
                    </span>
                    <span className={`text-right ${credit.tier === "T2" ? "text-success" : ""}`}>
                      T2 · đến 8 triệu
                    </span>
                  </div>
                  <div className="grid h-2.5 w-full grid-cols-3 gap-1">
                    {TIER_STEPS.map((t, i) => (
                      <div
                        key={t}
                        className={`h-full rounded-full ${i <= tierIdx ? "bg-rose" : "bg-blush-100"}`}
                      />
                    ))}
                  </div>
                  <p className="mt-2 text-[11px] leading-relaxed text-body">
                    {nextTierMsg}
                  </p>
                </div>
              </section>
            );
          })()}

          {/* Khi nào lên / xuống bậc T0, T1, T2 */}
          <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
            <h2 className="mb-2.5 text-[14px] font-bold text-ink">
              Khi nào lên hoặc xuống bậc T0 · T1 · T2?
            </h2>
            <div className="grid grid-cols-1 gap-2.5 text-[12px]">
              <div className="rounded-[14px] border border-success/30 bg-success-soft/35 p-3">
                <p className="font-bold text-success">📈 Điều kiện giúp LÊN bậc</p>
                <ul className="mt-1.5 flex flex-col gap-1 text-body">
                  <li>• <strong className="text-ink">Lên T1</strong>, cần đủ cả 4 điều kiện:</li>
                  <li className="pl-3">– Có thu nhập ít nhất 5 trong 6 tháng gần nhất.</li>
                  <li className="pl-3">– Tối đa 1 tháng chi nhiều hơn thu.</li>
                  <li className="pl-3">– Tối đa 1 hóa đơn trễ hạn trong 6 tháng.</li>
                  <li className="pl-3">– Mô hình ước tính khả năng trả đúng hạn từ khoảng 78% trở lên.</li>
                  <li>• <strong className="text-ink">Lên T2</strong>: {T2_RULE}.</li>
                </ul>
              </div>
              <div className="rounded-[14px] border border-danger/25 bg-blush-50/70 p-3">
                <p className="font-bold text-danger">📉 Nguyên nhân khiến bị XUỐNG bậc</p>
                <ul className="mt-1.5 flex flex-col gap-1 text-body">
                  <li>• Từ 2 hóa đơn trễ hạn trở lên trong 6 tháng.</li>
                  <li>• Từ 2 tháng chi nhiều hơn thu trở lên.</li>
                  <li>• Thu nhập gián đoạn: dưới 5 trong 6 tháng có thu nhập.</li>
                  <li>• Khả năng trả đúng hạn ước tính giảm xuống dưới khoảng 78%.</li>
                </ul>
                <p className="mt-1.5 text-[11px] text-muted">
                  Heo đất và chi tiêu hợp lý không phải điều kiện xét bậc, nhưng giúp bạn có quỹ dự phòng và
                  tránh tháng chi nhiều hơn thu.
                </p>
              </div>
            </div>
            <details className="mt-2.5">
              <summary className="cursor-pointer select-none text-[12px] font-semibold text-rose-deep">
                Xem chi tiết quyền lợi từng bậc T0 / T1 / T2
              </summary>
              <ul className="mt-2 flex flex-col gap-2 text-[12px] leading-relaxed text-body">
                <li className="rounded-[12px] bg-canvas px-3 py-2">
                  <strong className="text-ink">Bậc T0 (Chưa mở hạn mức):</strong>{" "}
                  Nên tích lũy trước và nạp heo đất đều để lên bậc.
                </li>
                <li className="rounded-[12px] bg-canvas px-3 py-2">
                  <strong className="text-ink">Bậc T1 (Cơ bản · đến 3 triệu):</strong>{" "}
                  Trả góp tối đa 3 kỳ, khoản trả/tháng ≤ 30% thu nhập thấp nhất.
                </li>
                <li className="rounded-[12px] bg-canvas px-3 py-2">
                  <strong className="text-ink">Bậc T2 (Tốt · đến 8 triệu):</strong>{" "}
                  Mở rộng hạn mức trả góp linh hoạt 3–6 kỳ.
                </li>
              </ul>
            </details>
          </section>

          {/* Interactive Factors (nhấn vào xem chi tiết vấn đề ở đâu + giao dịch minh chứng) */}
          <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
            <div className="mb-3 flex items-center justify-between gap-2">
              <h2 className="text-[15px] font-bold text-ink">
                Yếu tố ảnh hưởng
              </h2>
              <span className="text-[11px] text-muted">Nhấn vào để xem chi tiết</span>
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
                          {f.label_vi}
                        </span>
                        <div className="flex items-center gap-1.5">
                          <Badge tone={f.direction === "+" ? "success" : "rose"}>
                            {f.direction === "+" ? "Điểm cộng" : "Cần cải thiện"}
                          </Badge>
                          <span className="text-[11px] font-bold text-muted">
                            {isOpen ? "▲" : "▼"}
                          </span>
                        </div>
                      </div>
                      <p className="mt-1 text-[12px] text-muted">{f.sentence_vi}</p>
                    </button>

                    {isOpen ? (
                      <div className="border-t border-hairline bg-white px-3 pb-3 pt-2.5 rounded-b-[14px]">
                        {ev ? (
                          <div className="mb-2 rounded-[10px] bg-canvas px-2.5 py-2 text-[11px]">
                            <span className="font-semibold text-ink">
                              📊 Số liệu ghi nhận:{" "}
                            </span>
                            <span className="text-body">{ev.label_vi}</span>
                          </div>
                        ) : null}

                        <p className="text-[12px] font-semibold text-ink">
                          {f.direction === "-" ? "🔍 Vấn đề nằm ở đâu:" : "✅ Điểm mạnh của bạn:"}
                        </p>
                        <p className="mt-0.5 text-[12px] leading-relaxed text-body">
                          {guide.where}
                        </p>

                        <p className="mt-2 text-[12px] font-semibold text-rose-deep">
                          💡 Cách cải thiện:
                        </p>
                        <p className="mt-0.5 text-[12px] leading-relaxed text-body">
                          {guide.action}
                        </p>

                        {relTxs.length > 0 ? (
                          <div className="mt-2.5 border-t border-hairline pt-2">
                            <p className="mb-1 text-[11px] font-semibold text-muted">
                              Giao dịch liên quan ({relTxs.length}):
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
