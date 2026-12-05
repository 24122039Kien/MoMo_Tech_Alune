import type { ChatResponse } from "@/lib/api";

import { t } from "@/lib/i18n";
/**
 * Suggested follow-up questions shown below the latest reply, based on the card types Alune returned.
 * These are chosen so the backend recognizes them as continuing the same topic (chat.contextualize).
 */
export function followUpQuestions(response: ChatResponse | undefined): string[] {
  if (!response) return [];
  const types = new Set(response.cards.map((c) => c.type));
  if (types.has("scam_alert")) {
    return [
      t("Mình nên làm gì tiếp theo?", "What should I do next?"),
      t("Làm sao nhận biết tin nhắn lừa đảo?", "How do I spot a scam message?"),
      t("Mình đã lỡ bấm vào link thì sao?", "What if I already tapped the link?"),
    ];
  }
  if (types.has("plan_compare")) {
    return [
      t("Thế còn kỳ hạn dài hơn thì sao?", "What about a longer term?"),
      t("Vì sao mình chỉ được hạn mức này?", "Why is my limit only this much?"),
      t("Làm sao để tăng hạn mức nhanh hơn?", "How can I grow my limit faster?"),
    ];
  }
  if (types.has("what_if") || types.has("credit_readiness")) {
    return [
      t("Mình nên nạp heo đất bao nhiêu mỗi tuần?", "How much should I save each week?"),
      t("Thế còn nếu mình trả hóa đơn đúng hạn hơn?", "What if I pay my bills on time more?"),
      t("Mình mua tai nghe 1,8 triệu có được không?", "Can I buy headphones for 1.8 million?"),
    ];
  }
  if (response.recommendation?.type === "info") {
    return [
    t("Làm sao nhận biết tin nhắn lừa đảo?", "How do I spot a scam message?"),
    t("Hạn mức hợp pháp của mình là bao nhiêu?", "What is my legal limit?"),
  ];
  }
  return [];
}
