# Ghi chú của Tú, 02/12/2026: việc đã bàn và chưa làm

Đây là danh sách để khỏi quên. Việc đã có trong [backlog.md](backlog.md) (B1–B9) chỉ nhắc lại ID. Mỗi mục có **vì sao** và **ai đụng vào**.
Hạn: nộp 23:59:59 ngày 03/12; từ 18:00 ngày 03/12 không merge hay deploy (luật cuộc thi 31.4).

## A. Đang làm dở, cần chốt ngay

| # | Việc | Trạng thái |
|---|---|---|
| A1 | Push và mở PR nhánh `feat/tu/category-model` (2 commit, test qua) | Đã commit, chưa push |
| A2 | Sửa chat "mua laptop 50 triệu": bỏ thẻ "Ghi nhanh vào sổ giao dịch −50 triệu" (người dùng chưa mua, ghi sổ là sai), bỏ chữ "Mức A", "Bậc T1 · 642 điểm" ở giao diện thường (giữ trong "Chi tiết kỹ thuật"), đổi bảng 4 phương án thành **một kế hoạch có mốc thời gian**, phương án khác để sau nút "Xem phương án khác"; bỏ chuỗi khó hiểu như "1563% thu nhập min" | Chưa làm. Web là của Tài, soạn câu trả lời là của Kiên: báo cả hai |
| A3 | Cập nhật `ARCHITECTURE.md`: sổ nợ D21 đã xong, thêm khóa phiên (`lock_session`), mô tả module `ml/category`, đổi mốc `main @` | Chưa làm; nên làm sau khi PR refactor của Kiên vào `main` |
| A4 | Báo Kiên: PR 16 sửa `actions.py`, `sessions.py`, `records.py`, `pin.py`; `reset_session` **chưa** có khóa | Chưa báo |
| A5 | Báo Kiên: nhánh `refactor/kien/tech-debt` quá lớn (70 file, +3.872/-1.524) và lẫn commit deploy của Tài; nên tách PR. Cần thử một lượt chat thật sau khi deploy vì đã tách `gateway.chat` | Chưa báo |

## B. Hàng đợi AI theo 4 nấc (phân loại, giải thích, dự báo, hành động)

| # | Việc | Ghi chú |
|---|---|---|
| B-1 | **Dự báo cuối tháng**: tốc độ chi hiện tại, kèm khoảng "7 trên 10 khả năng nằm giữa X và Y". Dùng thống kê, không dùng model nặng | Dữ liệu persona là giả nên model học sẽ không chứng minh được gì |
| B-2 | **Khoản chi bất thường**: trung vị và MAD theo từng danh mục, nói kiểu "gấp 2,3 lần mức bạn hay chi" | Giải thích được cho sinh viên |
| B-3 | **Biểu đồ phân tích**: backend trả dữ liệu dựng sẵn (chi theo danh mục, đường chi lũy kế so với dự báo, khoản bất thường); phần vẽ là của Tài | Liên quan B4 trong backlog.md |
| B-4 | **Giải thích xác suất đơn giản** cho sinh viên (không dùng thuật ngữ thống kê) | Viết mẫu câu và test cách diễn đạt |
| B-5 | **Heo đất và quỹ có kế hoạch**: "để dành 3 triệu trước 30/1" thì mỗi tuần để bao nhiêu, xác suất đạt; tạo heo đất có xác nhận A–D | Backlog B5. Chưa kiểm tra code "Quỹ nhóm" có tồn tại không |
| B-6 | **Chuyển tiền từ ảnh hoặc tin nhắn** (kiểu Cake: tự điền 4 trường, người dùng xác nhận) bằng LLM vision qua gateway, nối với Scam Guard | Điểm nổi bật nhất, nối được với voice |
| B-7 | **Tổng kết tuần chủ động** (kiểu Monarch), lời nhắc đăng ký tăng giá (kiểu Rocket Money) | Không cần model mới |
| B-8 | **Giọng điệu** (kiểu Cleo, Hype/Roast) chỉ là prompt; phải chạy lại eval để chắc verifier không bị ảnh hưởng | Rẻ nhất |
| B-9 | **Lời khuyên theo vị trí** (ví dụ tiệm giặt ủi rẻ hơn gần đây) | **Không có nguồn giá**: OpenStreetMap chỉ cho vị trí tiệm. Chỉ làm "tiệm gần nhất" kèm giá người dùng nhập hoặc bảng giá mẫu ghi rõ là mẫu. Vị trí phải xin phép, không lưu |
| B-10 | **Voice chuyển cho 2 người cùng lúc**, xác nhận mỗi người một lần bằng vân tay (mô phỏng) | Mỗi người nhận là một action riêng. **Phải xét hạn mức theo tổng** của lượt nói, nếu không chia nhỏ 1,9tr + 1,9tr sẽ né hạn 2tr. Người nhận mới (bậc C) vẫn cần lý do và đếm ngược. Vân tay web chỉ là mô phỏng, server cần PIN đã nhập một lần trong phiên |

