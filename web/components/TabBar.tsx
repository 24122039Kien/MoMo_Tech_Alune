"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactElement } from "react";

import { getActiveDisplayPrefs, SETTINGS_EVENT } from "@/lib/settings";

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

type Tab = {
  href: string;
  label: string;
  labelEn: string;
  Icon: (p: IconProps) => ReactElement;
  also?: string[];
};

const TABS: Tab[] = [
  { href: "/wallet", label: "Tổng quan", labelEn: "Overview", Icon: IconHome, also: ["/credit", "/transfer", "/analytics", "/profile"] },
  { href: "/transactions", label: "Giao dịch", labelEn: "History", Icon: IconReceipt },
  { href: "/plan", label: "Ngân sách", labelEn: "Budget", Icon: IconBudgetWallet },
  { href: "/goal", label: "Mục tiêu", labelEn: "Goals", Icon: IconPiggyBank, also: ["/piggy"] },
  { href: "/chat", label: "AI Chat", labelEn: "AI Chat", Icon: IconAIChat },
];

function isActive(pathname: string, tab: Tab): boolean {
  return [tab.href, ...(tab.also ?? [])].some(
    (p) => pathname === p || pathname.startsWith(`${p}/`),
  );
}

export function TabBar() {
  const pathname = usePathname();
  const [lang, setLang] = useState<"vi" | "en">(() => getActiveDisplayPrefs().language);

  useEffect(() => {
    const sync = () => setLang(getActiveDisplayPrefs().language);
    window.addEventListener(SETTINGS_EVENT, sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener(SETTINGS_EVENT, sync);
      window.removeEventListener("storage", sync);
    };
  }, []);

  return (
    <nav
      aria-label="Điều hướng chính"
      className="border-t border-hairline-strong bg-white shadow-[0_-4px_16px_rgba(43,23,34,0.06)] pb-[env(safe-area-inset-bottom)]"
    >
      <ul className="grid grid-cols-5 px-1">
        {TABS.map((tab) => {
          const active = isActive(pathname, tab);
          return (
            <li key={tab.href}>
              <Link
                href={tab.href}
                aria-current={active ? "page" : undefined}
                className="flex min-h-[58px] flex-col items-center justify-center gap-1 py-2"
              >
                <span
                  className={`flex items-center justify-center rounded-full px-3.5 py-1 transition-all ${
                    active
                      ? "bg-rose text-white shadow-sm"
                      : "text-ink/75 hover:bg-blush-50 hover:text-rose-deep"
                  }`}
                >
                  <tab.Icon className="h-[21px] w-[21px]" />
                </span>
                <span
                  className={`text-[11px] leading-none transition-colors ${
                    active ? "font-bold text-rose-deep" : "font-medium text-ink/70"
                  }`}
                >
                  {lang === "en" ? tab.labelEn : tab.label}
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
