import { ScreenHeader } from "@/components/ScreenHeader";
import { Badge } from "@/components/ui";

// Giải thích ngắn cho người dùng và giám khảo: dữ liệu từ đâu, số do ai tính, giới hạn ở đâu.
// Nguồn: backend/alune/ml/scoring/credit.py, plan_and_report/model_results/ML_IN_APP.md,
// answer.md mục 6 và 7.

const SECTIONS: { title: string; tone: "rose" | "success" | "warning" | "neutral"; tag: string; items: string[] }[] = [
  {
    title: "Dữ liệu",
    tone: "rose",
    tag: "Mô phỏng",
    items: [
      "Ba nhân vật An, Bình, Chi có 6 tháng giao dịch được sinh mô phỏng, không phải người thật.",
      "Số dư, chuyển tiền, heo đất và trả góp đều là tiền mô phỏng. Không có khoản vay hay giao dịch thật nào.",
      "Mỗi phiên có dữ liệu riêng. Bấm “Đặt lại” để quay về dữ liệu gốc.",
    ],
  },
  {
    title: "Số liệu do code tính, AI chỉ diễn đạt",
    tone: "success",
    tag: "Có bằng chứng",
    items: [
      "Mọi con số (thu chi, hạn mức, số tiền trả mỗi kỳ) do code tính, không do AI tự nghĩ ra.",
      "Mỗi câu khẳng định trong AI Chat gắn với một bằng chứng. Bấm vào thẻ bằng chứng để xem số liệu và giao dịch gốc.",
      "Câu nào không có bằng chứng sẽ bị chặn trước khi hiển thị. Khi AI không trả lời được, Alune dùng câu trả lời soạn sẵn từ code.",
    ],
  },
  {
    title: "Bậc tín dụng T0 · T1 · T2",
    tone: "neutral",
    tag: "Luật + mô hình",
    items: [
      "Bậc do luật quyết định: lên T1 cần có thu nhập ít nhất 5/6 tháng, tối đa 1 tháng chi nhiều hơn thu, tối đa 1 hóa đơn trễ hạn, và khả năng trả đúng hạn ước tính từ khoảng 78% trở lên.",
      "Khả năng trả đúng hạn đến từ một mô hình học máy (LightGBM) đọc lịch sử trả hóa đơn 6 tháng gần nhất.",
      "Lên T2 cần trả đúng hạn 3 kỳ trả góp đầu tiên trên Alune.",
    ],
  },
  {
    title: "Giới hạn của mô hình",
    tone: "warning",
    tag: "Cần biết",
    items: [
      "Mô hình học từ dữ liệu công khai về chủ thẻ tín dụng ở Đài Loan (bộ UCI “Default of Credit Card Clients”), không phải từ sinh viên Việt Nam.",
      "Vì vậy con số chỉ dùng để xếp hạng mức sẵn sàng, không phải xác suất thật và không phải quyết định cho vay.",
      "Alune tính cả vài ngày trễ hạn là một tháng trễ, nên khắt khe hơn dữ liệu mô hình đã học.",
    ],
  },
  {
    title: "An toàn khi có tiền",
    tone: "rose",
    tag: "Mức A–D",
    items: [
      "AI chỉ đề xuất. Mọi hành động có tiền đều cần bạn xác nhận, và server tự xếp mức rủi ro.",
      "Mức A (nạp heo đất nhỏ) làm ngay, có Hoàn tác 10 giây. Mức B (trả góp, rút heo đất, chuyển cho người quen) cần PIN.",
      "Mức C (người nhận mới, số tiền bất thường) cần lý do, mã xác nhận và chờ đếm ngược. Mức D (dấu hiệu lừa đảo rõ) bị chặn.",
    ],
  },
  {
    title: "Quyền riêng tư",
    tone: "neutral",
    tag: "Riêng tư",
    items: [
      "Tin nhắn bạn dán để kiểm tra lừa đảo được che số điện thoại và số tài khoản trước khi gửi cho mô hình AI.",
      "Dữ liệu của từng phiên tách riêng: hai người dùng cùng nhân vật không thấy hành động của nhau.",
    ],
  },
];

export default function AboutPage() {
  return (
    <div className="flex-1 overflow-y-auto px-5 pb-8 pt-6">
      <ScreenHeader title="Cách Alune hoạt động" backHref="/more" backLabel="Thêm" />

      <p className="mb-4 text-[14px] leading-relaxed text-body">
        Alune là bản demo dự thi. Trang này cho biết dữ liệu đến từ đâu, con số do ai tính và mô
        hình có giới hạn gì.
      </p>

      <div className="flex flex-col gap-3">
        {SECTIONS.map((section) => (
          <section
            key={section.title}
            className="rounded-[20px] border border-hairline bg-white p-4 shadow-sm"
          >
            <div className="mb-2 flex items-center justify-between gap-2">
              <h2 className="text-[15px] font-bold text-ink">{section.title}</h2>
              <Badge tone={section.tone}>{section.tag}</Badge>
            </div>
            <ul className="flex flex-col gap-1.5">
              {section.items.map((item) => (
                <li key={item} className="text-[13px] leading-relaxed text-body">
                  • {item}
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </div>
  );
}
