import type { ReactNode } from "react";

type ButtonVariant = "primary" | "light" | "ghostOnDark" | "soft" | "outline";

const BUTTON_BASE =
  "inline-flex h-12 items-center justify-center rounded-full px-6 text-sm font-semibold";

const BUTTON_VARIANTS: Record<ButtonVariant, string> = {
  primary: "bg-rose text-white active:bg-rose-deep",
  light: "bg-canvas text-ink active:bg-blush-100",
  ghostOnDark: "border border-canvas/40 text-canvas active:bg-plum-elevated",
  soft: "bg-blush-50 text-ink active:bg-blush-100",
  outline: "border border-hairline-strong text-ink active:bg-blush-50",
};

/** Shared by both <Link> and <button> to keep button styling consistent. */
export function buttonClass(variant: ButtonVariant = "primary"): string {
  return `${BUTTON_BASE} ${BUTTON_VARIANTS[variant]}`;
}

type BadgeTone = "neutral" | "rose" | "success" | "warning";

const BADGE_TONES: Record<BadgeTone, string> = {
  neutral: "bg-blush-50 text-ink",
  rose: "bg-rose text-white",
  success: "bg-success-soft text-success",
  warning: "bg-warning-soft text-warning",
};

export function Badge({
  tone = "neutral",
  children,
}: {
  tone?: BadgeTone;
  children: ReactNode;
}) {
  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded-full px-3 py-1 text-[12px] font-medium ${BADGE_TONES[tone]}`}
    >
      {children}
    </span>
  );
}

export function ProgressBar({
  value,
  label,
  className = "",
}: {
  value: number;
  label: string;
  className?: string;
}) {
  const clamped = Math.max(0, Math.min(100, value));
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={clamped}
      className={`h-2 overflow-hidden rounded-full bg-blush-100 ${className}`}
    >
      <div
        className="h-full rounded-full bg-rose transition-[width]"
        style={{ width: `${clamped}%` }}
      />
    </div>
  );
}

export function SectionHeading({
  title,
  action,
}: {
  title: string;
  action?: ReactNode;
}) {
  return (
    <div className="mb-3 flex items-baseline justify-between gap-3">
      <h2 className="font-display text-[22px] leading-tight tracking-tight text-ink">
        {title}
      </h2>
      {action}
    </div>
  );
}

export function ErrorNote({ message }: { message?: string }) {
  return (
    <p
      role="alert"
      className="rounded-[14px] bg-blush-50 px-4 py-3 text-sm text-danger"
    >
      {message ?? "Không tải được dữ liệu. Kiểm tra kết nối rồi tải lại trang."}
    </p>
  );
}

export function SkeletonBlock({ className = "" }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={`rounded-[20px] bg-blush-50 motion-safe:animate-pulse ${className}`}
    />
  );
}