## C. Dữ liệu và kiến trúc

| # | Việc | Ghi chú |
|---|---|---|
| C1 | **Chuyển giao dịch persona vào database** (migration `0004`: bảng giao dịch, hóa đơn, heo đất gắn persona, nạp từ generator có seed; `WalletView` đọc từ DB; lớp phủ phiên giữ nguyên) | Hiện lịch sử persona **sinh trong bộ nhớ** từ code có seed; `personas.json` chỉ là bản xuất. Việc người dùng làm đã nằm trong DB (`session_events`, `actions`, `sessions`, `conversations`). Đụng `wallet.py` của Kiên |
| C2 | Tài khoản tự tạo trên web chỉ ở `localStorage`; heo đất, trả góp, gói đăng ký ở trình duyệt nên chat không biết (nợ D7) | Việc lớn, chỉ làm nếu còn thời gian |
| C3 | **Chuẩn bị nối API MoMo**: xem mục D | Làm sau cuộc thi |
| C4 | Ghi hash artifact ML và commit notebook vào `KAGGLE_RUNS.md`, test kiểm hash (nợ D12). Model danh mục đã làm sẵn kiểu này | Model tín dụng chưa |

## D. Nối API MoMo sau này: hiện chưa sẵn sàng

- Code hiện **gắn thẳng vào persona giả**: `wallet.py` gọi `personas.by_user_id`, các router và `sessions.py` gọi `by_persona_id`; hành động tiền ghi vào `session_events`, không gọi dịch vụ thanh toán nào.
- Cái đã độc lập với nguồn dữ liệu: model phân loại danh mục (nhận văn bản, trả danh mục), chính sách bậc A–D, verifier, Scam Guard.
- Cần làm khi có API: định nghĩa một giao diện (`WalletSource`: giao dịch, số dư, hóa đơn, heo đất, gửi lệnh chuyển tiền) với hai bản cài đặt (persona giả và MoMo thật) chọn bằng cấu hình; ánh xạ danh mục của MoMo sang 9 danh mục của Alune; huấn luyện và đánh giá lại model danh mục trên ghi chú thật; model tín dụng đang train trên dữ liệu Đài Loan nên cần feature từ dữ liệu MoMo; xác nhận thật phải dùng cơ chế của MoMo thay cho PIN demo.
- Ước lượng: khoảng 200 dòng cho giao diện và ánh xạ. Chỉ nên làm sau cuộc thi; với giám khảo, chỉ cần nói kiến trúc đã tách lớp.

## E. Model phân loại danh mục: việc tiếp theo

- **Gán nhãn tay bằng người thật**: mỗi người trong nhóm viết khoảng 50 ghi chú chi tiêu **không xem dữ liệu train**, gán nhãn độc lập. Hiện cả dữ liệu train và eval do model AI sinh, nên 89% chỉ là cận trên; với câu khác hẳn dữ liệu train chỉ còn 72%.
- Độ đồng thuận hai lần gán nhãn hiện là 300/300 (kappa 1,0): đáng ngờ, chưa kiểm chứng.
- Điểm yếu đã biết: câu chỉ có tên thương hiệu (75%: Katinat, Mixue, Circle K, EVN); "hùn tiền", "tiền tip" mơ hồ giữa chuyển tiền và mua sắm.
- Chạy lại `python scripts/train_category.py` rồi `python scripts/eval_category.py --report ...` sau mỗi lần đổi dữ liệu; test sẽ báo nếu quên train lại.
- Mới nối vào **ghi chi tiêu bằng giọng nói**. Chưa nối vào chỗ khác (tìm kiếm giao dịch, thêm tay trên web).

## F. Việc cũ chưa trả lời, đừng quên

- Sửa `render.yaml` của Tài cho gói Render Starter (7 đô/tháng). Kiên đã thêm Render Blueprint trong nhánh refactor: cần xem lại.
- README vẫn ghi "baseline"; `submission/` còn trống (hướng dẫn, slide, video, file nén).
- Deploy rồi chạy smoke test (`scripts/smoke_test.py`).
- Kiểm định lại judge rubric (backlog B8).
- Báo Tài: PR 14 đã merge không qua review. Báo Kiên: một lần merge thẳng vào `main`.
- Quét hóa đơn trả số dựng sẵn (backlog B7): nhánh refactor của Kiên đã chuyển qua gateway (D5), cần kiểm lại khi không đọc được ảnh thì báo lỗi thật.
- File cá nhân **đừng commit**: dòng `learning/` trong `.gitignore`, `plan_and_report/chi_phi_deploy.xlsx`, `plan_and_report/hoc_tu_do_an_khac.md`, các báo cáo eval trong `backend/eval/reports/`.
