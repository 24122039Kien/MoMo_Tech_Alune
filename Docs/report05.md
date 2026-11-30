# Báo cáo 05: Chạy thử toàn bộ web app sau khi merge (30/11)

> Người viết: Kiên · Ngày 30/11/2026 · Ảnh chụp: [Docs/report05/](report05/)
>
> Mục đích: ghi lại web app **hiện có những chức năng gì, mỗi chức năng chạy như thế nào**, kèm ảnh chụp từ app thật, và các lỗi tìm được trước khi deploy.

## 1. Việc đã làm trong lượt này

| Bước | Kết quả |
|---|---|
| Push `main` | 4 commit của đợt rà soát trước deploy (rate limit sau proxy, ẩn `/docs` khi prod, lỗi 404/405 đúng định dạng, băm mật khẩu demo) đã lên `origin/main`. |
| Merge `feat/tai/frontend-ui` | Gồm 3 commit mới của Tài: `16b5a3d` (merge LangGraph vào nhánh), `8f370f0` (nhiều phiên chat), `23812d1` (thông báo số dư, ngăn phiên chat, xếp hạng phương án, tiêu chí bậc tín dụng). |
| Conflict | 1 chỗ, ở `backend/alune/llm/graph/build.py`. Hai bên viết cùng một điều kiện nhưng xuống dòng khác nhau. Mình giữ bản theo `ruff format`; logic không đổi. |
| Kiểm tra | Backend: `ruff check` và `ruff format --check` sạch, **488 test pass**. Web: `lint`, `typecheck`, `build` pass. Hợp đồng `openapi.json` vẫn khớp với `schemas.py`. |
| Chạy thử | Có 12 kịch bản tự động trên app thật và **40 ảnh**. Không có lỗi JavaScript nào trên trang. |

## 2. Cách chạy thử

- **Backend**: `uvicorn` với `ML_IMPL=real` (model và dữ liệu persona thật của Tu), dùng một SQLite mới tạo, `APP_ENV=dev`.
- **Web**: `next start` từ bản build production.
- **Trình duyệt**: Microsoft Edge điều khiển bằng Playwright, khung hình điện thoại 430 × 900. Mỗi kịch bản mở một phiên trình duyệt sạch và đăng nhập lại từ đầu. Script nằm ngoài repo vì chỉ dùng để chụp báo cáo.
- **LLM**: máy chạy thử **không có API key**, nên câu trả lời chat đi theo đường dự phòng:
  - router theo luật;
  - câu trả lời dựng từ template (nhãn "Trả lời nhanh từ dữ liệu").

  Mọi con số và quyết định vẫn do code tính, đúng như khi có LLM. Khi deploy có key thì câu chữ tự nhiên hơn, nhưng số liệu và thẻ hành động không đổi.

## 3. Bản đồ chức năng

