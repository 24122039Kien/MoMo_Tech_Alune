import Link from "next/link";

import { buttonClass } from "@/components/ui";
import { formatNumber } from "@/lib/format";

export function BalanceCard({ balance }: { balance: number }) {
  return (
    <section aria-label="Số dư ví" className="rounded-[28px] bg-plum p-6 text-canvas">
      <p className="text-[13px] font-medium text-canvas/70">Số dư ví</p>
      <p className="mt-2 font-display text-[48px] leading-none tracking-[-1px] tabular-nums">
        {formatNumber(balance)}
        <span className="ml-1 text-[24px] text-canvas/70">đ</span>
      </p>

      <div className="mt-6 grid grid-cols-2 gap-3">
        <Link href="/transfer" className={buttonClass("light")}>
          Chuyển tiền
        </Link>
        <Link href="/piggy" className={buttonClass("ghostOnDark")}>
          Nạp heo đất
        </Link>
      </div>
    </section>
  );
}