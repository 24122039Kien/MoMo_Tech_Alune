"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { Badge, ErrorNote, SkeletonBlock } from "@/components/ui";
import {
  checkScam,
  createPurchasePlan,
  type PlanResponse,
  type ScamResult,
} from "@/lib/api";
import { formatVND } from "@/lib/format";
import { usePersona } from "@/lib/session";

type Mode = "plan" | "scam";

const STATUS_META = {
  approve: { label: "Đủ điều kiện", tone: "success" as const },
  counter_offer: { label: "Cần trả trước một phần", tone: "warning" as const },
  save_first: { label: "Nên tích lũy trước", tone: "rose" as const },
};

const RISK_META = {
  low: { label: "Rủi ro thấp", tone: "success" as const },
  medium: { label: "Cần cảnh giác", tone: "warning" as const },
  high: { label: "Nguy cơ lừa đảo cao", tone: "rose" as const },
};

export default function PlanPage() {
  const session = usePersona();
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("plan");

  // Plan state
  const [item, setItem] = useState("Tai nghe không dây");
  const [amount, setAmount] = useState("1800000");
  const [planLoading, setPlanLoading] = useState(false);
  const [planError, setPlanError] = useState<string | null>(null);
  const [planResult, setPlanResult] = useState<PlanResponse | null>(null);

  // Scam Guard state
  const [scamText, setScamText] = useState("");
  const [scamLoading, setScamLoading] = useState(false);
  const [scamError, setScamError] = useState<string | null>(null);
  const [scamResult, setScamResult] = useState<ScamResult | null>(null);

  useEffect(() => {
    if (session.status === "none") router.replace("/");
  }, [session.status, router]);

  if (session.status !== "ready") {
    return (
      <div className="flex flex-col gap-4 px-5 pt-6" aria-busy="true">
        <SkeletonBlock className="h-12" />
        <SkeletonBlock className="h-44" />
      </div>
    );
  }

  const { persona } = session;

  async function handlePlanSubmit(e: FormEvent) {
    e.preventDefault();
    const numeric = Number(amount);
    if (!item.trim() || !Number.isFinite(numeric) || numeric <= 0) {
      setPlanError("Vui lòng nhập tên món và giá tiền hợp lệ (> 0).");
      return;
    }
    setPlanError(null);
    setPlanLoading(true);
    try {
      const res = await createPurchasePlan(persona.user_id, Math.round(numeric), item.trim());
      setPlanResult(res);
    } catch (err) {
      setPlanError(err instanceof Error ? err.message : "Không thể tính kế hoạch mua.");
    } finally {
      setPlanLoading(false);
    }
  }

  async function handleScamSubmit(e: FormEvent) {
    e.preventDefault();
    if (!scamText.trim()) {
      setScamError("Vui lòng dán nội dung tin nhắn cần kiểm tra.");
      return;
    }
    setScamError(null);
    setScamLoading(true);
    try {
      const res = await checkScam(scamText.trim());
      setScamResult(res);
    } catch (err) {
      setScamError(err instanceof Error ? err.message : "Không thể kiểm tra tin nhắn.");
    } finally {
      setScamLoading(false);
    }
  }

  return (
    <div className="flex-1 overflow-y-auto bg-canvas px-4 pb-8 pt-6">
      <h1 className="font-display text-[22px] font-bold text-ink">
        Ngân sách & An toàn
      </h1>
      <p className="mt-1 text-[13px] text-muted">
        Lập kế hoạch mua sắm hoặc kiểm tra tin nhắn lừa đảo bằng backend Alune.
      </p>

      {/* Mode Switch */}
      <div className="mt-4 grid grid-cols-2 gap-1.5 rounded-full border border-hairline bg-white p-1">
        <button
          type="button"
          onClick={() => setMode("plan")}
          className={`rounded-full py-2 text-[13px] font-semibold transition-colors ${
            mode === "plan" ? "bg-rose text-white" : "text-muted"
          }`}
        >
          Kế hoạch mua
        </button>
        <button
          type="button"
          onClick={() => setMode("scam")}
          className={`rounded-full py-2 text-[13px] font-semibold transition-colors ${
            mode === "scam" ? "bg-rose text-white" : "text-muted"
          }`}
        >
          Kiểm tra lừa đảo
        </button>
      </div>

      {mode === "plan" ? (
        <div className="mt-4 flex flex-col gap-4">
          <form
            onSubmit={handlePlanSubmit}
            className="flex flex-col gap-3 rounded-[20px] border border-hairline bg-white p-4 shadow-sm"
          >
            <div>
              <label className="mb-1 block text-[12px] font-medium text-ink">
                Món muốn mua
              </label>
              <input
                type="text"
                value={item}
                onChange={(e) => setItem(e.target.value)}
                placeholder="Ví dụ: Tai nghe, Laptop..."
                className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
              />
            </div>

            <div>
              <label className="mb-1 block text-[12px] font-medium text-ink">
                Giá tiền (VND)
              </label>
              <input
                type="number"
                min={1000}
                step={1}
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                placeholder="Nhập bất kỳ mức giá nào (vd: 1850000)"
                className="h-10 w-full rounded-[12px] border border-hairline-strong bg-canvas px-3 text-[13px] text-ink outline-none focus:border-rose"
              />
              <div className="mt-2 flex flex-wrap gap-1.5">
                {[
                  { label: "500k", val: "500000" },
                  { label: "1,8 triệu", val: "1800000" },
                  { label: "5 triệu", val: "5000000" },
                  { label: "15 triệu", val: "15000000" },
                ].map((preset) => (
                  <button
                    key={preset.val}
                    type="button"
                    onClick={() => setAmount(preset.val)}
                    className="rounded-full border border-hairline bg-blush-50 px-2.5 py-1 text-[11px] font-medium text-rose-deep"
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            </div>

            <button
              type="submit"
              disabled={planLoading}
              className="mt-1 inline-flex h-11 w-full items-center justify-center rounded-full bg-rose text-[14px] font-semibold text-white disabled:opacity-60"
            >
              {planLoading ? "Đang phân tích..." : "Phân tích phương án"}
            </button>
          </form>

          {planError ? <ErrorNote message={planError} /> : null}

          {planResult ? (
            <>
              <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-[14px] font-bold text-ink">
                    Đánh giá cho {persona.display_name} (Bậc {planResult.decision.tier})
                  </p>
                  <Badge tone={STATUS_META[planResult.decision.status].tone}>
                    {STATUS_META[planResult.decision.status].label}
                  </Badge>
                </div>
                <p className="mt-2 text-[12px] text-muted">
                  Hạn mức tối đa hiện tại:{" "}
                  <span className="font-semibold text-ink">
                    {formatVND(planResult.decision.max_limit)}
                  </span>
                </p>
                {planResult.decision.reasons.length > 0 ? (
                  <ul className="mt-2.5 flex flex-col gap-1.5 text-[12px] text-body">
                    {planResult.decision.reasons.map((r, i) => (
                      <li key={i} className="rounded-[10px] bg-canvas px-3 py-2">
                        • {r.text_vi}
                      </li>
                    ))}
                  </ul>
                ) : null}
              </section>

              <section className="flex flex-col gap-2.5">
                <h2 className="text-[14px] font-bold text-ink">
                  So sánh {planResult.options.length} phương án
                </h2>
                {planResult.options.map((opt) => (
                  <div
                    key={opt.option_id}
                    className="rounded-[18px] border border-hairline bg-white p-4 shadow-sm"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-[14px] font-semibold text-ink">
                        {opt.title_vi}
                      </p>
                      <Badge tone={opt.affordable ? "success" : "warning"}>
                        {opt.affordable ? "Phù hợp" : "Áp lực cao"}
                      </Badge>
                    </div>
                    <div className="mt-2.5 grid grid-cols-2 gap-2 text-[12px] text-muted">
                      <div>
                        Trả mỗi tháng:{" "}
                        <span className="font-semibold text-ink">
                          {formatVND(opt.monthly_payment)}
                        </span>
                      </div>
                      <div>
                        Tổng chi phí:{" "}
                        <span className="font-semibold text-ink">
                          {formatVND(opt.total_cost)}
                        </span>
                      </div>
                      <div>
                        Kỳ hạn:{" "}
                        <span className="font-semibold text-ink">
                          {opt.months > 0 ? `${opt.months} tháng` : "Không kỳ hạn"}
                        </span>
                      </div>
                      <div>
                        Tỷ lệ / thu nhập min:{" "}
                        <span className="font-semibold text-ink">
                          {Math.round(opt.payment_to_min_income * 100)}%
                        </span>
                      </div>
                    </div>

                    {opt.cashflow && opt.cashflow.length > 0 ? (
                      <div className="mt-3 border-t border-hairline pt-2.5">
                        <p className="mb-1.5 text-[11px] font-semibold text-muted">
                          Dòng tiền dự kiến ({opt.cashflow.length} tháng):
                        </p>
                        <div className="flex flex-col gap-1.5">
                          {opt.cashflow.slice(0, 6).map((m) => {
                            const tight = m.leftover < 0;
                            const ratio =
                              m.income_min > 0
                                ? Math.min(
                                    100,
                                    Math.round(
                                      ((m.essentials_avg + m.payment) / m.income_min) *
                                        100,
                                    ),
                                  )
                                : 100;
                            return (
                              <div key={m.month} className="text-[11px]">
                                <div className="flex items-center justify-between">
                                  <span className="font-medium text-ink">
                                    {m.month}
                                  </span>
                                  <span
                                    className={
                                      tight
                                        ? "font-semibold text-danger"
                                        : "text-muted"
                                    }
                                  >
                                    {tight
                                      ? `Thiếu ${formatVND(Math.abs(m.leftover))}`
                                      : `Dư ${formatVND(m.leftover)}`}
                                  </span>
                                </div>
                                <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-blush-100">
                                  <div
                                    className={`h-full rounded-full ${
                                      tight ? "bg-danger" : "bg-rose"
                                    }`}
                                    style={{ width: `${ratio}%` }}
                                  />
                                </div>
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    ) : null}
                  </div>
                ))}
              </section>
            </>
          ) : null}
        </div>
      ) : (
        <div className="mt-4 flex flex-col gap-4">
          <form
            onSubmit={handleScamSubmit}
            className="flex flex-col gap-3 rounded-[20px] border border-hairline bg-white p-4 shadow-sm"
          >
            <div>
              <label className="mb-1 block text-[12px] font-medium text-ink">
                Nội dung tin nhắn nghi ngờ
              </label>
              <textarea
                rows={4}
                value={scamText}
                onChange={(e) => setScamText(e.target.value)}
                placeholder="Dán tin nhắn mời vay, việc nhẹ lương cao, yêu cầu chuyển phí..."
                className="w-full rounded-[12px] border border-hairline-strong bg-canvas p-3 text-[13px] text-ink outline-none focus:border-rose"
              />
            </div>

            <button
              type="button"
              onClick={() =>
                setScamText(
                  "Vay duyệt trong 5 phút không cần thẩm định, chuyển phí hồ sơ 500k vào STK cá nhân để nhận giải ngân ngay",
                )
              }
              className="self-start text-[12px] font-medium text-rose-deep underline"
            >
              Dùng mẫu tin nhắn lừa đảo để thử
            </button>

            <button
              type="submit"
              disabled={scamLoading}
              className="inline-flex h-11 w-full items-center justify-center rounded-full bg-rose text-[14px] font-semibold text-white disabled:opacity-60"
            >
              {scamLoading ? "Đang quét dấu hiệu..." : "Kiểm tra ngay (Scam Guard)"}
            </button>
          </form>

          {scamError ? <ErrorNote message={scamError} /> : null}

          {scamResult ? (
            <section className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm">
              <div className="flex items-center justify-between gap-2">
                <p className="text-[14px] font-bold text-ink">Kết quả Scam Guard</p>
                <Badge tone={RISK_META[scamResult.risk].tone}>
                  {RISK_META[scamResult.risk].label} ({Math.round(scamResult.score * 100)}%)
                </Badge>
              </div>
              <p className="mt-2.5 text-[13px] leading-relaxed text-ink">
                {scamResult.advice_vi}
              </p>

              {scamResult.signals.length > 0 ? (
                <div className="mt-3 flex flex-col gap-2">
                  <p className="text-[12px] font-semibold text-rose-deep">
                    Dấu hiệu phát hiện ({scamResult.signals.length}):
                  </p>
                  {scamResult.signals.map((sig, idx) => (
                    <div
                      key={`${sig.code}_${idx}`}
                      className="rounded-[12px] border border-hairline bg-blush-50 p-3 text-[12px]"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <p className="font-semibold text-rose-deep">
                          “{sig.quote}”
                        </p>
                        <span className="shrink-0 rounded-full bg-white px-2 py-0.5 text-[10px] font-medium text-muted border border-hairline">
                          {sig.source === "llm" ? "AI phát hiện" : "Quy tắc"}
                        </span>
                      </div>
                      <p className="mt-0.5 text-body">{sig.reason_vi}</p>
                    </div>
                  ))}
                </div>
              ) : null}
            </section>
          ) : null}
        </div>
      )}
    </div>
  );
}
