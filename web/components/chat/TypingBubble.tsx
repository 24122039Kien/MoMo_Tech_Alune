"use client";

import { useEffect, useState } from "react";

import { t } from "@/lib/i18n";
// Hàm, không phải hằng: câu chờ phải theo ngôn ngữ lúc hiển thị, không phải lúc tải module
const stepsByTopic = (): { test: RegExp; steps: string[] }[] => [
  {
    test: /lừa|stk|otp|phí hồ sơ|giải ngân|https?:\/\/|scam|fee|account/i,
    steps: [
      t("Alune đang đọc tin nhắn…", "Alune is reading the message…"),
      t("Đang rà soát dấu hiệu lừa đảo…", "Checking for scam signs…"),
      t("Đang soạn lời khuyên cho bạn…", "Writing advice for you…"),
    ],
  },
  {
    test: /mua|trả góp|laptop|điện thoại|tai nghe|buy|install|afford/i,
    steps: [
      t("Alune đang đọc câu hỏi…", "Alune is reading your question…"),
      t("Đang xem sổ giao dịch & hạn mức của bạn…", "Looking at your transactions & limit…"),
      t("Đang tính các phương án…", "Working out the options…"),
      t("Alune đang gõ…", "Alune is typing…"),
    ],
  },
  {
    test: /bậc|hạn mức|điểm|tiết kiệm|heo đất|tier|limit|credit|sav/i,
    steps: [
      t("Alune đang đọc câu hỏi…", "Alune is reading your question…"),
      t("Đang xem thói quen chi tiêu của bạn…", "Looking at your spending habits…"),
      t("Alune đang gõ…", "Alune is typing…"),
    ],
  },
];
const defaultSteps = () => [
  t("Alune đang đọc câu hỏi…", "Alune is reading your question…"),
  t("Đang xem dữ liệu của bạn…", "Looking at your data…"),
  t("Alune đang gõ…", "Alune is typing…"),
];

/** Bong bóng "Alune đang gõ" với 3 chấm nhảy và dòng trạng thái đổi theo thời gian chờ. */
export function TypingBubble({ question }: { question: string }) {
  const steps = stepsByTopic().find((topic) => topic.test.test(question))?.steps ?? defaultSteps();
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
