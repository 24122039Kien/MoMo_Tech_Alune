"use client";

import Link from "next/link";

import { IconChevronRight } from "@/components/icons";
import { ScreenHeader } from "@/components/ScreenHeader";
import { Badge } from "@/components/ui";
import { t } from "@/lib/i18n";

// Hàm: tiêu đề theo ngôn ngữ lúc hiển thị
const items = () => [
  {
    href: "/transfer",
    title: t("Chuyển tiền và Scam Guard", "Transfers & Scam Guard"),
    description: t("Kiểm tra người nhận, quét lừa đảo và xác nhận PIN", "Check recipients, scan for scams and confirm with PIN"),
    inDev: false,
  },
  {
    href: "/transactions",
    title: t("Lịch sử giao dịch", "Transaction history"),
    description: t("Xem, lọc, thêm giao dịch hoặc AI quét hóa đơn", "View, filter, add transactions or scan a receipt with AI"),
    inDev: false,
  },
  {
    href: "/subscriptions",
    title: t("Quản lý đăng ký định kỳ", "Subscriptions"),
    description: t("Theo dõi gói Spotify, 4G, iCloud, nhắc gia hạn và tối ưu chi phí", "Track Spotify, 4G, iCloud, renewal reminders and costs"),
    inDev: false,
  },
  {
    href: "/goal",
    title: t("Mục tiêu & Heo đất", "Goals & piggy banks"),
    description: t("Tiết kiệm theo mục tiêu và thiết lập lịch nhắc nhở", "Save toward goals and set reminders"),
    inDev: false,
  },
  {
    href: "/credit",
    title: t("Sẵn sàng tín dụng", "Credit readiness"),
    description: t("Xem điểm tín dụng, bậc T0/T1/T2 và lộ trình nâng bậc", "See your score, tier T0/T1/T2 and the path to the next tier"),
    inDev: false,
  },
  {
    href: "/analytics",
    title: t("Báo cáo & Biểu đồ", "Reports & charts"),
    description: t("Thống kê ngày/tháng/năm, dự báo chi tiêu và xuất CSV/PDF", "Daily/monthly/yearly stats, forecasts and CSV/PDF export"),
    inDev: false,
  },
  {
    href: "/profile",
    title: t("Tài khoản cá nhân & Mã PIN", "Profile & PIN"),
    description: t("Cập nhật hồ sơ tài chính và đặt/đổi mã PIN giao dịch", "Update your financial profile and set or change your PIN"),
    inDev: false,
  },
  {
    href: "/about",
    title: t("Cách Alune hoạt động", "How Alune works"),
    description: t("Dữ liệu từ đâu, ai tính con số, giới hạn của mô hình", "Where the data comes from, who computes the numbers, model limits"),
    inDev: false,
  },
  {
    href: "/",
    title: t("Đổi nhân vật", "Switch character"),
    description: t("Quay về màn chọn nhân vật mẫu", "Back to the demo character picker"),
    inDev: false,
  },
];

export default function MorePage() {
  return (
    <div className="px-5 pb-8 pt-6">
      <ScreenHeader title={t("Thêm", "More")} />

      <ul>
        {items().map((item) => (
          <li key={item.href} className="border-b border-hairline last:border-b-0">
            <Link href={item.href} className="flex items-center gap-3 py-4">
              <div className="min-w-0 flex-1">
                <p className="text-[15px] font-medium text-ink">{item.title}</p>
                <p className="text-[13px] text-muted">{item.description}</p>
              </div>
              {item.inDev ? <Badge tone="neutral">{t("Đang phát triển", "In progress")}</Badge> : null}
              <IconChevronRight className="h-5 w-5 shrink-0 text-muted" />
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}