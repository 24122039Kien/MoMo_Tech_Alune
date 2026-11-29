# EDA: dữ liệu train model (28/11/2026)

> Làm sau lần chạy 1 (`run1_taiwan`, `run1_scam_classic`), để giải thích kết quả và sửa notebook trước lần chạy 2.
> Dữ liệu tải về thư mục tạm để phân tích rồi xóa, không đưa vào repo. Alfa (parquet) chưa làm EDA vì máy local bị Windows chặn thư viện đọc parquet; số liệu Alfa dưới đây lấy từ log SMOKE trên Kaggle.

## 1. SMS lừa đảo tiếng Việt (2.991 tin, CC BY 4.0)

### Phát hiện

| # | Phát hiện | Số liệu | Hệ quả |
|---|---|---|---|
| S1 | **Tin "bình thường" gần như toàn là tin của nhà mạng và ngân hàng** (khuyến mại data, OTP, thông báo) | Chỉ khoảng 11% tin bình thường có dạng chat cá nhân (≥ 3 từ như mình, bạn, nha, nhé) | Model chưa từng thấy tin chat bình thường → **báo nhầm 7/9 tin chat** trong bộ kịch bản Alune |
| S2 | **Có dấu hay không dấu là "đường tắt"** | 70% tin lừa đảo có dấu, chỉ 39% tin bình thường có dấu | Model học "không dấu = an toàn" → bỏ dấu làm recall tụt từ 0,87 xuống 0,67 |
| S3 | **Tiền tố nhà mạng là "đường tắt"** | `[TB]` có ở 19,7% tin bình thường, 0,1% tin lừa đảo; `[DATE]` 24,6% so với 1%; `(QC)` 8,4% so với 0,1% | Tin chat của Alune không có các tiền tố này → model mất tín hiệu quen thuộc |
| S4 | **Nhãn trùng với thời điểm thu thập** | Tháng 8/2026: 627 tin, 100% bình thường; tháng 5/2026: 90% lừa đảo | Hai lớp được thu ở hai đợt khác nhau → model có thể học "văn phong của đợt thu" thay vì nội dung |
| S5 | **Tin lừa đảo có nhiều chuỗi ký tự rác, cố tình viết méo** ("c0 g4i live sTre4m…") | Nhiều trong 15 tin mẫu | Model học "văn bản lạ = lừa đảo" → thử chèn dấu chấm lại làm recall *tăng* lên 0,99: **không phải bền vững thật** |
| S6 | **Trùng lặp** | 547 tin trùng hoàn toàn (không có tin nào bị gán 2 nhãn khác nhau); test có 101 tin gần trùng train | CV và test bị lạc quan nếu không lọc |
| S7 | Quảng cáo vay hợp lệ (ví dụ vay qua ứng dụng có giấy phép) được gán nhãn **bình thường** | Ví dụ trong mẫu | Nhãn 1 nghĩa là "lừa đảo hoặc spam", không phải "nhắc tới vay" |
| S8 | Từ đặc trưng | Bình thường: data, viettel, soan, km, tb, qc; Lừa đảo: stk, ctv, zalo, telegram, duyet, gap, rut, nop, vip | Từ lừa đảo hợp lý; từ bình thường toàn là văn phong nhà mạng |

### Đã sửa trong `scam_sms_classic` (lần chạy 2)

- Bỏ tin trùng trong train trước CV (S6).
- Xóa tiền tố nhà mạng `[TB] (QC) [DATE] [TIME]` trước khi train và khi chấm điểm (S3).
- Thêm model `_fold` bỏ dấu ngay trong vectorizer (`strip_accents`) để dấu không còn là tín hiệu (S2).
- Thêm model `_aug`: bản sao bỏ dấu + 52 tin kiểu chat (S1). Các tin này do AI viết và **phải khai báo trong README**.
- Đánh giá trên bộ kịch bản Alune và bộ kiểm tra độ bền, nhưng đọc kết quả "chèn dấu chấm" thận trọng (S5).

### Kết luận

Bộ SMS này **phù hợp để nhận diện tin lừa đảo kiểu SMS**, nhưng **không đủ để quyết định một tin chat là an toàn**: lớp "bình thường" không đại diện cho tin chat sinh viên nhận hằng ngày. Dù sửa thế nào, model học từ bộ này cũng chỉ nên là một tầng phụ (xem mục 4).

## 2. Taiwan (30.000 khách hàng, CC BY 4.0)

