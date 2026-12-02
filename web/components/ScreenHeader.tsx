import Link from "next/link";

import { HomeBackButton } from "@/components/HomeBackButton";
import { IconChevronRight } from "@/components/icons";

export function ScreenHeader({
  title,
  subtitle,
  backHref,
  backLabel,
}: {
  title: string;
  subtitle?: string;
  backHref?: string;
  backLabel?: string;
}) {
  return (
    <header className="mb-5">
      {backHref === "/wallet" ? (
        <div className="mb-2.5">
          <HomeBackButton />
        </div>
      ) : backHref ? (
        <Link
          href={backHref}
          className="mb-3 inline-flex items-center gap-1 text-sm font-medium text-rose-deep"
        >
          <IconChevronRight className="h-4 w-4 rotate-180" />
          {backLabel ?? "Quay lại"}
        </Link>
      ) : null}
      <h1 className="font-display text-[30px] leading-tight tracking-tight text-ink">
        {title}
      </h1>
      {subtitle ? (
        <p className="mt-1 text-[15px] leading-relaxed text-body">{subtitle}</p>
      ) : null}
    </header>
  );
}