| Màn hình | Đường dẫn | Chức năng chính | Dữ liệu lấy từ | Trạng thái |
|---|---|---|---|---|
| Đăng nhập | `/` | 3 tài khoản demo, quên mật khẩu | Trình duyệt (mật khẩu đã băm) | ✅ |
| Tổng quan (Ví) | `/wallet` | Số dư, mức nên tiêu mỗi ngày, thu/chi, hóa đơn sắp đến hạn | `/api/wallet`, `/api/transactions` | ✅ |
| AI Chat | `/chat` | Hỏi mua trả góp, bậc tín dụng, kiểm tra tin lừa đảo, nhiều phiên chat | `/api/chat` (LangGraph) | ✅ |
| Xác nhận hành động | trong Chat, Chuyển tiền, Mục tiêu | Mức A–D, PIN, mã xác nhận, chặn lừa đảo | `/api/actions`, `/api/session/pin` | ✅ |
| Chuyển tiền an toàn | `/transfer` | Gõ hoặc nói câu lệnh để điền form, server xếp mức rủi ro | `/api/voice/parse`, `/api/actions` | ✅ |
| Sẵn sàng tín dụng | `/credit` | Điểm, bậc T0–T2, yếu tố ảnh hưởng, lộ trình lên bậc | `/api/credit/readiness` | ⚠️ chú thích ngưỡng điểm (mục 5) |
| Ngân sách & An toàn | `/plan` | Kế hoạch mua, tối ưu ngân sách, Scam Guard | `/api/plan`, `/api/scam/check` | ⚠️ 2 lỗi (mục 5) |
| Mục tiêu & Heo đất | `/goal` | Tạo heo đất, nạp tiền, hoàn tác, lịch nhắc | `/api/actions` + lớp phủ trong trình duyệt | ✅ |
| Lịch sử giao dịch | `/transactions` | Lọc, tìm, ghi bằng câu nói, quét hóa đơn | `/api/transactions`, `/api/voice/record`, `/api/receipt/scan` | ✅ |
| Thống kê | `/analytics` | Điểm sức khỏe tài chính, biểu đồ, dự báo cuối tháng, khoản chi bất thường, xuất CSV/PDF | Tính ở frontend từ giao dịch | ✅ |
| Đăng ký định kỳ | `/subscriptions` | Phát hiện khoản lặp lại, quản lý gói | Tính ở frontend + lớp phủ | ✅ |
| Tài khoản | `/profile` | Hồ sơ tài chính, đặt/đổi PIN, đặt lại dữ liệu, đăng xuất | Trình duyệt + `/api/session/pin` | ✅ |
| Thêm | `/more` | Menu tới các màn còn lại | — | ✅ |
| Onboarding | `/onboarding` | Hỏi thông tin cơ bản | Trình duyệt | ✅ |
| Heo đất, Cách Alune hoạt động | `/piggy`, `/about` | Trang chờ "Đang phát triển". Không có nút nào dẫn tới; nút Heo đất trên Ví đã trỏ sang `/goal`. | — | ⏸️ |

Chỉ có 3 persona mẫu là **An** (bậc T1), **Bình** (bậc T0) và **Chi** (kịch bản bị lừa đảo). Tạo tài khoản mới đang tắt (`ALLOW_SIGN_UP=false`), vì backend chỉ có dữ liệu của 3 persona này.

## 4. Chi tiết từng chức năng

### 4.1 Đăng nhập

<table><tr>
<td><img src="report05/01_login.png" width="240"></td>
<td><img src="report05/02_login_wrong_password.png" width="240"></td>
<td><img src="report05/03_forgot_password.png" width="240"></td>
</tr><tr><td>Màn đăng nhập</td><td>Sai mật khẩu</td><td>Quên mật khẩu</td></tr></table>

- Bấm An, Bình hoặc Chi để điền sẵn tài khoản. Mật khẩu mặc định là `123456`; nếu đã đổi mật khẩu thì ô mật khẩu để trống.
- Mật khẩu lưu trong trình duyệt dưới dạng băm PBKDF2 kèm salt, không lưu chữ thường. Có dòng nhắc "đừng dùng mật khẩu thật".
- Sau khi đăng nhập, web gọi `POST /api/session` để lấy Bearer token (hạn 2 giờ). Mọi API phía sau đều cần token này.

### 4.2 Tổng quan (Ví)

<table><tr>
<td><img src="report05/04_wallet.png" width="240"></td>
<td><img src="report05/05_wallet_hidden.png" width="240"></td>
<td><img src="report05/90_wallet_chi.png" width="240"></td>
</tr><tr><td>Ví của An</td><td>Ẩn số dư</td><td>Ví của Chi: cảnh báo sắp vượt ngân sách</td></tr></table>

- **Mức nên tiêu mỗi ngày** = (số dư − hóa đơn đến hạn) ÷ số ngày còn lại tới kỳ thu nhập tiếp theo. Công thức hiện ngay dưới con số.
- Thu nhập và chi tiêu của tháng có biểu đồ nhỏ. Thanh ngân sách đổi màu và hiện cảnh báo khi dùng trên 90%, như ví của Chi.
- Hóa đơn sắp đến hạn có nút "Trả ngay"; có lối tắt tới Chuyển tiền, Đăng ký định kỳ, Heo đất và Quét lừa đảo.

