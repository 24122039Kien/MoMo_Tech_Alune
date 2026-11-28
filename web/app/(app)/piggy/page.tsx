import { ComingSoon } from "@/components/ComingSoon";

export default function PiggyPage() {
  return (
    <ComingSoon
      title="Heo đất"
      description="Nạp tiền theo mục tiêu và theo dõi tiến độ mở khóa hạn mức."
      features={[
        "Nạp tiền vào từng mục tiêu",
        "Thanh tiến độ mở khóa hạn mức",
        "Lịch sử các lần nạp",
      ]}
      backHref="/more"
      backLabel="Thêm"
    />
  );
}