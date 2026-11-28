import { ComingSoon } from "@/components/ComingSoon";

export default function ChatPage() {
  return (
    <ComingSoon
      title="Trò chuyện với Alune"
      description="Hỏi về một khoản mua, mức sẵn sàng tín dụng hay một tin nhắn đáng ngờ. Mỗi câu trả lời đều kèm bằng chứng từ chính giao dịch của bạn."
      features={[
        "Câu trả lời kèm thẻ bằng chứng bấm được",
        "Câu hỏi gợi ý theo từng nhân vật",
        "Hiển thị từng bước khi Alune đang xử lý",
      ]}
    />
  );
}