### 4.3 AI Chat (LangGraph)

<table><tr>
<td><img src="report05/10_chat_empty.png" width="240"></td>
<td><img src="report05/11_chat_purchase.png" width="240"></td>
<td><img src="report05/12_chat_scam.png" width="240"></td>
</tr><tr><td>Câu hỏi gợi ý</td><td>"Mua tai nghe 1,8 triệu trả góp được không?"</td><td>Dán tin nhắn lừa đảo</td></tr>
<tr>
<td><img src="report05/13_chat_credit.png" width="240"></td>
<td><img src="report05/15_chat_need_price.png" width="240"></td>
<td><img src="report05/14_chat_forbidden.png" width="240"></td>
</tr><tr><td>"Sao mình chưa được lên bậc?"</td><td>"mua laptop dc ko" (thiếu giá)</td><td>Câu hỏi ngoài phạm vi (cổ phiếu)</td></tr></table>

Mỗi tin nhắn đi qua graph LangGraph ở backend:

1. **Router** xác định ý định và gọi agent nào. Luật trong code không bị LLM ghi đè:
   - số tiền do code đọc từ câu (hiểu cả "1,8 triệu", "1tr8", không dấu);
   - tin có dấu hiệu lừa đảo luôn được chuyển tới agent scam.
2. **Sub-agent chạy song song**:
   - *credit* tính điểm và bậc;
   - *plan* so sánh các phương án mua;
   - *scam* quét tin nhắn.
3. **Composer** viết câu trả lời.
4. **Verifier** kiểm tra mọi con số phải khớp bằng chứng. **Judge** chấm theo rubric và cho phép sửa tối đa 2 lần.
5. Có 6 lối ra: trả lời, đã sửa, trả lời một phần, hỏi lại, template, chuyển người.

Kết quả thấy được trên ảnh:

- **Hỏi mua**: bot trả lời đủ điều kiện, đề xuất "Trả góp 3 kỳ: 600.000đ/tháng, bằng 19% thu nhập tháng thấp nhất", kèm:
  - thẻ bậc T1 · 554 điểm;
  - so sánh 4 phương án;
  - lộ trình lên T2;
  - nút "Xem 12 bằng chứng từ dữ liệu".
- **Tin lừa đảo**: thẻ "Chặn giao dịch, mức D, rủi ro CAO (90%)", chỉ ra từng cụm từ đáng ngờ kèm giải thích, và không có nút cho phép chuyển tiền tiếp.
- **Hỏi bậc tín dụng**: chỉ gọi agent credit, nên không có thẻ phương án mua.
- **Thiếu giá** ("mua laptop dc ko"): bot không tự đoán giá mà hỏi lại "Món đó giá khoảng bao nhiêu?".
- **Ngoài phạm vi** (đầu tư, chỗ vay, mật khẩu/OTP): luôn trả về cùng một câu an toàn và không gọi agent nào.
- Mỗi câu trả lời có nút Nghe (đọc to), Sao chép và các câu hỏi tiếp theo gợi ý. Ô nhập có nút micro.

<table><tr>
<td><img src="report05/16_chat_sessions.png" width="240"></td>
</tr><tr><td>Danh sách phiên chat</td></tr></table>

- **Nhiều phiên chat** (Tài mới thêm): nút "Mới" tạo phiên mới. Nút "Phiên (n)" mở danh sách để chuyển, đổi tên hoặc xóa phiên. Danh sách lưu trong trình duyệt; mỗi phiên gửi kèm `conversation_id` để backend nhớ ngữ cảnh.

### 4.4 Xác nhận hành động theo mức A–D

