import type { ReactNode } from "react";

/**
 * Khung điện thoại: full màn hình trên mobile, hiện như một thiết bị trên desktop.
 * Các trang con tự lo phần cuộn bên trong.
 */
export function AppFrame({ children }: { children: ReactNode }) {
  return (
    <div className="app-frame mx-auto flex h-dvh w-full max-w-[430px] flex-col overflow-hidden bg-canvas md:my-6 md:h-[calc(100dvh-3rem)] md:max-h-[880px] md:rounded-[36px] md:border md:border-hairline-strong md:shadow-lg">
      {children}
    </div>
  );
}
