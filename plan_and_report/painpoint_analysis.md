# PAIN POINT — Alune thật sự giải quyết nỗi đau nào?

> Viết ngày 25/11/2026 sau khi tra lại số liệu công khai (nguồn ở cuối file).
> Mục đích: kiểm tra lại phần "Vấn đề" của [plan.md](plan.md) mục 2 trước khi viết slide 1–2, vì slide **không sửa được sau khi nộp**.
> Đây là đề xuất. Cả nhóm đọc và chốt ở mục 7 trước khi cập nhật plan.md và implementation_plan.md.

---

## 0. Kết luận nhanh

1. **Nỗi đau có bằng chứng mạnh nhất là lừa đảo, không phải tín dụng.** CEO MoMo công bố tháng 5/2026: theo dữ liệu nội bộ năm 2025, **50% nạn nhân lừa đảo tài chính trên MoMo là sinh viên dưới 22 tuổi**, và 2/3 nạn nhân bị stress kéo dài. Đây là số liệu do chính đơn vị chấm thi đưa ra.
2. **Tiền đề "sinh viên không vay được vì không có CIC" (lấy từ docs HLBVN) không còn đúng trong bối cảnh MoMo.** Sinh viên trên MoMo đã mở được Ví Trả Sau với hạn mức đến 20 triệu, 0% lãi đến 45 ngày, **"không cần chứng minh thu nhập"**. Nỗi đau thật là **vay quá dễ mà không biết mình có trả nổi không**, chứ không phải "bị từ chối".
3. **MoMo đã có gần như mọi khối tính năng riêng lẻ** mà plan đang mô tả: Điểm Tin Cậy chấm bằng AI, Ví Trả Sau, nhãn màu AI cho tài khoản nhận tiền, chặn giao dịch bất thường, tự phân loại thu chi, Túi Thần Tài. Nếu pitch "chúng tôi chấm điểm tín dụng cho sinh viên bằng AI" thì giám khảo MoMo sẽ nói "bọn anh làm rồi".
4. **Khoảng trống thật nằm ở 3 chỗ MoMo chưa làm:**
   - **Giải thích:** Điểm Tin Cậy là hộp đen. Người dùng không biết vì sao hạn mức là X, cũng không biết phải làm gì để tăng.
   - **Quyết định trước khi tiêu:** không có công cụ nào trả lời "món này mình có kham nổi không, và có cách nào rẻ hơn không".
   - **Ngữ cảnh của lừa đảo:** CEO MoMo tự nhận nền tảng chỉ thấy **"phút thứ 89"** của một vụ lừa. Nhãn màu xét **tài khoản nhận**, không xét **lý do chuyển tiền** hay **tin nhắn người dùng vừa nhận**.
5. **Hai nửa của sản phẩm (tài chính + chống lừa đảo) nối với nhau bằng một khoảnh khắc chung:** lúc sinh viên **thiếu tiền hoặc muốn mua gấp**. Lúc đó họ vừa dễ vay bừa, vừa dễ bị dụ "việc nhẹ lương cao", "vay nhanh phí hồ sơ". Kẻ lừa đảo còn ép nạn nhân **vay rồi chuyển ngay**, và chính MoMo đang dùng "vừa vay đã chuyển ngay" làm tín hiệu chặn. Đây là câu trả lời cho câu hỏi "vì sao hai tính năng này nằm chung một sản phẩm".
6. **Đề xuất định vị lại:** Alune không phải "app chấm điểm tín dụng cho sinh viên" mà là **trợ lý ở khoảnh khắc ra quyết định về tiền**: trước khi vay, trước khi mua, trước khi chuyển. Nó nói "có / chưa / đừng", luôn chứng minh vì sao, và đưa lối thoát an toàn.
7. Câu này khớp nguyên văn triết lý CEO MoMo nêu ngày 14/05/2026: chuyển từ "chặn kẻ xấu" sang **"đồng hành bảo vệ người tốt khỏi việc mắc sai lầm"**, bằng "một câu hỏi đúng lúc, một khoảnh khắc dừng lại". Nên dùng làm hook của slide.

---

## 1. Câu hỏi gốc: ai đau, đau lúc nào?

**Người dùng:** sinh viên 18–23 tuổi, dùng ví điện tử hằng ngày, sống bằng trợ cấp gia đình cộng làm thêm. Thu nhập không đều, phần lớn chưa có quỹ dự phòng.

**Việc họ cần làm (job-to-be-done):** *"Khi mình cần hoặc muốn một khoản tiền lớn hơn số đang có, mình muốn biết nên làm gì cho an toàn, để không rơi vào nợ hoặc bị lừa."*

**Khoảnh khắc đau** (đây là chỗ sản phẩm phải xuất hiện, không phải ở màn hình chat trống):

