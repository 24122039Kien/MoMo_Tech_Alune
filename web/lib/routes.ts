/**
 * Mọi màn hình trong điều hướng, khai báo một lần (ARCHITECTURE.md D19).
 *
 * Mỗi route nói nó xuất hiện ở đâu:
 * - `tab`: thanh tab dưới (điện thoại) và nhóm chính của sidebar (tablet, desktop);
 * - `sidebar`: nhóm "Thêm" của sidebar desktop;
 * - `more`: danh sách ở trang /more.
 * `also`: các trang con làm mục này sáng lên (vd. /piggy thuộc "Mục tiêu").
 */

export type NavIcon =
  | "home"
  | "receipt"
  | "budget"
  | "piggy"
  | "chat"
  | "gauge"
  | "chart"
  | "calendar"
  | "send"
  | "user"
  | "more";

/** [tiếng Việt, tiếng Anh] */
type Copy = readonly [string, string];

export interface AppRoute {
  href: string;
  label: Copy;
  icon?: NavIcon;
  /** Tiêu đề và mô tả ở trang /more (mặc định: label) */
  title?: Copy;
  description?: Copy;
  tab?: boolean;
  sidebar?: boolean;
  more?: boolean;
  also?: readonly string[];
}

export const ROUTES: readonly AppRoute[] = [
  {
    href: "/wallet",
    label: ["Tổng quan", "Overview"],
    icon: "home",
    tab: true,
    // Trên điện thoại các trang này mở từ màn Tổng quan
    also: ["/credit", "/transfer", "/analytics", "/profile", "/about"],
  },
  {
    href: "/transactions",
    label: ["Giao dịch", "History"],
    icon: "receipt",
    tab: true,
    more: true,
    title: ["Lịch sử giao dịch", "Transaction history"],
    description: [
      "Xem, lọc, thêm giao dịch hoặc AI quét hóa đơn",
      "View, filter, add transactions or scan a receipt with AI",
    ],
  },
  { href: "/plan", label: ["Ngân sách", "Budget"], icon: "budget", tab: true },
  {
    href: "/goal",
    label: ["Mục tiêu", "Goals"],
    icon: "piggy",
    tab: true,
    more: true,
    also: ["/piggy"],
    title: ["Mục tiêu & Heo đất", "Goals & piggy banks"],
    description: [
      "Tiết kiệm theo mục tiêu và thiết lập lịch nhắc nhở",
      "Save toward goals and set reminders",
    ],
  },
  { href: "/chat", label: ["AI Chat", "AI Chat"], icon: "chat", tab: true },
  {
    href: "/credit",
    label: ["Sẵn sàng tín dụng", "Credit readiness"],
    icon: "gauge",
    sidebar: true,
    more: true,
    description: [
      "Xem điểm tín dụng, bậc T0/T1/T2 và lộ trình nâng bậc",
      "See your score, tier T0/T1/T2 and the path to the next tier",
    ],
  },
  {
    href: "/analytics",
    label: ["Báo cáo & biểu đồ", "Reports & charts"],
    icon: "chart",
    sidebar: true,
    more: true,
    description: [
      "Thống kê ngày/tháng/năm, dự báo chi tiêu và xuất CSV/PDF",
      "Daily/monthly/yearly stats, forecasts and CSV/PDF export",
    ],
  },
  {
    href: "/subscriptions",
    label: ["Đăng ký định kỳ", "Subscriptions"],
    icon: "calendar",
    sidebar: true,
    more: true,
    title: ["Quản lý đăng ký định kỳ", "Subscriptions"],
    description: [
      "Theo dõi gói Spotify, 4G, iCloud, nhắc gia hạn và tối ưu chi phí",
      "Track Spotify, 4G, iCloud, renewal reminders and costs",
    ],
  },
  {
    href: "/transfer",
    label: ["Chuyển tiền", "Transfer"],
    icon: "send",
    sidebar: true,
    more: true,
    title: ["Chuyển tiền và Scam Guard", "Transfers & Scam Guard"],
    description: [
      "Kiểm tra người nhận, quét lừa đảo và xác nhận PIN",
      "Check recipients, scan for scams and confirm with PIN",
    ],
  },
  {
    href: "/profile",
    label: ["Cá nhân & PIN", "Profile & PIN"],
    icon: "user",
    sidebar: true,
    more: true,
    title: ["Tài khoản cá nhân & Mã PIN", "Profile & PIN"],
    description: [
      "Cập nhật hồ sơ tài chính và đặt/đổi mã PIN giao dịch",
      "Update your financial profile and set or change your PIN",
    ],
  },
  {
    href: "/more",
    label: ["Tất cả tính năng", "All features"],
    icon: "more",
    sidebar: true,
    also: ["/about"],
  },
  {
    href: "/about",
    label: ["Cách Alune hoạt động", "How Alune works"],
    more: true,
    description: [
      "Dữ liệu từ đâu, ai tính con số, giới hạn của mô hình",
      "Where the data comes from, who computes the numbers, model limits",
    ],
  },
  {
    href: "/",
    label: ["Đổi nhân vật", "Switch character"],
    more: true,
    description: ["Quay về màn chọn nhân vật mẫu", "Back to the demo character picker"],
  },
];

export const TAB_ROUTES = ROUTES.filter((r) => r.tab);
export const SIDEBAR_ROUTES = ROUTES.filter((r) => r.sidebar);
export const MORE_PAGE_ROUTES = ROUTES.filter((r) => r.more);

/** Chữ theo ngôn ngữ đang dùng. */
export function copy(pair: Copy, en: boolean): string {
  return en ? pair[1] : pair[0];
}

/** Đang ở route này (hoặc ở một trang con của nó; `withAlso` tính cả `also`). */
export function isActive(pathname: string, route: AppRoute, withAlso = true): boolean {
  return [route.href, ...(withAlso ? (route.also ?? []) : [])].some(
    (p) => pathname === p || pathname.startsWith(`${p}/`),
  );
}
