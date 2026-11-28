"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactElement } from "react";

import { IconWallet } from "@/components/icons";

type IconProps = { className?: string };

function IconHome({ className }: IconProps): ReactElement {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M3 12L12 4l9 8" />
      <path d="M5 10v9a1 1 0 001 1h4v-5h4v5h4a1 1 0 001-1v-9" />
    </svg>
  );
}

function IconSwap({ className }: IconProps): ReactElement {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M7 16V4m0 0L4 7m3-3l3 3" />
      <path d="M17 8v12m0 0l3-3m-3 3l-3-3" />
    </svg>
  );
}

function IconTarget({ className }: IconProps): ReactElement {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="9" />
      <circle cx="12" cy="12" r="5" />
      <circle cx="12" cy="12" r="1" fill="currentColor" stroke="none" />
    </svg>
  );
}

function IconAIChat({ className }: IconProps): ReactElement {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z" />
    </svg>
  );
}

type Tab = { href: string; label: string; Icon: (p: IconProps) => ReactElement; also?: string[] };

const TABS: Tab[] = [
  { href: "/wallet", label: "Tổng quan", Icon: IconHome, also: ["/credit"] },
  { href: "/transactions", label: "Giao dịch", Icon: IconSwap },
  { href: "/plan", label: "Ngân sách", Icon: IconWallet },
  { href: "/goal", label: "Mục tiêu", Icon: IconTarget },
  { href: "/chat", label: "AI Chat", Icon: IconAIChat },
];

function isActive(pathname: string, tab: Tab): boolean {
  return [tab.href, ...(tab.also ?? [])].some(
    (p) => pathname === p || pathname.startsWith(`${p}/`),
  );
}

export function TabBar() {
  const pathname = usePathname();

  return (
    <nav
      aria-label="Điều hướng chính"
      className="border-t border-hairline bg-canvas pb-[env(safe-area-inset-bottom)]"
    >
      <ul className="grid grid-cols-5">
        {TABS.map((tab) => {
          const active = isActive(pathname, tab);
          return (
            <li key={tab.href}>
              <Link
                href={tab.href}
                aria-current={active ? "page" : undefined}
                className="flex flex-col items-center gap-1 pb-3 pt-2.5"
              >
                <span
                  className={`flex items-center justify-center rounded-full px-3 py-0.5 transition-colors ${
                    active ? "bg-blush-50 text-rose-deep" : "text-muted"
                  }`}
                >
                  <tab.Icon className="h-5 w-5" />
                </span>
                <span
                  className={`text-[10px] font-medium transition-colors ${
                    active ? "text-rose-deep" : "text-muted"
                  }`}
                >
                  {tab.label}
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