| Khoảnh khắc | Ví dụ | Rủi ro nếu quyết định sai |
|---|---|---|
| Muốn mua món lớn | Laptop đầu năm học, điện thoại, tai nghe đợt sale 11.11 | Trả góp vượt sức, trễ hạn, bị ghi nhận trên CIC |
| Cuối tháng thiếu tiền | Tiền trọ tăng, ốm, mất việc làm thêm | Vay app online, tín dụng đen, vay bạn bè rồi mất quan hệ |
| Thấy cơ hội "kiếm tiền nhanh" | "Việc nhẹ lương cao", "làm nhiệm vụ nhận hoa hồng", "sàn đầu tư lãi 3%/ngày" | Mất tiền, có khi bị ép vay thêm để "gỡ" |
| Bị đe dọa hoặc dọa dẫm | "Công an" gọi báo dính đường dây ma túy, phải chuyển tiền "chứng minh vô tội" | Mất toàn bộ tiền, kéo theo tiền của gia đình ("bắt cóc online") |
| Có tiền nhàn rỗi | Nhận học bổng, lương tháng hè | Để không trong ví, hoặc bỏ vào "kênh đầu tư" lừa đảo |

---

## 2. Bằng chứng: mình biết gì, chắc tới đâu

Mức tin cậy: **A** = tổ chức có tên tự công bố, đã đọc trang gốc · **B** = báo chí dẫn lại, chưa thấy bản gốc · **C** = khảo sát nhỏ, mẫu thuận tiện, hoặc chỉ là ca cá nhân.

| # | Số liệu | Nguồn | Tin cậy | Dùng cho slide? |
|---|---|---|---|---|
| E1 | 50% nạn nhân lừa đảo tài chính trên MoMo là sinh viên dưới 22 tuổi (dữ liệu nội bộ năm 2025) | CEO MoMo Nguyễn Mạnh Tường tại Digital Trust in Finance 2026, Tiền Phong 12/05/2026. Báo tường thuật lại, không phải trích nguyên văn | A− | **Có**, ghi rõ "theo MoMo công bố 05/2026" |
| E2 | 2/3 nạn nhân lừa đảo bị stress kéo dài, gần một nửa bị ảnh hưởng sức khỏe tâm thần | Cùng bài E1 | A− | Có, nếu cần nhấn mạnh tác động |
| E3 | Năm 2025 người Việt mất hơn 8.000 tỷ đồng vì lừa đảo trực tuyến | Thông cáo MoMo 14/05/2026, dẫn Bộ Công an | A− (gốc là Bộ Công an, đọc qua MoMo) | Có |
| E4 | MoMo cảnh báo gần 29.000 giao dịch bất thường mỗi ngày; hơn 10.000 người dùng được cảnh báo chủ động mỗi ngày; 99,5% người nhận cảnh báo dừng lại suy nghĩ | Thông cáo MoMo 14/05/2026, Bản tin An toàn Bảo mật Q2/2026 | A (tự công bố) | Có, để cho thấy **cảnh báo đúng lúc thì hiệu quả** |
| E5 | MoMo thừa nhận nền tảng chỉ thấy "phút thứ 89" của hành trình lừa đảo; công nghệ của một nền tảng đơn lẻ là chưa đủ | Thông cáo MoMo 14/05/2026 | A | **Có**, đây là khoảng trống Alune lấp |
| E6 | "Bắt cóc online": khoảng 50 vụ ghi nhận từ giữa 2024 đến 08/2025, 90% nạn nhân là nữ, 100% thuộc nhóm 18–22 tuổi; có vụ mất hơn 800 triệu | Con số 50 vụ / 100% tuổi 18–22: dữ liệu sơ bộ Bộ Công an, **mới thấy qua kết quả tìm kiếm, chưa xác định bài gốc**. Vụ hơn 800 triệu: Tuổi Trẻ 07/2025 | B− | Chỉ dùng sau khi mở được bài gốc |
| E7 | Ví Trả Sau: hạn mức 1–20 triệu, 0% lãi đến 45 ngày, "không cần chứng minh thu nhập", phí dịch vụ 30.000đ/tháng; xét hạn mức theo Điểm Tin Cậy | Trang momo.vn (blog, Student Pass 10/2024–06/2025, trang sinh viên) | A | Có, để định vị (không chê sản phẩm MoMo) |
| E8 | Điểm Tin Cậy MoMo được AI tính từ "hàng vạn yếu tố", cập nhật ngày 3 hằng tháng; trang công khai chỉ liệt kê hành vi chung, không có giải thích cho từng người | Blog MoMo về nâng hạn mức Ví Trả Sau | A | Có |
| E9 | Trễ hạn dưới 10 ngày vẫn bị ghi nhận trên CIC; 10–90 ngày là nợ nhóm 2; trên 90 ngày là nợ xấu; nhóm 3 trở lên thường bị từ chối tự động | Blog VIB, Home Credit, MoMo | B (blog doanh nghiệp, cần đối chiếu thông tư NHNN) | Có, nếu đã kiểm thông tư |
| E10 | Gần 60% người trẻ có ít nhất một khoản nợ tiêu dùng, 25% thường quên hoặc trả chậm | "Báo cáo Tài chính Tiêu dùng 2025 của VNPAY", chỉ thấy qua 24hmoney | B− | **Chưa**, phải tìm bản gốc |
| E11 | Hơn 60% người 18–30 từng dùng ít nhất một hình thức vay tiêu dùng số | VietnamFinance 30/08/2026, không nêu nguồn khảo sát | C | Không |
| E12 | Khoảng 90% sinh viên biết BNPL, 74% trong số đó đã hoặc đang dùng (khảo sát gần 200 sinh viên) | VietnamFinance, khảo sát online | C | Không, chỉ dùng để thiết kế câu hỏi kiểm chứng |
| E13 | Sinh viên chi khoảng 6,4 triệu/tháng (không gồm học phí); 80% chi dưới 5 triệu/tháng; tiền trọ tăng 5–20% cuối 2025 | Q&Me, Cốc Cốc (qua báo), Nhân Dân | B | Dùng để **hiệu chỉnh persona**, không đưa lên slide |
| E14 | Hiểu biết tài chính của Việt Nam thấp hơn đáng kể so với trung bình 30 nền kinh tế OECD/INFE | Nghiên cứu học thuật trên hơn 1.000 người trẻ, mới thấy qua kết quả tìm kiếm, **chưa xác định đúng bài** | B− | Chỉ dùng sau khi mở được bài gốc |

