"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

// The Overview page uses a 2-column desktop layout so it needs a wider column; other pages keep a readable width.
const WIDE = ["/wallet"];

/** Centered content column on tablet/desktop; full width on mobile. */
export function ContentColumn({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const wide = WIDE.some((p) => pathname === p || pathname.startsWith(`${p}/`));
  return (
    <div
      className={`mx-auto h-full w-full md:max-w-[720px] ${wide ? "lg:max-w-[1040px]" : "lg:max-w-[780px]"}`}
    >
      {children}
    </div>
  );
}
