import type { ReactNode } from "react";

/**
 * Khung điện thoại: full màn hình trên mobile; trên desktop >= 1024px hiện bố cục 2 cột
 * gồm khung ứng dụng và bảng "Cách Alune hoạt động" (UI-02 trong flows.md).
 */
export function AppFrame({ children }: { children: ReactNode }) {
  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-[1040px] items-center justify-center lg:gap-10 lg:px-8">
      {/* Cột 1: Khung ứng dụng mobile */}
      <div className="mx-auto flex h-dvh w-full max-w-[430px] shrink-0 flex-col overflow-hidden bg-canvas md:my-6 md:h-[calc(100dvh-3rem)] md:max-h-[880px] md:rounded-[36px] md:border md:border-hairline-strong md:shadow-lg lg:mx-0">
        {children}
      </div>

      {/* Cột 2: Bảng "Cách Alune hoạt động" chỉ hiện trên Desktop >= 1024px */}
      <aside
        aria-label="Cách Alune hoạt động"
        className="hidden max-w-[440px] flex-1 flex-col gap-5 rounded-[28px] border border-hairline-strong bg-white/90 p-6 shadow-sm lg:flex"
      >
        <div>
          <span className="inline-flex items-center rounded-full bg-blush-50 px-3 py-1 text-[11px] font-semibold text-rose-deep">
            Mô phỏng · Không phải khoản vay thật
          </span>
          <h2 className="mt-2 font-display text-[22px] font-bold text-ink">
            Cách Alune hoạt động
          </h2>
          <p className="mt-1 text-[13px] leading-relaxed text-muted">
            <strong className="text-ink">
              Code quyết định → AI giải thích → Code kiểm lại.
            </strong>{" "}
            LLM không tự tính tiền hay tự duyệt vay; mọi con số đều gắn với chip
            bằng chứng từ giao dịch gốc.
          </p>
        </div>

        <div className="rounded-[18px] border border-hairline bg-canvas p-4">
          <p className="text-[12px] font-bold uppercase tracking-wide text-rose-deep">
            3 kịch bản kiểm thử nhanh
          </p>
          <ul className="mt-2.5 flex flex-col gap-2 text-[12px] leading-relaxed text-ink">
            <li>
              <strong>1. An (an@alune.vn):</strong> Đủ điều kiện T1 — hỏi{" "}
              <em>“Mua tai nghe 1,8 triệu trả góp được không?”</em>, bấm chip 📎
              xem bằng chứng, xác nhận <strong>Mức B</strong>.
            </li>
            <li>
              <strong>2. Bình (binh@alune.vn):</strong> Chưa nên vay (T0) — hỏi{" "}
              <em>“Mua laptop 15 triệu”</em>, xem lộ trình 6 tuần lên T1, tạo
              heo đất <strong>Mức A</strong> có <strong>Hoàn tác 10s</strong>.
            </li>
            <li>
              <strong>3. Chi (chi@alune.vn):</strong> Bị lừa đảo — dán tin{" "}
              <em>“vay duyệt 5 phút, chuyển phí hồ sơ 500k”</em> hoặc vào{" "}
              <strong>Chuyển tiền</strong> → bị chặn cứng <strong>Mức D</strong>.
            </li>
          </ul>
        </div>

        <div className="grid grid-cols-2 gap-2.5 text-[12px]">
          <div className="rounded-[14px] border border-hairline bg-white p-3">
            <p className="font-bold text-success">Mức A · Tự động + Hoàn tác</p>
            <p className="mt-0.5 text-muted">
              Tạo & nạp heo đất nhỏ, hoàn tác được trong 10 giây.
            </p>
          </div>
          <div className="rounded-[14px] border border-hairline bg-white p-3">
            <p className="font-bold text-ink">Mức B · Xác nhận 1 bước</p>
            <p className="mt-0.5 text-muted">
              Trả góp trong hạn mức hoặc chuyển tiền an toàn ≤ 2 triệu.
            </p>
          </div>
          <div className="rounded-[14px] border border-hairline bg-white p-3">
            <p className="font-bold text-warning">Mức C · Hỏi lý do + 10s</p>
            <p className="mt-0.5 text-muted">
              Chuyển &gt; 2 triệu hoặc rủi ro trung bình: đếm ngược 10s.
            </p>
          </div>
          <div className="rounded-[14px] border border-danger/30 bg-[#fff0f2] p-3">
            <p className="font-bold text-danger">Mức D · Chặn cứng</p>
            <p className="mt-0.5 text-body">
              Scam rủi ro cao: không có nút tiếp tục, chỉ có lối thoát.
            </p>
          </div>
        </div>
      </aside>
    </div>
  );
}
