"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactElement } from "react";

import { IconCalendar, IconGauge, IconMore, LogoMark } from "@/components/icons";
import { useLanguage } from "@/lib/i18n";

type IconProps = { className?: string };

/** Tổng quan: Ngôi nhà sắc nét */
function IconHome({ className }: IconProps): ReactElement {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.1"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M3 10.5L12 3l9 7.5" />
      <path d="M5.5 9.5V19a1.5 1.5 0 0 0 1.5 1.5h3.5v-5a1.5 1.5 0 0 1 3 0v5H17a1.5 1.5 0 0 0 1.5-1.5V9.5" />
    </svg>
  );
}

/** Giao dịch: Tờ biên lai / lịch sử giao dịch (không giống icon 4G) */
function IconReceipt({ className }: IconProps): ReactElement {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.1"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M5 4.5A1.5 1.5 0 0 1 6.5 3h11A1.5 1.5 0 0 1 19 4.5V21l-2.5-1.5L14 21l-2-1.5L10 21l-2.5-1.5L5 21V4.5z" />
      <path d="M8.5 8.5h7" />
      <path d="M8.5 12.5h7" />
      <path d="M8.5 16h4" />
    </svg>
  );
}

/** Ngân sách: Chiếc ví tài chính rõ nét */
function IconBudgetWallet({ className }: IconProps): ReactElement {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.1"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M3.5 7.5A2.5 2.5 0 0 1 6 5h12.5a1 1 0 0 1 1 1v2.5" />
      <rect x="3.5" y="7.5" width="17" height="12" rx="2.5" />
      <path d="M15.5 12h5v3h-5a1.5 1.5 0 0 1 0-3z" />
    </svg>
  );
}

/** Mục tiêu: Con heo đất tiết kiệm */
function IconPiggyBank({ className }: IconProps): ReactElement {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.1"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M19 11a5.5 5.5 0 0 0-5.5-5H10a5.5 5.5 0 0 0-5.2 3.8A3 3 0 0 0 3 12.5v1a2 2 0 0 0 2 2h.5l.8 3.2A1 1 0 0 0 7.3 19.5h1.4a1 1 0 0 0 1-.8l.3-1.2h4l.3 1.2a1 1 0 0 0 1 .8h1.4a1 1 0 0 0 1-.8l.7-2.7A5.4 5.4 0 0 0 19 11z" />
      <path d="M16 6.2l1.8-1.7a.7.7 0 0 1 1.2.5v2.4" />
      <path d="M10.5 9h3" />
      <circle cx="8" cy="11.5" r="0.8" fill="currentColor" stroke="none" />
      <path d="M19 11.5h1.5a1 1 0 0 1 0 2H19" />
    </svg>
  );
}

/** AI Chat: Bong bóng trò chuyện kèm sao AI */
function IconAIChat({ className }: IconProps): ReactElement {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.1"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M20.5 14.5a2 2 0 0 1-2 2H8l-4 3.5V6a2 2 0 0 1 2-2h12.5a2 2 0 0 1 2 2v8.5z" />
      <path d="M12 7.5l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8.8-2z" fill="currentColor" stroke="none" />
    </svg>
  );
}

/** Báo cáo: biểu đồ cột */
function IconChart({ className }: IconProps): ReactElement {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M4 20h16" />
      <path d="M7 16v-5" />
      <path d="M12 16V7" />
      <path d="M17 16v-8" />
    </svg>
  );
}

/** Chuyển tiền: mũi tên gửi đi */
function IconSend({ className }: IconProps): ReactElement {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M21 3L10 14" />
      <path d="M21 3l-6.5 18-4.5-7-7-4.5L21 3z" />
    </svg>
  );
}

/** Cá nhân: người dùng */
function IconUser({ className }: IconProps): ReactElement {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="12" cy="8" r="4" />
      <path d="M4.5 20.5a7.5 7.5 0 0 1 15 0" />
    </svg>
  );
}

type Tab = {
  href: string;
  label: string;
  labelEn: string;
  Icon: (p: IconProps) => ReactElement;
  also?: string[];
};

const TABS: Tab[] = [
  { href: "/wallet", label: "Tổng quan", labelEn: "Overview", Icon: IconHome, also: ["/credit", "/transfer", "/analytics", "/profile", "/about"] },
  { href: "/transactions", label: "Giao dịch", labelEn: "History", Icon: IconReceipt },
  { href: "/plan", label: "Ngân sách", labelEn: "Budget", Icon: IconBudgetWallet },
  { href: "/goal", label: "Mục tiêu", labelEn: "Goals", Icon: IconPiggyBank, also: ["/piggy"] },
  { href: "/chat", label: "AI Chat", labelEn: "AI Chat", Icon: IconAIChat },
];

