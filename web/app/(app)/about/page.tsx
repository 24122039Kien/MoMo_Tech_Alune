"use client";

import { ScreenHeader } from "@/components/ScreenHeader";
import { Badge } from "@/components/ui";
import { t } from "@/lib/i18n";

// Short explanation for users and judges: where data comes from, what computes numbers, and where the limits are.
// Sources: backend/alune/ml/scoring/credit.py, plan_and_report/model_results/ML_IN_APP.md,
// answer.md sections 6 and 7.

const sections = (): { title: string; tone: "rose" | "success" | "warning" | "neutral"; tag: string; items: string[] }[] => [
  {
    title: t("Dữ liệu", "Data"),
    tone: "rose",
    tag: t("Mô phỏng", "Simulated"),
    items: [
      t("Ba nhân vật An, Bình, Chi có 6 tháng giao dịch được sinh mô phỏng, không phải người thật.", "The three characters An, Bình and Chi have 6 months of simulated transactions; they are not real people."),
      t("Số dư, chuyển tiền, heo đất và trả góp đều là tiền mô phỏng. Không có khoản vay hay giao dịch thật nào.", "Balances, transfers, piggy banks and installments are all simulated money. There are no real loans or payments."),
      t("Mỗi phiên có dữ liệu riêng. Bấm “Đặt lại” để quay về dữ liệu gốc.", "Each session has its own data. Tap “Reset” to go back to the original data."),
    ],
  },
  {
    title: t("Số liệu do code tính, AI chỉ diễn đạt", "Code computes the numbers, AI only explains"),
    tone: "success",
    tag: t("Có bằng chứng", "With evidence"),
    items: [
      t("Mọi con số (thu chi, hạn mức, số tiền trả mỗi kỳ) do code tính, không do AI tự nghĩ ra.", "Every number (income, spending, limits, installment amounts) is computed by code, never made up by the AI."),
      t("Mỗi câu khẳng định trong AI Chat gắn với một bằng chứng. Bấm vào thẻ bằng chứng để xem số liệu và giao dịch gốc.", "Every claim in AI Chat is linked to evidence. Tap an evidence chip to see the numbers and the original transactions."),
      t("Câu nào không có bằng chứng sẽ bị chặn trước khi hiển thị. Khi AI không trả lời được, Alune dùng câu trả lời soạn sẵn từ code.", "A claim without evidence is blocked before it is shown. When the AI cannot answer, Alune uses an answer written by code."),
    ],
  },
  {
    title: t("Bậc tín dụng T0 · T1 · T2", "Credit tiers T0 · T1 · T2"),
    tone: "neutral",
    tag: t("Luật + mô hình", "Rules + model"),
    items: [
      t("Bậc do luật quyết định: lên T1 cần có thu nhập ít nhất 5/6 tháng, tối đa 1 tháng chi nhiều hơn thu, tối đa 1 hóa đơn trễ hạn, và khả năng trả đúng hạn ước tính từ khoảng 78% trở lên.", "Rules decide the tier: T1 needs income in at least 5 of 6 months, at most 1 month spending more than income, at most 1 late bill, and an estimated on-time repayment chance of about 78% or more."),
      t("Khả năng trả đúng hạn đến từ một mô hình học máy (LightGBM) đọc lịch sử trả hóa đơn 6 tháng gần nhất.", "The on-time repayment chance comes from a machine learning model (LightGBM) that reads your last 6 months of bill payments."),
      t("Lên T2 cần trả đúng hạn 3 kỳ trả góp đầu tiên trên Alune.", "T2 needs your first 3 installments on Alune paid on time."),
    ],
  },
  {
    title: t("Giới hạn của mô hình", "Model limits"),
    tone: "warning",
    tag: t("Cần biết", "Good to know"),
    items: [
      t("Mô hình học từ dữ liệu công khai về chủ thẻ tín dụng ở Đài Loan (bộ UCI “Default of Credit Card Clients”), không phải từ sinh viên Việt Nam.", "The model learned from public data on credit card holders in Taiwan (the UCI “Default of Credit Card Clients” set), not from Vietnamese students."),
      t("Vì vậy con số chỉ dùng để xếp hạng mức sẵn sàng, không phải xác suất thật và không phải quyết định cho vay.", "So the number only ranks readiness; it is not a real probability and not a lending decision."),
      t("Alune tính cả vài ngày trễ hạn là một tháng trễ, nên khắt khe hơn dữ liệu mô hình đã học.", "Alune counts even a few days late as a late month, which is stricter than the data the model learned from."),
    ],
  },
  {
    title: t("An toàn khi có tiền", "Safety with money"),
    tone: "rose",
    tag: t("Mức A–D", "Levels A–D"),
    items: [
      t("AI chỉ đề xuất. Mọi hành động có tiền đều cần bạn xác nhận, và server tự xếp mức rủi ro.", "The AI only suggests. Every money action needs your confirmation, and the server sets the risk level."),
      t("Mức A (nạp heo đất nhỏ) làm ngay, có Hoàn tác 10 giây. Mức B (trả góp, rút heo đất, chuyển cho người quen) cần PIN.", "Level A (small piggy bank deposits) runs at once with a 10-second Undo. Level B (installments, piggy bank withdrawals, transfers to known people) needs your PIN."),
      t("Mức C (người nhận mới, số tiền bất thường) cần lý do, mã xác nhận và chờ đếm ngược. Mức D (dấu hiệu lừa đảo rõ) bị chặn.", "Level C (new recipient, unusual amount) needs a reason, a confirmation code and a countdown. Level D (clear scam signs) is blocked."),
    ],
  },
  {
    title: t("Quyền riêng tư", "Privacy"),
    tone: "neutral",
    tag: t("Riêng tư", "Private"),
    items: [
      t("Tin nhắn bạn dán để kiểm tra lừa đảo được che số điện thoại và số tài khoản trước khi gửi cho mô hình AI.", "Messages you paste for a scam check have phone and account numbers masked before they reach the AI model."),
      t("Dữ liệu của từng phiên tách riêng: hai người dùng cùng nhân vật không thấy hành động của nhau.", "Each session's data is separate: two people using the same character don't see each other's actions."),
    ],
  },
];

export default function AboutPage() {
  return (
    <div className="flex-1 overflow-y-auto px-5 pb-8 pt-6">
      <ScreenHeader
        title={t("Cách Alune hoạt động", "How Alune works")}
        backHref="/more"
        backLabel={t("Thêm", "More")}
      />

      <p className="mb-4 text-[14px] leading-relaxed text-body">
        {t(
          "Alune là bản demo dự thi. Trang này cho biết dữ liệu đến từ đâu, con số do ai tính và mô hình có giới hạn gì.",
          "Alune is a contest demo. This page explains where the data comes from, who computes the numbers and what the model's limits are.",
        )}
      </p>

      <div className="flex flex-col gap-3">
        {sections().map((section) => (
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
