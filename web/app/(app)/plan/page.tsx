import { ComingSoon } from "@/components/ComingSoon";

export default function PlanPage() {
  return (
    <ComingSoon
      title="Kế hoạch mua"
      description="Nhập món muốn mua và giá tiền, Alune so sánh các cách trả phù hợp với dòng tiền của bạn."
      features={[
        "So sánh trả ngay, trả góp và chờ tích lũy",
        "Biểu đồ dòng tiền 6 tháng",
        "Đánh dấu tháng có nguy cơ thiếu tiền",
      ]}
    />
  );
}