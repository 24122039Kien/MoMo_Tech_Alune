import type { ReactNode } from "react";

/**
 * App shell:
 * - Mobile (< 768px): full screen, max width 430px.
 * - Tablet/desktop (>= 768px): full screen; the `(app)` layout splits sidebar + content,
 *   while login/onboarding pages center themselves as a card.
 * Child pages handle their own internal scrolling.
 */
export function AppFrame({ children }: { children: ReactNode }) {
  return (
    <div className="app-frame mx-auto flex h-dvh w-full max-w-[430px] flex-col overflow-hidden bg-canvas md:max-w-none md:bg-transparent">
      {children}
    </div>
  );
}
