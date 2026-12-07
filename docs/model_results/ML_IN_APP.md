# Model nào chạy trong app, và vì sao (29/11/2026)

Bật bằng `ML_IMPL=real`. Code ở `backend/alune/ml/toolbox.py` và `backend/alune/ml/scoring/credit.py`.

## Chấm điểm tín dụng

| Bước | Ai quyết định | Nội dung |
|---|---|---|
| Feature | Code | 6 feature hành vi (`ml/features/core.py`) và 7 feature trả hóa đơn, mỗi feature kèm giao dịch làm ra nó |
| Xác suất trễ hạn | Model Taiwan `lgbm_portable` (5 fold, monotone, isotonic) | Chỉ dùng lịch sử trả hóa đơn |
| Điểm | Scorecard Taiwan (WoE) | `scorecard_points` |
| Bậc | Luật (`credit.py`) | T1 khi đủ 3 điều kiện cho vay có trách nhiệm **và** xác suất ≤ 22,1% (tỷ lệ vỡ nợ của dữ liệu Taiwan). T2 cần lịch sử trả góp trên Alune, chưa persona nào có |

Ba điều kiện: có thu nhập làm thêm ít nhất 5/6 tháng; tối đa 1/6 tháng chi nhiều hơn thu; tối đa 1 hóa đơn trễ.

| Persona | Bậc | Xác suất | Điểm | Lý do |
|---|---|---|---|---|
| An | T1 | 10,7% | 554 | Đủ cả 3 điều kiện, không tháng nào trả trễ |
| Bình | T0 | 17,1% | 538 | 4/6 tháng có thu nhập, 2/6 tháng chi quá thu; 1 tháng trả trễ |
| Chi | T1 | 10,7% | 554 | Như An. Khoản trả góp vẫn bị chặn nếu vượt 30% thu nhập thấp nhất |

## Vì sao không dùng model Alfa trong app

Model Alfa portable (AUC 0,702 trên dữ liệu Alfa) cho ba persona gần như **cùng một xác suất** (1,28–1,31%):

- 16 feature của nó chỉ đo **nhịp và giờ giao dịch** (tần suất, khoảng cách, giờ trong ngày). Ba persona được sinh với nhịp giống nhau, nên model không thấy khác biệt.
- Điều phân biệt ba persona (thu nhập đều hay không, chi quá thu, trả hóa đơn trễ) **không có** trong 16 feature đó.
- `amnt_cv` của cả ba nằm **ngoài vùng train** (khoảng 2,0–2,9, model chỉ thấy tối đa 1,58): ví Alune có cả tiền vào lẫn tiền ra, còn Alfa là giao dịch thẻ.

Kết quả Alfa vẫn có giá trị cho báo cáo (GRU học từ chuỗi thô ngang LightGBM), nhưng không dùng để xếp bậc. Code tính 16 feature ở `ml/features/portable.py` để đo lại khi có dữ liệu ví thật.

## Giới hạn phải nói rõ

- Model Taiwan học từ chủ thẻ tín dụng Đài Loan năm 2005, nên xác suất là **tín hiệu xếp hạng**, không phải xác suất thật của sinh viên Việt Nam. Bằng chứng `ev_score` ghi rõ điều này.
- Taiwan tính trễ theo **tháng**, còn Alune trễ vài ngày cũng bị tính là một tháng trễ, nên khắt khe hơn dữ liệu train.
- Hóa đơn Alune hoặc trả đủ hoặc không trả, nên ba feature tỷ lệ trả gần như luôn bằng 1. Model chủ yếu phân biệt qua số tháng trả trễ.
- Ngưỡng 5/6, 1/6 và 1 hóa đơn là **luật chính sách do nhóm đặt**, không học từ dữ liệu.
- `what_if` giữ nguyên xác suất: lộ trình đổi bậc nhờ các điều kiện được đáp ứng, còn đầu vào của model chỉ đổi khi có hóa đơn mới.