**Điều chưa tìm được:** chưa có số liệu chính thức về tỷ lệ nợ xấu riêng của sinh viên, hay tỷ lệ sinh viên trễ hạn Ví Trả Sau. Vì vậy **nhánh tín dụng phải dựa vào kiểm chứng của chính nhóm** (mục 6), không dựa vào số liệu có sẵn.

---

## 3. Các pain point, phân tích từng cái

Thang điểm: **Tần suất** (bao nhiêu sinh viên gặp) và **Nghiêm trọng** (hậu quả nếu xảy ra), mỗi thứ 1–5. **Bằng chứng** theo mục 2.

### P1. Bị lừa đảo ở lúc dễ tổn thương nhất — Tần suất 3 · Nghiêm trọng 5 · Bằng chứng mạnh (E1–E6)

**Mô tả.** Sinh viên là nhóm nạn nhân lớn nhất trên chính nền tảng MoMo. Các kịch bản nhắm riêng vào sinh viên:

| Kịch bản | Cách hoạt động | Tín hiệu nhận ra được trong ví |
|---|---|---|
| Giả danh công an, "bắt cóc online" | Gọi báo dính đường dây ma túy hoặc rửa tiền; bắt cô lập, thuê khách sạn; buộc chuyển tiền "chứng minh vô tội" hoặc dàn cảnh bị bắt cóc để gia đình chuyển tiền chuộc | Chuyển số tiền lớn bất thường, người nhận lần đầu, nội dung chuyển kiểu "tam giu", giờ lạ, rút sạch số dư |
| Việc nhẹ lương cao, làm nhiệm vụ online | Cho lãi nhỏ vài lần đầu, sau đó yêu cầu nạp số tiền lớn hơn để "rút hoa hồng" | Chuỗi nạp tăng dần cho cùng một người nhận, nhận tiền nhỏ rồi chuyển tiền lớn |
| Sàn đầu tư giả, lừa tình cảm | Dẫn vào nhóm Telegram hoặc Zalo, giả chuyên gia hoặc người yêu, rủ đầu tư "xây tương lai chung" | Chuyển định kỳ tăng dần; người dùng hỏi trợ lý về "lãi 3%/ngày" |
| Vay online "phí hồ sơ", "phí giải ngân" | Đòi phí trước khi giải ngân, giục gấp | Chuyển khoản nhỏ cho tài khoản cá nhân, nội dung chứa "phí", trong lúc đang thiếu tiền |
| Học bổng giả, giả danh trường | Thông báo trúng học bổng, yêu cầu nộp phí hồ sơ hoặc thu thập dữ liệu | Nội dung "phí học bổng", người nhận không phải tài khoản của trường |
| Ép vay rồi chuyển | Kẻ lừa bảo nạn nhân mở Ví Trả Sau hoặc vay nhanh để "nạp tiếp" | **Vay xong chuyển ngay**, tín hiệu MoMo đã dùng |

**Nguyên nhân gốc.**
- Thiếu tiền cộng áp lực thời gian: kẻ lừa luôn tạo cảm giác gấp.
- Thiếu kinh nghiệm với cơ quan chức năng: không biết công an không bao giờ làm việc qua điện thoại hay yêu cầu chuyển tiền.
- Cô lập: kịch bản "bắt cóc online" cấm nạn nhân nói với ai.
- Thiên kiến "nỗ lực sửa sai": đã mất một ít thì dồn thêm để gỡ.

