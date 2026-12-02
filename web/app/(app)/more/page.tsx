"use client";

import Link from "next/link";

import { IconChevronRight } from "@/components/icons";
import { ScreenHeader } from "@/components/ScreenHeader";
import { t, useLanguage } from "@/lib/i18n";
import { copy, MORE_PAGE_ROUTES } from "@/lib/routes";

export default function MorePage() {
  const en = useLanguage() === "en";
  return (
    <div className="px-5 pb-8 pt-6">
      <ScreenHeader title={t("Thêm", "More")} />

      <ul>
        {MORE_PAGE_ROUTES.map((item) => (
          <li key={item.href} className="border-b border-hairline last:border-b-0">
            <Link href={item.href} className="flex items-center gap-3 py-4">
              <div className="min-w-0 flex-1">
                <p className="text-[15px] font-medium text-ink">
                  {copy(item.title ?? item.label, en)}
                </p>
                {item.description ? (
                  <p className="text-[13px] text-muted">{copy(item.description, en)}</p>
                ) : null}
              </div>
              <IconChevronRight className="h-5 w-5 shrink-0 text-muted" />
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}