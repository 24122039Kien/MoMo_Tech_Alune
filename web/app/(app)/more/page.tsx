import Link from "next/link";

import { HealthBadge } from "@/components/HealthBadge";
import { IconChevronRight } from "@/components/icons";
import { ScreenHeader } from "@/components/ScreenHeader";
import { Badge } from "@/components/ui";

const ITEMS = [
  {
    href: "/transactions",
    title: "Lịch sử giao dịch",
    description: "Xem và lọc mọi khoản thu chi",
    inDev: false,
  },
  {
    href: "/transfer",
    title: "Chuyển tiền và Scam Guard",
    description: "Kiểm tra người nhận và tin nhắn đáng ngờ",
    inDev: true,
  },
  {
    href: "/piggy",
    title: "Heo đất",
    description: "Tiết kiệm theo mục tiêu",
    inDev: true,
  },
  {
    href: "/about",
    title: "Cách Alune hoạt động",
    description: "Dữ liệu, mô hình và giới hạn",
    inDev: true,
  },
  {
    href: "/",
    title: "Đổi nhân vật",
    description: "Quay về màn chọn nhân vật mẫu",
    inDev: false,
  },
];

export default function MorePage() {
  return (
    <div className="px-5 pb-8 pt-6">
      <ScreenHeader title="Thêm" />

      <ul>
        {ITEMS.map((item) => (
          <li key={item.href} className="border-b border-hairline last:border-b-0">
            <Link href={item.href} className="flex items-center gap-3 py-4">
              <div className="min-w-0 flex-1">
                <p className="text-[15px] font-medium text-ink">{item.title}</p>
                <p className="text-[13px] text-muted">{item.description}</p>
              </div>
              {item.inDev ? <Badge tone="neutral">Đang phát triển</Badge> : null}
              <IconChevronRight className="h-5 w-5 shrink-0 text-muted" />
            </Link>
          </li>
        ))}
      </ul>

      <div className="mt-8 rounded-[20px] bg-blush-50 p-5">
        <p className="mb-2 text-[13px] font-medium text-muted">Kết nối hệ thống</p>
        <HealthBadge />
      </div>

      <p className="mt-6 text-xs text-muted">
        Dữ liệu mô phỏng, không phải khoản vay thật.
      </p>
    </div>
  );
}