// Trang phụ: trên điện thoại vào từ màn Tổng quan; trên desktop có sẵn ở sidebar.
const MORE_LINKS: Tab[] = [
  { href: "/credit", label: "Sẵn sàng tín dụng", labelEn: "Credit readiness", Icon: IconGauge },
  { href: "/analytics", label: "Báo cáo & biểu đồ", labelEn: "Reports & charts", Icon: IconChart },
  { href: "/subscriptions", label: "Đăng ký định kỳ", labelEn: "Subscriptions", Icon: IconCalendar },
  { href: "/transfer", label: "Chuyển tiền", labelEn: "Transfer", Icon: IconSend },
  { href: "/profile", label: "Cá nhân & PIN", labelEn: "Profile & PIN", Icon: IconUser },
  { href: "/more", label: "Tất cả tính năng", labelEn: "All features", Icon: IconMore, also: ["/about"] },
];

function isActive(pathname: string, tab: Tab, withAlso = true): boolean {
  return [tab.href, ...(withAlso ? (tab.also ?? []) : [])].some(
    (p) => pathname === p || pathname.startsWith(`${p}/`),
  );
}

export function TabBar() {
  const pathname = usePathname();
  const lang = useLanguage();
  const en = lang === "en";
  // Trên desktop trang phụ có mục riêng ở sidebar, nên "Tổng quan" không sáng theo nữa.
  const onMoreLink = MORE_LINKS.some((l) => isActive(pathname, l));

  return (
    <nav
      aria-label={en ? "Main navigation" : "Điều hướng chính"}
      className="shrink-0 select-none caret-transparent border-t border-hairline-strong bg-white pb-[env(safe-area-inset-bottom)] shadow-[0_-4px_16px_rgba(43,23,34,0.06)] md:order-first md:flex md:w-[92px] md:flex-col md:overflow-y-auto md:border-r md:border-t-0 md:pb-4 md:shadow-none lg:w-[248px]"
    >
      <Link
        href="/wallet"
        className="hidden items-center justify-center gap-2 px-3 pb-4 pt-6 text-ink md:flex lg:justify-start lg:px-6"
      >
        <LogoMark className="h-7 w-7 text-rose" />
        <span className="hidden font-display text-[24px] font-bold tracking-tight lg:inline">
          Alune
        </span>
      </Link>
      <ul className="grid grid-cols-5 px-1 md:flex md:flex-col md:gap-1 md:px-2 lg:px-3">
        {TABS.map((tab) => {
          const exact = isActive(pathname, tab, false);
          const active = isActive(pathname, tab);
          // Sáng ở mọi cỡ màn hình, trừ khi chỉ sáng "ké" theo trang phụ đã có mục riêng trên desktop.
          const desktopOff = active && !exact && onMoreLink;
          return (
            <li key={tab.href}>
              <Link
                href={tab.href}
                aria-current={active ? "page" : undefined}
                className={`group flex min-h-[58px] flex-col items-center justify-center gap-1 py-2 md:rounded-[18px] lg:min-h-0 lg:flex-row lg:justify-start lg:gap-3 lg:px-3 lg:py-2.5 ${
                  active && !desktopOff ? "lg:bg-blush-50" : "lg:hover:bg-blush-50"
                } ${desktopOff ? "lg:hover:bg-blush-50" : ""}`}
              >
                <span
                  className={`flex items-center justify-center rounded-full px-3.5 py-1 transition-all lg:px-2 ${
                    active
                      ? `bg-rose text-white shadow-sm ${desktopOff ? "md:bg-transparent md:text-ink/75 md:shadow-none" : ""}`
                      : "text-ink/75 hover:bg-blush-50 hover:text-rose-deep lg:hover:bg-transparent"
                  }`}
                >
                  <tab.Icon className="h-[21px] w-[21px]" />
                </span>
                <span
                  className={`text-[11px] leading-none transition-colors lg:text-[14px] ${
                    active
                      ? `font-bold text-rose-deep ${desktopOff ? "md:font-medium md:text-ink/70" : ""}`
                      : "font-medium text-ink/70"
                  }`}
                >
                  {en ? tab.labelEn : tab.label}
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
      <div className="hidden lg:block">
        <p className="mx-6 mb-2 mt-6 border-t border-hairline pt-5 text-[11px] font-semibold uppercase tracking-wide text-muted">
          {en ? "More" : "Thêm"}
        </p>
        <ul className="flex flex-col gap-0.5 px-3">
          {MORE_LINKS.map((link) => {
            const active = isActive(pathname, link);
            return (
              <li key={link.href}>
                <Link
                  href={link.href}
                  aria-current={active ? "page" : undefined}
                  className={`flex items-center gap-3 rounded-[14px] px-3 py-2 text-[13px] transition-colors ${
                    active
                      ? "bg-blush-50 font-bold text-rose-deep"
                      : "font-medium text-ink/75 hover:bg-blush-50 hover:text-rose-deep"
                  }`}
                >
                  <link.Icon className="h-[18px] w-[18px] shrink-0" />
                  {en ? link.labelEn : link.label}
                </Link>
              </li>
            );
          })}
        </ul>
      </div>
    </nav>
  );
}
