import type { ReactNode } from "react";

/**
 * Khung app:
 * - Điện thoại (< 768px): full màn hình, rộng tối đa 430px.
 * - Tablet/desktop (>= 768px): full màn hình; layout `(app)` tự chia sidebar + nội dung,
 *   còn trang đăng nhập/onboarding tự hiện thành một thẻ ở giữa.
 * Các trang con tự lo phần cuộn bên trong.
 */
export function AppFrame({ children }: { children: ReactNode }) {
  return (
    <div className="app-frame mx-auto flex h-dvh w-full max-w-[430px] flex-col overflow-hidden bg-canvas md:max-w-none md:bg-transparent">
      {children}
    </div>
  );
}
