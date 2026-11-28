import { ComingSoon } from "@/components/ComingSoon";

export default function TransferPage() {
  return (
    <ComingSoon
      title="Chuyển tiền"
      description="Kiểm tra người nhận trước khi tiền rời ví, và dán tin nhắn lạ để Alune phân tích."
      features={[
        "Kiểm tra người nhận lần đầu và số tiền bất thường",
        "Dán tin nhắn để Scam Guard tìm dấu hiệu lừa đảo",
        "Cảnh báo có đếm ngược khi rủi ro cao",
      ]}
      backHref="/more"
      backLabel="Thêm"
    />
  );
}