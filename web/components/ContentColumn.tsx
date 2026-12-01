"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

// Trang Tổng quan chia 2 cột trên desktop nên cần cột rộng hơn; các trang khác giữ cột đọc dễ.
const WIDE = ["/wallet"];

/** Cột nội dung căn giữa trên tablet/desktop; trên điện thoại chiếm hết chiều ngang. */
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