| # | Phát hiện | Số liệu | Hệ quả |
|---|---|---|---|
| T1 | Không thiếu dữ liệu, tỷ lệ vỡ nợ 22,1% | | Dữ liệu sạch, đủ lớn cho logistic và LightGBM |
| T2 | **Mã không có trong mô tả** | EDUCATION 0, 5, 6 (465 người); MARRIAGE 0 (54 người) | Gộp EDUCATION 0, 5, 6 vào nhóm 4 "khác" |
| T3 | **Mã trễ 1 tháng chỉ có ở tháng gần nhất** | PAY_1 = 1 chiếm 12,3%; PAY_2 đến PAY_6 gần như 0% | Lỗi mã hóa đã biết của bộ này: "số tháng trễ" bị lệch giữa các tháng. Ghi vào phần giới hạn |
| T4 | **Rủi ro tăng đơn điệu theo số tháng trễ** | 0 tháng: 11,7% → 6 tháng: 70,3% vỡ nợ | Ủng hộ monotonic constraints và scorecard |
| T5 | **Rủi ro giảm đơn điệu theo tỷ lệ trả hóa đơn** | Trả < 2%: 66,8% vỡ nợ; trả đủ: 14% | Như T4 |
| T6 | **Hai feature gần như trùng nhau** | `n_late_months` và `max_delay`: tương quan Spearman 0,98; `pay_ratio_mean` và `n_full_pay`: 0,85 | **Nguyên nhân hệ số scorecard bị ngược dấu ở lần 1** → bỏ `max_delay` khỏi bộ portable |
| T7 | Mức dùng hạn mức có quan hệ hình chữ U | Không dùng (≤ 0): 24,7% vỡ nợ; dùng 0–30%: 16,9%; > 100%: 30,1% | Không ép đơn điệu cho feature này |
| T8 | Đa số chỉ trả mức tối thiểu | Trung vị tỷ lệ trả 6,6% | Khác ví sinh viên (hóa đơn thường trả đủ): một độ lệch miền nữa |
| T9 | **Ít người trẻ** | Tuổi 21–79, chỉ 12,9% ≤ 25 | Người dùng mục tiêu của Alune ít có trong dữ liệu train |

## 3. Alfa (từ log SMOKE trên Kaggle)

- 2 file chứa **45.643 hồ sơ**, nên cả bộ khoảng **1,1 triệu hồ sơ**. Trang Hugging Face chỉ hiện một phần.
- Tỷ lệ vỡ nợ **2,72%**. Dữ liệu rất lệch, nên báo PR-AUC (ngẫu nhiên là 0,027).
- Trung vị **150 giao dịch** mỗi hồ sơ. Giờ 0–23, số ngày trước khi vay 1–359. Kiểm tra `app_id` khớp 100%.
- 4 sản phẩm vay: 17.624 / 17.701 / 6.692 / 3.626 hồ sơ.
- SMOKE: đủ feature AUC 0,733–0,738; portable 0,64–0,67. LightGBM chưa hơn logistic khi dữ liệu ít.
- Cần thêm: phân phối số tiền đã chuẩn hóa (để biết feature `amnt_cv` có nghĩa không), tỷ lệ vỡ nợ theo sản phẩm. Sẽ thêm ô EDA vào notebook Alfa.

## 4. Dữ liệu ít như vậy thì model có yếu không, khi LLM qua API đã rất mạnh?

> **Cập nhật 29/11:** đã đo. Thiết kế đang chạy trong app và số liệu nằm ở `SCAM_GUARD.md`; phần lập luận về lừa đảo dưới đây là dự đoán trước khi đo.

**Tín dụng: dùng model ML, không dùng LLM để chấm điểm.**
- Dữ liệu không hề ít: Taiwan 30 nghìn, Alfa khoảng 1,1 triệu hồ sơ.
- LLM không phù hợp để chấm điểm tín dụng:
  - Cùng một hồ sơ, mỗi lần hỏi có thể ra kết quả khác.
  - Không calibrate được xác suất.
  - Không giải thích được bằng con số.
  - Khó chứng minh công bằng.
- Model ML có AUC, calibration, SHAP và scorecard điểm: đúng những thứ ngành tín dụng và giám khảo đòi hỏi.
- **Điểm yếu thật là lệch miền**, không phải số lượng dữ liệu: Đài Loan và Nga so với sinh viên Việt Nam.

**Lừa đảo: LLM nên là tầng chính, model nhỏ là tầng phụ.**
- 2.400 tin SMS, toàn văn phong nhà mạng, là quá ít và quá lệch để quyết định một tin chat có an toàn hay không (mục 1).
- LLM đọc hiểu ngữ cảnh tiếng Việt và nhận ra kịch bản mới chưa từng thấy.
- Nhưng LLM tốn tiền, chậm hơn và có thể sập, nên vẫn cần các tầng khác:

| Tầng | Vai trò | Vì sao |
|---|---|---|
| 1. Luật | Chặn ngay các dấu hiệu chắc chắn (đòi phí trước khi giải ngân, đòi OTP, tài khoản bị báo cáo) | Precision cao, không tốn tiền, giải thích được, chạy cả khi LLM sập |
| 2. Model nhỏ (TF-IDF) | Lọc nhanh, chấm điểm "nghi ngờ" để quyết định có gọi LLM không; dự phòng khi LLM sập | Chưa tới 3 ms mỗi tin, chạy offline |
| 3. LLM | **Quyết định chính** cho tin chưa chắc chắn: loại lừa đảo, dấu hiệu trích nguyên văn | Hiểu ngữ cảnh, tổng quát hóa tốt |

**Phải đo, không đoán:** chạy LLM (qua gateway) trên **cùng các tập test**: test SMS đã bỏ tin trùng, bộ kịch bản Alune, bộ kiểm tra độ bền. So precision, recall, chi phí và độ trễ với model nhỏ. Bảng so sánh này là bằng chứng mạnh cho slide về việc chọn kiến trúc. Cần API key, nên chạy trên máy có key qua `backend/eval/`, không chạy trên Kaggle.
