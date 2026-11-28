import { Badge, SectionHeading } from "@/components/ui";
import { SIM_TODAY, dayDiff, formatDayMonth, formatVND } from "@/lib/format";
import type { Bill } from "@/lib/types";

function dueText(daysLeft: number): string {
  if (daysLeft < 0) return "Quá hạn";
  if (daysLeft === 0) return "Hôm nay";
  return `Còn ${daysLeft} ngày`;
}

export function BillsList({ bills }: { bills: Bill[] }) {
  return (
    <section aria-label="Hóa đơn sắp tới">
      <SectionHeading title="Hóa đơn sắp tới" />

      {bills.length === 0 ? (
        <p className="rounded-[20px] border border-hairline-strong p-5 text-[14px] text-body">
          Chưa có hóa đơn nào sắp đến hạn.
        </p>
      ) : (
        <ul>
          {bills.map((bill) => {
            const daysLeft = dayDiff(SIM_TODAY, bill.due_date);
            return (
              <li
                key={bill.bill_id}
                className="flex items-center justify-between gap-3 border-b border-hairline py-3.5 last:border-b-0"
              >
                <div className="min-w-0">
                  <p className="truncate text-[15px] font-medium text-ink">
                    {bill.biller}
                  </p>
                  <p className="text-[13px] text-muted">
                    Hạn {formatDayMonth(bill.due_date)}
                  </p>
                </div>
                <div className="flex flex-col items-end gap-1">
                  <p className="text-[15px] font-semibold tabular-nums text-ink">
                    {formatVND(bill.amount)}
                  </p>
                  <Badge tone={daysLeft <= 3 ? "warning" : "neutral"}>
                    {dueText(daysLeft)}
                  </Badge>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}