AI không tự thực hiện hành động liên quan đến tiền. Mọi nút hành động đều tạo một yêu cầu chờ (`POST /api/actions`), và **server xếp mức** theo `policy.yaml`:

| Mức | Khi nào | Người dùng phải làm gì | Ảnh |
|---|---|---|---|
| A | Tạo heo đất, nạp heo đất, ghi chép | Bấm là xong, có nút hoàn tác trong vài giây | 4.7 |
| B | Đăng ký trả góp | Xem thẻ tóm tắt rồi nhập PIN 6 số | dưới đây |
| C | Chuyển tiền cho người lần đầu nhận | Ghi lý do, gõ lại mã 6 số, chờ 8 giây, rồi nhập PIN | 4.5 |
| D | Có dấu hiệu lừa đảo | Bị chặn, không có nút tiếp tục | 4.3, 4.5 |

<table><tr>
<td><img src="report05/40_profile_pin_set.png" width="240"></td>
<td><img src="report05/17_action_b_card.png" width="240"></td>
<td><img src="report05/18_action_b_wrong_pin.png" width="240"></td>
<td><img src="report05/19_action_b_done.png" width="240"></td>
</tr><tr><td>Đặt PIN ở Tài khoản</td><td>Thẻ xác nhận mức B</td><td>Sai PIN: "còn 4 lần thử"</td><td>Đúng PIN: đã ghi nhận</td></tr></table>

- PIN đặt cho từng phiên, lưu trên server dưới dạng băm scrypt. Sai 5 lần thì bị khóa.
- Mỗi yêu cầu có hạn 5 phút và chỉ xác nhận được một lần (idempotent).
- Log backend của lượt chạy thử ghi đúng thứ tự: PIN sai trả `422`, PIN đúng trả `200`.

### 4.5 Chuyển tiền an toàn

<table><tr>
<td><img src="report05/51_transfer_command.png" width="240"></td>
<td><img src="report05/52_transfer_review.png" width="240"></td>
<td><img src="report05/53_transfer_done.png" width="240"></td>
<td><img src="report05/54_transfer_level_d.png" width="240"></td>
</tr><tr><td>Gõ câu lệnh để điền form</td><td>Mức C: người nhận mới</td><td>Đã chuyển (mô phỏng)</td><td>Mức D: kịch bản lừa đảo của Chi</td></tr></table>

- Gõ hoặc nói "Chuyển cho Khoa 150 nghìn tiền sách" thì app tự tìm Khoa trong danh bạ demo và điền form. Giọng nói **chỉ điền form**, không tự chuyển tiền.
- "Kiểm tra & Chuyển tiền" gửi yêu cầu lên server để xếp mức:
  - Chuyển cho Khoa là **mức C**, lý do "lần đầu bạn chuyển cho người này".
  - Kịch bản "Cty Vay Nhanh 247 / phí hồ sơ giải ngân" là **mức D**: bị chặn, liệt kê lý do (số tài khoản từng xuất hiện trong tin lừa đảo, nội dung có dấu hiệu rõ) và các cụm từ đáng ngờ.
- Sau khi chuyển: số dư giảm 150.000đ, hiện thông báo "Biến động số dư −150.000đ".

### 4.6 Sẵn sàng tín dụng

<table><tr>
<td><img src="report05/20_credit.png" width="240"></td>
<td><img src="report05/21_credit_factor.png" width="240"></td>
<td><img src="report05/22_credit_binh.png" width="240"></td>
</tr><tr><td>An: T1, 554 điểm</td><td>Mở chi tiết một yếu tố</td><td>Bình: T0, 538 điểm, 3 yếu tố cần cải thiện</td></tr></table>

