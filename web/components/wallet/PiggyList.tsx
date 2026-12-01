import { ProgressBar, SectionHeading } from "@/components/ui";
import { Badge } from "@/components/ui";
import { formatVND } from "@/lib/format";
import type { Piggybank } from "@/lib/types";

export function PiggyList({ piggybanks }: { piggybanks: Piggybank[] }) {
  return (
    <section aria-label="Heo đất">
      <SectionHeading title="Heo đất" />

      {piggybanks.length === 0 ? (
        <p className="rounded-[20px] border border-hairline-strong p-5 text-[14px] text-body">
          Bạn chưa có mục tiêu tiết kiệm nào.
        </p>
      ) : (
        <ul className="flex flex-col gap-3">
          {piggybanks.map((piggy) => {
            const reached = piggy.saved_amount >= piggy.goal_amount;
            const percent = reached
              ? 100
              : Math.min(
                  99,
                  Math.floor((piggy.saved_amount / Math.max(piggy.goal_amount, 1)) * 100),
                );
            return (
              <li
                key={piggy.piggy_id}
                className="rounded-[20px] border border-hairline-strong bg-canvas p-5"
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-[13px] text-muted">Mục tiêu</p>
                    <p className="text-[17px] font-semibold text-ink">
                      {piggy.goal_name}
                    </p>
                  </div>
                  <Badge tone="rose">{percent}%</Badge>
                </div>

                <dl className="mt-4 grid grid-cols-2">
                  <div>
                    <dt className="text-[13px] text-muted">Đã tiết kiệm</dt>
                    <dd className="mt-1 font-display text-[24px] tabular-nums text-ink">
                      {formatVND(piggy.saved_amount)}
                    </dd>
                  </div>
                  <div className="border-l border-hairline pl-4">
                    <dt className="text-[13px] text-muted">Cần đạt</dt>
                    <dd className="mt-1 font-display text-[24px] tabular-nums text-ink">
                      {formatVND(piggy.goal_amount)}
                    </dd>
                  </div>
                </dl>

                <ProgressBar
                  value={percent}
                  label={`Tiến độ heo đất ${piggy.goal_name}`}
                  className="mt-4"
                />
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}