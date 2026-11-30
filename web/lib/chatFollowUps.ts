import type { ChatResponse } from "@/lib/api";

/**
 * Câu hỏi nối tiếp gợi ý ngay dưới câu trả lời gần nhất, tùy loại thẻ Alune vừa trả.
 * Các câu này được chọn để backend hiểu là hỏi tiếp về cùng chủ đề (chat.contextualize).
 */
export function followUpQuestions(response: ChatResponse | undefined): string[] {
  if (!response) return [];
  const types = new Set(response.cards.map((c) => c.type));
  if (types.has("scam_alert")) {
    return [
      "Mình nên làm gì tiếp theo?",
      "Làm sao nhận biết tin nhắn lừa đảo?",
      "Mình đã lỡ bấm vào link thì sao?",
    ];
  }
  if (types.has("plan_compare")) {
    return [
      "Thế còn kỳ hạn dài hơn thì sao?",
      "Vì sao mình chỉ được hạn mức này?",
      "Làm sao để lên bậc nhanh hơn?",
    ];
  }
  if (types.has("what_if") || types.has("credit_readiness")) {
    return [
      "Mình nên nạp heo đất bao nhiêu mỗi tuần?",
      "Thế còn nếu mình trả hóa đơn đúng hạn hơn?",
      "Mình mua tai nghe 1,8 triệu có được không?",
    ];
  }
  if (response.recommendation?.type === "info") {
    return ["Làm sao nhận biết tin nhắn lừa đảo?", "Hạn mức hợp pháp của mình là bao nhiêu?"];
  }
  return [];
}
