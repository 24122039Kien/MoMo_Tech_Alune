import Link from "next/link";

import { IconChevronRight } from "@/components/icons";
import { ScreenHeader } from "@/components/ScreenHeader";
import { Badge } from "@/components/ui";

const ITEMS = [
  {
    href: "/transfer",
    title: "Chuyển tiền và Scam Guard",
    description: "Kiểm tra người nhận, quét lừa đảo và xác nhận PIN",
    inDev: false,
  },
  {
    href: "/transactions",
    title: "Lịch sử giao dịch",
    description: "Xem, lọc, thêm giao dịch hoặc AI quét hóa đơn",
    inDev: false,
  },
  {
    href: "/subscriptions",
    title: "Quản lý đăng ký định kỳ",
    description: "Theo dõi gói Spotify, 4G, iCloud, nhắc gia hạn và tối ưu chi phí",
    inDev: false,
  },
  {
    href: "/goal",
    title: "Mục tiêu & Heo đất",
    description: "Tiết kiệm theo mục tiêu và thiết lập lịch nhắc nhở",
    inDev: false,
  },
  {
    href: "/credit",
    title: "Sẵn sàng tín dụng",
    description: "Xem điểm tín dụng, bậc T0/T1/T2 và lộ trình nâng bậc",
    inDev: false,
  },
  {
    href: "/analytics",
    title: "Báo cáo & Biểu đồ",
    description: "Thống kê ngày/tháng/năm, dự báo chi tiêu và xuất CSV/PDF",
    inDev: false,
  },
  {
    href: "/profile",
    title: "Tài khoản cá nhân & Mã PIN",
    description: "Cập nhật hồ sơ tài chính và đặt/đổi mã PIN giao dịch",
    inDev: false,
  },
  {
    href: "/about",
    title: "Cách Alune hoạt động",
    description: "Dữ liệu từ đâu, ai tính con số, giới hạn của mô hình",
    inDev: false,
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
    </div>
  );
}