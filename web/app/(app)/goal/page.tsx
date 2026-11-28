import { ComingSoon } from "@/components/ComingSoon";

export default function GoalPage() {
  return (
    <ComingSoon
      title="Mục tiêu tiết kiệm"
      description="Nạp tiền vào heo đất theo từng mục tiêu và theo dõi tiến độ tích lũy của bạn."
      features={[
        "Tạo và quản lý mục tiêu tiết kiệm",
        "Nạp tiền nhanh từ ví chính",
        "Theo dõi tiến độ mở khóa hạn mức",
      ]}
      backHref="/wallet"
      backLabel="Tổng quan"
    />
  );
}