**Giải pháp hiện có và khoảng trống.**
- MoMo có nhãn màu cho tài khoản nhận (dựa trên phản ánh của cộng đồng, dữ liệu cơ quan nhà nước, hệ thống phát hiện rủi ro) và chặn giao dịch bất thường. Phần này rất mạnh ở **tài khoản đã bị báo cáo**.
- Khoảng trống:
  1. **Tài khoản mới** chưa bị ai báo cáo thì nhãn chưa đỏ.
  2. **Lý do chuyển tiền** không được hỏi. Nạn nhân "bắt cóc online" chuyển cho một tài khoản sạch nhưng với lý do rất bất thường.
  3. **Tin nhắn dẫn dắt** (Zalo, Telegram, SMS) nằm ngoài ví, ở "phút 1 đến 88".
  4. Cảnh báo dạng **nhãn màu**, không phải hội thoại. Người đang bị dẫn dắt cần một câu hỏi đúng lúc, không chỉ một màu.

**Alune làm gì.**
- Khi chuyển tiền có dấu hiệu bất thường, trợ lý **hỏi lý do** bằng 1–2 câu (chọn nhanh: "trả tiền hàng", "nộp phí", "cơ quan chức năng yêu cầu", "đầu tư"...). Lý do thuộc nhóm rủi ro thì giải thích kịch bản lừa tương ứng.
- Người dùng **dán tin nhắn** họ nhận được để trợ lý phân tích, có trích nguyên văn đoạn đáng ngờ làm bằng chứng.
- Sau khi chặn, **đưa lối thoát hợp pháp**: nếu thiếu tiền thật thì xem kế hoạch tiết kiệm, hạn mức hợp pháp hoặc quỹ hỗ trợ sinh viên của trường. Đây là phần nối với P2.
- Định vị: **bổ sung** cho nhãn màu của MoMo (lớp ngữ cảnh), không thay thế.

**Giả định cần kiểm chứng:** sinh viên có chịu trả lời một câu hỏi lý do trước khi chuyển không, hay thấy phiền? Đo bằng khảo sát và test UX (mục 6).

---

### P2. Vay quá dễ, không biết mình có trả nổi không — Tần suất 4 · Nghiêm trọng 3 · Bằng chứng trung bình (E7, E9; E10–E12 yếu)

**Mô tả.** Sản phẩm trả sau dành cho sinh viên quảng bá "0% lãi", "không cần chứng minh thu nhập", "tín dụng đầu đời dễ dàng". Hạn mức có thể lớn hơn nhiều so với thu nhập thật của sinh viên. Chuyên gia (Học viện Ngân hàng) nhận định người trẻ hay **nhầm hạn mức tín dụng với thu nhập**, và tin rằng "tương lai sẽ có tiền để trả".

**Hậu quả hay bị bỏ qua.**
- Trễ hạn vài ngày đã bị ghi nhận trên CIC; trễ trên 10 ngày thành nợ nhóm 2.
- Lịch sử này đi theo sinh viên tới lúc ra trường: mở thẻ tín dụng, vay mua xe, vay mua nhà.
- Phí dịch vụ hằng tháng và phí trễ hạn biến "0% lãi" thành chi phí thật.
- Không có quỹ dự phòng: chỉ cần một tháng mất việc làm thêm là trễ hạn.

**Nguyên nhân gốc.** Quyết định được đưa ra ở lúc hưng phấn (sale, món đồ mơ ước), với thông tin chỉ là "hạn mức còn X", không phải "sau khi trả góp, tháng tệ nhất bạn còn bao nhiêu".

**Giải pháp hiện có và khoảng trống.** Trang Ví Trả Sau chỉ khuyên chung "cân nhắc kỹ khả năng tài chính". Không có công cụ tính khả năng chi trả theo dòng tiền thật của người dùng, không gợi ý tiết kiệm trước, không gợi ý lối rẻ hơn.

**Alune làm gì.**
- **Kiểm tra khả năng chi trả theo tháng thu nhập thấp nhất** (không phải trung bình), có bằng chứng từ giao dịch.
- So sánh phương án: trả thẳng / tiết kiệm trước (SNPL) / trả góp / hoãn / lối rẻ hơn. Mọi số do code tính.
- Dám nói **"chưa nên vay"** và đưa con đường cụ thể.

**Điểm nhạy cảm khi pitch trước giám khảo MoMo.** Ví Trả Sau là sản phẩm có doanh thu của MoMo và đối tác, còn Alune lại khuyên "đừng vay". Cách trả lời:
- Vay có trách nhiệm làm **giảm nợ xấu** cho đối tác cho vay và giữ khách lâu dài (sinh viên hôm nay là người đi làm ngày mai).
- Khớp triết lý "bảo vệ người tốt khỏi việc mắc sai lầm" mà CEO MoMo nêu.
- Alune không chặn vay. Nó cho người dùng **quyết định có thông tin**, và khi người dùng đủ sức thì nói "có".