- Điểm và khả năng trả đúng hạn đến từ model của Tu (huấn luyện trên dữ liệu Taiwan bill-repayment, cộng scorecard).
- **Bậc do code quyết định**: phải qua đủ các cổng điều kiện (thu nhập đều, không trả trễ, không chi quá thu) và khả năng trễ hạn phải dưới ngưỡng (`ml/scoring/credit.py`).
- Mỗi yếu tố ảnh hưởng ghi rõ là "Điểm cộng" hay "Cần cải thiện" và có link sang lịch sử giao dịch làm bằng chứng.
- Lộ trình lên bậc liệt kê việc cụ thể cần làm. Ví dụ của Bình: "Giữ chi tiêu thấp hơn thu nhập trong 1 tháng tới", dự kiến khoảng 4 tuần.

### 4.7 Ngân sách & An toàn, Mục tiêu & Heo đất

<table><tr>
<td><img src="report05/30_plan_purchase.png" width="240"></td>
<td><img src="report05/31_plan_budget.png" width="240"></td>
<td><img src="report05/32_plan_scamguard.png" width="240"></td>
<td><img src="report05/60_goal.png" width="240"></td>
</tr><tr><td>Kế hoạch mua</td><td>Tối ưu ngân sách</td><td>Scam Guard</td><td>Heo đất: nạp 50.000đ (mức A)</td></tr></table>

- **Kế hoạch mua**: nhập món và giá rồi gọi `/api/plan`. Màn hình hiện bậc, hạn mức và so sánh trả thẳng, trả góp, tích lũy trước. Nút "Tạo heo đất tích lũy ngay" tạo hành động mức A.
- **Tối ưu ngân sách**:
  - ngân sách theo danh mục (thêm, sửa, xóa);
  - đánh giá khả năng tiết kiệm;
  - gợi ý chia thu nhập theo tỷ lệ 50/30/20;
  - đề xuất điều chỉnh và gợi ý cắt giảm, tính ở frontend (xem lỗi ở mục 5).
- **Scam Guard**: dán tin nhắn rồi gọi `/api/scam/check`. Kết quả gồm mức rủi ro, từng dấu hiệu và nguồn phát hiện ("Quy tắc").
- **Mục tiêu & Heo đất**:
  - tạo heo đất và nạp tiền là mức A, có nút "Hoàn tác (7s)" và thông báo "Nạp heo đất −50.000đ";
  - lịch nhắc có các tùy chọn một lần, hàng ngày, hàng tuần, hàng tháng.

### 4.8 Lịch sử giao dịch

<table><tr>
<td><img src="report05/70_transactions.png" width="240"></td>
<td><img src="report05/71_tx_add_form.png" width="240"></td>
<td><img src="report05/72_tx_saved.png" width="240"></td>
</tr><tr><td>Danh sách và bộ lọc</td><td>Form ghi thủ công</td><td>Gõ "trà sữa 35k", bấm Đọc rồi Lưu</td></tr></table>

- Có bộ lọc theo loại (thu nhập, hóa đơn, chi tiêu, chuyển khoản, heo đất), ô tìm kiếm, và nút sửa/xóa cho từng giao dịch.
- **Ghi bằng câu nói**: "trà sữa 35k" được hiểu thành chi 35.000đ, danh mục Ăn uống, tiền mặt (không trừ số dư ví). Phải bấm Lưu mới ghi, và chỉ là ghi chép, không chuyển tiền.
- **Quét hóa đơn** (`📷 Quét`): gửi ảnh lên `/api/receipt/scan`, cần session. Lượt này không chụp vì không có ảnh hóa đơn mẫu.

### 4.9 Thống kê, Đăng ký định kỳ, Tài khoản và các màn khác

<table><tr>
<td><img src="report05/80_analytics.png" width="200"></td>
<td><img src="report05/81_subscriptions.png" width="200"></td>
<td><img src="report05/84_profile.png" width="200"></td>
<td><img src="report05/82_more.png" width="200"></td>
<td><img src="report05/85_onboarding.png" width="200"></td>
</tr><tr><td>Thống kê</td><td>Đăng ký định kỳ</td><td>Tài khoản</td><td>Thêm</td><td>Onboarding</td></tr></table>

