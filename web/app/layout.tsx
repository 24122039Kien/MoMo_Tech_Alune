import type { Metadata, Viewport } from "next";
import { Plus_Jakarta_Sans } from "next/font/google";

import { AppFrame } from "@/components/AppFrame";
import { ChristmasOverlay } from "@/components/ChristmasOverlay";
import { LanguageProvider } from "@/components/LanguageProvider";

import "./globals.css";

const plusJakartaSans = Plus_Jakarta_Sans({
  variable: "--font-plus-jakarta",
  subsets: ["latin", "vietnamese"],
  weight: ["400", "500", "600", "700"],
});

export const metadata: Metadata = {
  title: "Alune",
  description: "Trợ lý tài chính AI cho sinh viên, luôn chứng minh vì sao.",
};

export const viewport: Viewport = {
  themeColor: "#FAF9FF",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="vi"
      suppressHydrationWarning
      className={`${plusJakartaSans.variable} h-full antialiased`}
    >
      <body className="min-h-full bg-blush-100 text-ink">
        <LanguageProvider>
          <ChristmasOverlay />
          <AppFrame>{children}</AppFrame>
        </LanguageProvider>
      </body>
    </html>
  );
}