---

### P3. Hạn mức và điểm là hộp đen — Tần suất 3 · Nghiêm trọng 2 · Bằng chứng trung bình (E8)

**Mô tả.** Điểm Tin Cậy quyết định hạn mức, nhưng người dùng chỉ thấy danh sách hành vi chung chung. Khi bị từ chối hoặc hạn mức thấp, lý do được nêu là "tài khoản mới ít giao dịch", "hệ thống chưa đủ dữ liệu, thử lại sau".

**Vì sao đau.** Người dùng không biết mình đang ở đâu, cần làm gì, trong bao lâu. Một số sẽ "cày giao dịch" vô ích, một số chuyển sang app vay ngoài.

**Alune làm gì.** Giải thích bằng SHAP + bằng chứng bấm được, và **what-if có lộ trình** ("trả đúng hạn hóa đơn thêm 2 tháng và giữ số dư trên 500k thì đủ bậc T1").

**Lưu ý trung thực.** Mình không có Điểm Tin Cậy thật của MoMo. Trong slide nên viết: *"Alune minh họa lớp giải thích bằng model riêng. Khi tích hợp thật, lớp này đặt lên trên hệ thống chấm điểm sẵn có."* Như vậy model của mình là **phương tiện để chứng minh lớp giải thích**, không phải đối thủ của Điểm Tin Cậy.

---

### P4. Thu nhập bấp bênh, không có quỹ dự phòng — Tần suất 5 · Nghiêm trọng 3 · Bằng chứng trung bình (E13)

**Mô tả.** Trợ cấp gia đình khoảng 3 triệu/tháng cộng làm thêm không đều. Tiền trọ tăng 5–20%. Tân sinh viên tiêu hết tiền trước cuối tháng. Đây là **nguyên nhân nền** của P1 và P2.

**Alune làm gì.** Kế hoạch tiết kiệm theo tuần, làm tròn tiền lẻ, quỹ dự phòng trước rồi mới tiết kiệm có kỳ hạn, cảnh báo "tháng này tiêu nhanh hơn thường lệ".

**Không nên đẩy quá mạnh.** Đây là mảng MoMo đã có (phân loại thu chi, Túi Thần Tài, quỹ nhóm). Chỉ làm phần nối với P1–P2: quỹ dự phòng là thứ giúp sinh viên **không phải vay vội và không bị dụ** khi thiếu tiền.

---

### P5. Thiếu kiến thức tài chính — Tần suất 5 · Nghiêm trọng 2 · Bằng chứng trung bình (E14)

Có thật, nhưng **giáo dục tách rời không hiệu quả**: không ai đọc bài "10 mẹo tiết kiệm" khi đang cần tiền. Alune dạy **đúng lúc**: giải thích "nợ nhóm 2 là gì" khi người dùng định trả góp, giải thích "công an không làm việc qua điện thoại" khi họ định chuyển tiền "chứng minh vô tội". Danh mục sách (answer.md mục 8) chỉ là phần phụ.

---

### P6. Không tin lời khuyên của AI — Tần suất ? · Nghiêm trọng ? · **Chưa có bằng chứng từ người dùng**

Plan hiện xem đây là một vấn đề của người dùng ("chatbot tài chính nói chung chung, có khi bịa số"). Thực ra đây là **giả định của nhóm**, chưa có khảo sát nào. Nó vẫn quan trọng, nhưng với **giám khảo kỹ thuật** hơn là với sinh viên: BGK sẽ hỏi "làm sao biết AI không bịa". Nên:
- Không đặt "AI không đáng tin" làm pain point số 1 của người dùng trên slide.
- Đặt "proof + verifier" là **cách Alune làm cho lời khuyên an toàn**, tức là thuộc phần giải pháp và kỹ thuật.
- Đưa 1 câu vào khảo sát (mục 6) để có số liệu riêng.

---

### Nỗi đau của các bên liên quan khác (cho tiêu chí "tiềm năng tác động")

| Bên | Nỗi đau | Alune giúp gì |
|---|---|---|
| Gia đình | Là nơi mất tiền thật trong "bắt cóc online"; không biết con đang nợ | Chặn từ phía sinh viên trước khi kịch bản lan sang gia đình |
| Ví điện tử, đối tác cho vay | Nợ xấu của khách trẻ; chi phí xử lý lừa đảo và uy tín; chỉ thấy "phút 89" | Ít vay vượt sức hơn, thêm tín hiệu ngữ cảnh cho hệ thống chống lừa đảo |
| Nhà trường | Sinh viên bị giả danh trường để lừa học bổng; bỏ học vì nợ | Nhận diện kịch bản học bổng giả, chỉ về quỹ hỗ trợ chính thức |
| Cơ quan quản lý | Thiệt hại hơn 8.000 tỷ/năm vì lừa đảo trực tuyến | Một lớp phòng ngừa đặt ngay tại điểm chuyển tiền |

