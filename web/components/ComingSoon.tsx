import Link from "next/link";

import { ScreenHeader } from "@/components/ScreenHeader";
import { Badge, buttonClass } from "@/components/ui";

export function ComingSoon({
  title,
  description,
  features,
  backHref,
  backLabel,
}: {
  title: string;
  description: string;
  features: string[];
  backHref?: string;
  backLabel?: string;
}) {
  return (
    <div className="px-5 pb-8 pt-6">
      <ScreenHeader title={title} backHref={backHref} backLabel={backLabel} />

      <section className="rounded-[20px] bg-blush-50 p-5">
        <Badge tone="rose">Đang phát triển</Badge>
        <p className="mt-3 text-[15px] leading-relaxed text-body">{description}</p>

        <p className="mb-1 mt-5 text-[13px] font-medium text-muted">Sắp có</p>
        <ul>
          {features.map((feature) => (
            <li
              key={feature}
              className="border-b border-hairline-strong py-3 text-[15px] text-ink last:border-b-0"
            >
              {feature}
            </li>
          ))}
        </ul>
      </section>

      <div className="mt-6">
        <Link href="/wallet" className={`${buttonClass("primary")} w-full`}>
          Về Ví
        </Link>
      </div>

      <p className="mt-6 text-xs text-muted">
        Dữ liệu mô phỏng, không phải khoản vay thật.
      </p>
    </div>
  );
}