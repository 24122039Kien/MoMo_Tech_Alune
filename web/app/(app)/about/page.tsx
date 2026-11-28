import { ComingSoon } from "@/components/ComingSoon";

export default function AboutPage() {
  return (
    <ComingSoon
      title="Cách Alune hoạt động"
      description="Alune dùng dữ liệu mô phỏng. Trang này sẽ giải thích dữ liệu đến từ đâu, mô hình đo gì và giới hạn của nó."
      features={[
        "Dữ liệu mô phỏng, không phải khoản vay thật",
        "Model card và giới hạn của mô hình",
        "Cách bằng chứng được kiểm chứng trước khi hiển thị",
      ]}
      backHref="/more"
      backLabel="Thêm"
    />
  );
}