---

## 4. Chuỗi nhân quả: vì sao tài chính và chống lừa đảo nằm chung một sản phẩm

```
Thu nhập bấp bênh + không có quỹ dự phòng (P4) + thiếu kiến thức (P5)
                              │
                              ▼
          KHOẢNH KHẮC THIẾU TIỀN hoặc MUỐN MUA GẤP   ◀── Alune xuất hiện ở đây
                 │                            │
                 ▼                            ▼
   Vay dễ, không tính sức trả (P2)    Tìm tiền nhanh: việc nhẹ lương cao,
   Không hiểu hạn mức (P3)            vay app phí hồ sơ, sàn đầu tư (P1)
                 │                            │
                 ▼                            ▼
   Trễ hạn → ghi nhận CIC →          Mất tiền → bị ép vay thêm để "gỡ"
   càng thiếu tiền                    → càng thiếu tiền
                 └──────────────┬─────────────┘
                                ▼
                 Vòng lặp nợ + lừa đảo, stress kéo dài (E2)
```

**Thông điệp cho slide 2:** *"Sinh viên không đau vì thiếu app tài chính. Họ đau ở một khoảnh khắc: lúc thiếu tiền và phải quyết định nhanh. Đúng lúc đó, vay bừa và bị lừa là hai cái bẫy cạnh nhau."*

---

## 5. So với những gì MoMo đã có

| Năng lực | MoMo đã có | Khoảng trống | Alune |
|---|---|---|---|
| Chấm điểm hành vi | Điểm Tin Cậy (AI, "hàng vạn yếu tố") | Không giải thích cho từng người, không có lộ trình | Lớp **giải thích + what-if**, có bằng chứng |
| Tín dụng cho sinh viên | Ví Trả Sau đến 20 triệu, 0% đến 45 ngày, Student Pass | Không kiểm tra khả năng chi trả trước khi dùng | **Kiểm tra theo tháng tệ nhất**, so sánh phương án, dám nói "chưa" |
| Cảnh báo người nhận | Nhãn màu AI xanh/vàng/đỏ, tạm chặn khi đỏ | Dựa trên tài khoản; không xét lý do chuyển hay tin nhắn | **Hỏi lý do + đọc tin nhắn**, giải thích kịch bản |
| Chặn bất thường | Ví dụ "vừa vay đã chuyển ngay", "chuyển nhanh số tiền lớn" | Tạm dừng nhưng không đối thoại | Đối thoại giải thích + lối thoát hợp pháp |
| Quản lý chi tiêu | Tự phân loại thu chi, quỹ nhóm | Không gắn với quyết định mua hoặc vay | Dùng dữ liệu chi tiêu làm **bằng chứng** cho quyết định |
| Tiết kiệm | Túi Thần Tài (lên đến 4%/năm) | Không gắn với mục tiêu mua cụ thể | Heo đất theo mục tiêu (SNPL) |
| Giáo dục | Cẩm nang An toàn bảo mật, blog | Tách rời khỏi lúc ra quyết định | Dạy đúng lúc, trong luồng |

**Kết luận:** giá trị của Alune **không nằm ở từng khối** (MoMo có hết rồi), mà ở **lớp trợ lý nối các khối lại tại khoảnh khắc ra quyết định**, với bằng chứng kiểm chứng được. Đây cũng là câu trả lời cho tiêu chí "Sáng tạo: khác các giải pháp hiện có".

---

## 6. Giả định chưa kiểm chứng và cách kiểm chứng trong 2–3 ngày

Gộp vào Google Form thu câu hỏi eval (answer.md mục 3, Tài phụ trách), gửi **ngay 25–26/11**, mục tiêu ≥ 50 sinh viên ngoài nhóm. Thêm các câu sau:

| # | Câu hỏi | Kiểm chứng giả định |
|---|---|---|
| Q1 | Trong 6 tháng qua, bạn đã dùng trả góp hoặc trả sau (ví, sàn TMĐT, thẻ) chưa? | P2 có phổ biến không |
| Q2 | Có lần nào bạn trả trễ hoặc suýt trễ không? Vì sao? | P2, P4 |
| Q3 | Bạn có biết trễ hạn vài ngày có thể bị ghi nhận trên CIC không? | P2, P5 |
| Q4 | Bạn có quỹ dự phòng đủ sống 1 tháng không? | P4 |
| Q5 | Bạn hoặc bạn bè từng nhận tin nhắn hoặc cuộc gọi lừa đảo nào? Loại nào? (chọn nhiều) | Thứ tự ưu tiên kịch bản P1 |
| Q6 | Bạn hoặc người quen từng mất tiền vì lừa đảo chưa? Khoảng bao nhiêu? | Mức nghiêm trọng P1 |
| Q7 | Nếu trước khi chuyển tiền cho người lạ, ứng dụng hỏi 1 câu "bạn chuyển để làm gì?", bạn thấy: hữu ích / bình thường / phiền | Rủi ro UX của giải pháp P1 |
| Q8 | Bạn có tin một lời khuyên tài chính từ AI không? Điều gì làm bạn tin hơn? | P6 |
| Q9 | Lần gần nhất bạn muốn mua một món trên 2 triệu, bạn quyết định thế nào? | P2, cách người dùng ra quyết định thật |
| Q10 | (tự do) Điều gì về tiền bạc làm bạn lo nhất? | Tìm pain point nhóm chưa nghĩ ra |

