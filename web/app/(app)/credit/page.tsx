import { ComingSoon } from "@/components/ComingSoon";

export default function CreditPage() {
  return (
    <ComingSoon
      title="Mức sẵn sàng tín dụng"
      description="Xem bạn đang ở bậc nào, vì sao, và cần làm gì để lên bậc tiếp theo."
      features={[
        "Bậc T0, T1, T2 và lộ trình lên bậc",
        "Yếu tố tốt và xấu kèm bằng chứng",
        "Các bước nhỏ để lên bậc trong vài tuần",
      ]}
    />
  );
}