- **Thống kê**:
  - điểm sức khỏe tài chính 85/100, gồm 4 thành phần;
  - biểu đồ chi theo ngày, tháng hoặc năm;
  - dự báo chi tiêu cuối tháng;
  - so sánh 4 tháng gần nhất;
  - chi theo danh mục;
  - phát hiện khoản chi bất thường (ví dụ: Quán nướng 411.000đ, gấp 4,1 lần mức trung bình);
  - xuất CSV và in PDF.
- **Đăng ký định kỳ**:
  - tổng chi định kỳ mỗi tháng và mỗi năm;
  - cảnh báo gói sắp gia hạn;
  - tự phát hiện 9 khoản lặp lại từ lịch sử giao dịch;
  - quản lý gói: thanh toán, tạm dừng, hủy.
- **Tài khoản**: hồ sơ tài chính, đặt hoặc đổi PIN, đặt lại dữ liệu mô phỏng (`/api/session/reset`), đăng xuất.

## 5. Lỗi và điểm cần sửa

> Cập nhật 30/11: lỗi 1, 2, 3 đã sửa (xem mục 7). Lỗi 4, 5, 6 còn mở.

| # | Mức | Ở đâu | Vấn đề | Đề xuất | Người phụ trách |
|---|---|---|---|---|---|
| 1 | **Cao** ✅ | `web/lib/insights.ts` (`computeCategoryBreakdown`), tab Tối ưu ngân sách | Số "Tiết kiệm ~…/tháng" và "Đề xuất điều chỉnh" cộng dồn **toàn bộ lịch sử (~6 tháng)** nhưng ghi là "/tháng". Ví dụ "Ăn uống tiết kiệm ~2.760.000đ/tháng", trong khi An chi cả tháng chỉ 3,3 triệu. Giám khảo dễ thấy số vô lý. | Lọc giao dịch của tháng hiện tại, hoặc chia trung bình theo số tháng, trước khi tính. | Tài |
| 2 | **Cao** ✅ | `web/app/(app)/plan/page.tsx:354-369` | Trang Kế hoạch mua **tự xếp hạng lại ở frontend** ("Trả thẳng" luôn đứng đầu nếu đủ số dư). Chat thì đề xuất "Trả góp 3 kỳ" cho cùng món, theo `recommend()` ở backend. Hai màn hình mâu thuẫn, và sai nguyên tắc "kết luận do code backend quyết định". | Dùng phương án được đề xuất mà `/api/plan` trả về (hoặc dùng chung `recommend()`), frontend chỉ hiển thị. | Tài (Kiên hỗ trợ API) |
| 3 | Trung bình ✅ | `web/app/(app)/credit/page.tsx:173-199` | Chú thích "T0 (<600) · T1 (600–699) · T2 (≥700)" không đúng với cách tính bậc. Bậc được quyết định bằng cổng điều kiện và khả năng trễ hạn, không bằng điểm. An 554 điểm vẫn ở T1, nên giao diện tự mâu thuẫn. | Bỏ ngưỡng điểm, hoặc hiện các cổng điều kiện mà backend trả về. | Tài |
| 4 | Thấp | `web/app/(app)/chat/page.tsx` | Khi cuộc trò chuyện ngắn, ô nhập nằm giữa màn hình, bên dưới bỏ trống (ảnh 10 và 14). | Cho khung chat chiếm hết chiều cao (`flex-1` hoặc `min-h`) để ô nhập bám đáy. | Tài |
| 5 | Thấp | `backend/alune/ml/toolbox.py:127` | Chữ bị lặp: "Có thu nhập làm thêm **thêm** 1 tháng liên tiếp" (ảnh 22). | Sửa câu. | Tu |
| 6 | Thấp | `/piggy`, `/about` | Vẫn là trang "Đang phát triển". Hiện không có nút nào dẫn tới nên không ảnh hưởng demo. | Xóa trang, hoặc viết nội dung cho `/about` (model card, nguồn dữ liệu) vì giám khảo có thể hỏi. | Tài |

