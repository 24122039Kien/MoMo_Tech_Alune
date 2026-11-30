"use client";

import { useEffect, useState } from "react";

const STEPS_BY_TOPIC: { test: RegExp; steps: string[] }[] = [
  {
    test: /lừa|stk|otp|phí hồ sơ|giải ngân|https?:\/\//i,
    steps: ["Alune đang đọc tin nhắn…", "Đang rà soát dấu hiệu lừa đảo…", "Đang soạn lời khuyên cho bạn…"],
  },
  {
    test: /mua|trả góp|laptop|điện thoại|tai nghe/i,
    steps: ["Alune đang đọc câu hỏi…", "Đang xem sổ giao dịch & hạn mức của bạn…", "Đang tính các phương án…", "Alune đang gõ…"],
  },
  {
    test: /bậc|hạn mức|điểm|tiết kiệm|heo đất/i,
    steps: ["Alune đang đọc câu hỏi…", "Đang xem thói quen chi tiêu của bạn…", "Alune đang gõ…"],
  },
];
const DEFAULT_STEPS = ["Alune đang đọc câu hỏi…", "Đang xem dữ liệu của bạn…", "Alune đang gõ…"];

/** Bong bóng "Alune đang gõ" với 3 chấm nhảy và dòng trạng thái đổi theo thời gian chờ. */
export function TypingBubble({ question }: { question: string }) {
  const steps = STEPS_BY_TOPIC.find((t) => t.test.test(question))?.steps ?? DEFAULT_STEPS;
  const [step, setStep] = useState(0);

  useEffect(() => {
    // Mỗi ~2,2 giây sang dòng trạng thái kế tiếp, dừng ở dòng cuối ("Alune đang gõ…")
    const timer = setInterval(() => {
      setStep((s) => Math.min(s + 1, steps.length - 1));
    }, 2200);
    return () => clearInterval(timer);
  }, [steps.length]);

  return (
    <div className="flex justify-start" role="status" aria-live="polite">
      <div className="flex items-center gap-2.5 rounded-[18px] rounded-bl-sm border border-hairline bg-white px-4 py-2.5 text-[12px] text-muted shadow-sm">
        <span className="flex items-end gap-1" aria-hidden>
          {[0, 1, 2].map((i) => (
            <span
              key={i}
              className="h-1.5 w-1.5 rounded-full bg-rose motion-safe:animate-bounce"
              style={{ animationDelay: `${i * 140}ms` }}
            />
          ))}
        </span>
        <span>{steps[step]}</span>
      </div>
    </div>
  );
}