**Ngưỡng ra quyết định:**
- Nếu Q7 có hơn 30% chọn "phiền" thì chỉ hỏi lý do khi rủi ro ở mức trung bình trở lên, không hỏi mọi lần.
- Nếu Q1 dưới 30% thì giảm nặng phần trả góp trong demo, tăng phần lừa đảo và tiết kiệm.
- Kết quả khảo sát (cỡ mẫu, cách lấy mẫu) **được ghi rõ trên slide** như số liệu của nhóm. Đây là bằng chứng mà các đội khác thường không có.

Thêm 3–5 **phỏng vấn 15 phút** với sinh viên từng bị lừa hoặc từng trễ hạn, để lấy 1 câu chuyện thật (ẩn danh, có đồng ý) làm hook slide 1.

---

## 7. Đề xuất thay đổi cần nhóm chốt

| # | Thay đổi | Ảnh hưởng | Ai |
|---|---|---|---|
| D1 | Bỏ luận điểm "sinh viên bị hệ thống trả N/A, không vay được" khỏi slide 2. Thay bằng "vay quá dễ, không biết sức mình" + "khoảnh khắc thiếu tiền" | plan.md mục 2.2 và 8.1 | Tài (slide), Kiên (sửa plan) |
| D2 | Định vị lại: **"trợ lý ở khoảnh khắc ra quyết định về tiền"**, bổ sung cho hệ thống sẵn có, không phải "app chấm điểm tín dụng" | Slide 3, README, câu chuyện một dòng | Cả nhóm |
| D3 | Credit Readiness giữ nguyên về kỹ thuật, nhưng trình bày là **lớp giải thích + lộ trình** | Slide 6, trang model card | Tu |
| D4 | Scam Guard: bộ dữ liệu và eval **phủ 6 kịch bản ở P1**, không chỉ "phí hồ sơ vay". Thêm tín hiệu "vay xong chuyển ngay" và **câu hỏi lý do chuyển tiền** | TU-xx (dataset scam), KI-xx (Scam Guard), TA-xx (màn chuyển tiền) | Tu, Kiên, Tài |
| D5 | Persona Chi: đổi sang kịch bản **giả danh công an, "chuyển tiền chứng minh vô tội"** (thiệt hại lớn nhất, nhắm thẳng vào nhóm 18–22 tuổi theo E6). Kịch bản "phí hồ sơ vay" chuyển xuống bộ eval | plan.md mục 3.2, kịch bản video | Tài, Kiên |
| D6 | Hook slide 1 dùng số liệu E1 (50% nạn nhân là sinh viên dưới 22) và câu triết lý của CEO MoMo, ghi nguồn và ngày | Slide 1 | Tài |
| D7 | Thêm 10 câu khảo sát mục 6 vào Google Form, gửi trước tối 26/11 | answer.md mục 3 | Tài |
| D8 | Không đưa số liệu mức B−/C (E10–E12) lên slide khi chưa có bản gốc | Slide | Cả nhóm |

**Điều không đổi:** kiến trúc, stack, proof + verifier, MUST/SHOULD ở answer.md mục 12, mốc feature freeze 30/11.

**Rủi ro của việc định vị lại:** pitch quá gần sản phẩm hiện có của MoMo có thể bị xem là "làm lại cái đã có". Cách tránh: luôn nói rõ **phần MoMo đã có** và **phần Alune thêm vào** (bảng mục 5), và chứng minh phần thêm vào bằng số đo (grounding rate, scam recall theo từng kịch bản, kết quả khảo sát).

---

## Nguồn đã tra (25/11/2026)