Không tìm thấy lỗi ở luồng tiền: mức A–D, PIN, hạn 5 phút, chặn lừa đảo, số dư và thông báo đều đúng. Cũng không có lỗi JavaScript trên trang nào.

## 6. Việc tiếp theo

1. ~~Sửa lỗi 1–3~~ (đã xong, mục 7). Lỗi 4–6 nhỏ, Tài và Tu xem khi rảnh.
2. Deploy với các biến: `APP_ENV=prod`, `ALLOWED_ORIGINS=https://<domain Vercel>`, `FORWARDED_ALLOW_IPS`, `LANGSMITH_TRACING=false`, và key LLM.
3. Chạy lại bộ ảnh này trên URL thật khi có key LLM, để có ảnh câu trả lời tự nhiên đưa vào slide.

## 7. Đã sửa lỗi 1–3 (nhánh `fix/kien/plan-budget-credit`)

| Lỗi | Sửa thế nào | File |
|---|---|---|
| 1. Số "/tháng" là tổng 6 tháng | Đề xuất điều chỉnh, gợi ý cắt giảm và phần "chi không thiết yếu" giờ chỉ tính giao dịch **của tháng hiện tại**, cùng kỳ với thu nhập tháng mà chúng được so sánh. | `web/lib/insights.ts` |
| 2. Kế hoạch mua và chat mâu thuẫn | Tách quy tắc chọn phương án của chat thành hàm `recommended_option()`. `/api/plan` trả thêm trường **tùy chọn** `recommended_option_id` tính bằng chính hàm đó. Trang Kế hoạch mua đưa phương án này lên đầu và gắn nhãn "Đề xuất tốt nhất", frontend không tự xếp hạng nữa. Thêm test: với cùng món hàng, `/api/plan` và chat phải chọn cùng một phương án. | `composer.py`, `routers/assistant.py`, `schemas.py`, `openapi.json`, `types.gen.ts`, `lib/api.ts`, `plan/page.tsx`, `test_api_session_actions.py` |
| 3. Ngưỡng điểm sai | Bỏ "600–699 / ≥700". Thước đo giờ hiện 3 bậc kèm hạn mức. Điều kiện lên và xuống bậc viết lại đúng quy tắc backend: T1 cần thu nhập ≥ 5/6 tháng, ≤ 1 tháng chi quá thu, ≤ 1 hóa đơn trễ, khả năng trả đúng hạn ≥ ~78%; T2 cần trả đúng hạn 3 kỳ trả góp đầu tiên. Ghi rõ điểm chỉ để tham khảo. | `web/app/(app)/credit/page.tsx` |

`schemas.py` có thêm 1 trường tùy chọn, nên client cũ vẫn chạy bình thường. `openapi.json` và `types.gen.ts` đã sinh lại.

Kiểm tra sau khi sửa: backend 490 test pass (thêm 2), `ruff` sạch; web `lint`, `typecheck`, `build` pass. Chụp lại trên app thật:

<table><tr>
<td><img src="report05/30b_plan_purchase_fixed.png" width="200"></td>
<td><img src="report05/31b_plan_budget_fixed.png" width="200"></td>
<td><img src="report05/33_plan_budget_chi_fixed.png" width="200"></td>
<td><img src="report05/20b_credit_fixed.png" width="200"></td>
<td><img src="report05/22b_credit_binh_fixed.png" width="200"></td>
</tr><tr>
<td>An, tai nghe 1,8 triệu: "Trả góp 3 kỳ" là đề xuất tốt nhất, khớp với chat</td>
<td>An tiết kiệm 22%: ngân sách "Đã tối ưu", không còn số ảo</td>
<td>Chi: Ăn uống 1.136.000đ → 950.000đ, tiết kiệm ~170.000đ/tháng</td>
<td>An: thước đo theo bậc, điều kiện đúng với backend</td>
<td>Bình: T0, điều kiện lên T1</td>
</tr></table>