**Lừa đảo**
- [Tiền Phong 12/05/2026 — 50% nạn nhân của lừa đảo tài chính là sinh viên dưới 22 tuổi](https://tienphong.vn/50-nan-nhan-cua-lua-dao-tai-chinh-la-sinh-vien-duoi-22-tuoi-post1842753.tpo)
- [MoMo 14/05/2026 — Bảo vệ người tốt khỏi việc mắc sai lầm](https://www.momo.vn/tin-tuc/thong-cao-bao-chi/cach-lam-khac-biet-de-bao-ve-nguoi-dung-so-tu-8721)
- [MoMo — Bản tin An toàn Bảo mật số 1, Q2/2026](https://www.momo.vn/an-toan-bao-mat/ban-tin-so-1)
- [MoMo — Receiver Label, nhãn màu trước khi chuyển tiền](https://www.momo.vn/blog/nhan-nguoi-nhan-c198dt2858)
- [MoMo — Cảnh báo tài khoản nhận tiền với AI](https://www.momo.vn/tin-tuc/thong-bao/an-tam-giao-dich-voi-2-tinh-nang-an-toan-bao-mat-7646)
- [Tuổi Trẻ 07/2025 — Liên tiếp sinh viên TP.HCM sập bẫy "bắt cóc online"](https://tuoitre.vn/lien-tiep-sinh-vien-o-tp-hcm-sap-bay-lua-bat-coc-online-20250710135256198.htm)
- [Tuổi Trẻ 08/2025 — Cách nào ngăn "bắt cóc online" học sinh, sinh viên](https://tuoitre.vn/cach-nao-ngan-bat-coc-online-hoc-sinh-sinh-vien-20250810234540125.htm)
- [Nhân Dân — Những giấc mơ bị đánh cắp (học bổng giả)](https://nhandan.vn/ocop/nhung-giac-mo-bi-danh-cap-post920522.html)
- [CafeF — Giăng bẫy học bổng để lừa tiền](https://cafef.vn/giang-bay-hoc-bong-de-lua-tien-thu-thap-du-lieu-ca-nhan-188260912101908292.chn)
- [Cẩm nang chung tay phòng chống lừa đảo online (ĐH Cần Thơ)](https://ssc.ctu.edu.vn/images/upload/2025hd/Cm_nang_Chung_tay_phng_chng_la_o_Online.pdf)
- [Tiền Phong — Sinh viên lỡ vay app tín dụng đen cần làm gì](https://tienphong.vn/sinh-vien-lo-vay-tien-qua-app-tin-dung-den-can-lam-gi-de-thoat-bay-post1884486.tpo)

**Tín dụng và sản phẩm MoMo**
- [MoMo — Điều kiện mở Ví Trả Sau](https://www.momo.vn/blog/dieu-kien-mo-vi-tra-sau-la-gi-c116dt2575)
- [MoMo — Cách nâng hạn mức Ví Trả Sau (Điểm Tin Cậy)](https://www.momo.vn/blog/cach-nang-han-muc-vi-tra-sau-momo-c116dt1868)
- [MoMo — Student Pass (chương trình 10/2024–06/2025)](https://www.momo.vn/tin-tuc/khuyen-mai/dac-quyen-momo-student-pass-mien-phi-3-thang-phi-6752)
- [MoMo — Trang sinh viên](https://momo.vn/sinh-vien)
- [VIB — Nợ xấu là gì](https://www.vib.com.vn/vn/cam-nang/ngan-hang-so/tien-ich-va-trai-nghiem/no-xau-la-gi) · [Home Credit — Nợ quá hạn](https://www.homecredit.vn/blog/no-qua-han-la-gi-clx)
- [VietnamFinance 30/08/2026 — Sinh viên và bẫy tín dụng số](https://vietnamfinance.vn/sinh-vien-va-bay-tin-dung-so-khoang-trong-kien-thuc-truoc-nguong-cua-cuoc-doi-d148956.html)
- [24hmoney — Mua trước trả sau: khi tiện ích thành rủi ro (dẫn VNPAY)](https://24hmoney.vn/news/mua-truoc-tra-sau-khi-tien-ich-tro-thanh-rui-ro-c4a2681534.html)

**Chi tiêu và hiểu biết tài chính**
- [Tiền Phong 11/10/2026 — Không có quỹ dự phòng, người trẻ tiêu gì mà "cháy túi"](https://tienphong.vn/post-1883913.html)
- [Nhân Dân — Giữ nhịp sống trong vòng xoáy chi phí](https://nhandan.vn/giu-nhip-song-trong-vong-xoay-chi-phi-post956875.html)
- [VnExpress — Tân sinh viên sốc chi tiêu](https://vnexpress.net/tan-sinh-vien-soc-chi-tieu-4523423.html)
- [Brands Vietnam — Cốc Cốc: Giải mã sinh viên](https://www.brandsvietnam.com/congdong/topic/coc-coc-giai-ma-sinh-vien-the-he-cua-lan-song-tieu-dung-moi)
- [MDPI Sustainability 15(20):14854](https://mdpi.com/2071-1050/15/20/14854) (một trong các kết quả tìm kiếm về hiểu biết tài chính ở Việt Nam; chưa xác nhận đây là nghiên cứu nguồn của E14)

**Cần làm thêm trước khi đưa lên slide:** tìm bản gốc báo cáo VNPAY 2025 (E10); đối chiếu thông tư NHNN về phân loại nợ và thời gian lưu CIC (E9); mở bài gốc số liệu "bắt cóc online" của Bộ Công an (E6).
