# Ghi chú học MLOps (từ chính repo này)

Đọc theo thứ tự. Mỗi mục: vấn đề, cách làm ở đây, câu tự kiểm tra. Lệnh và kết quả: `README.md`.

## 1. Experiment tracking và registry (`track.py`)
- **Vấn đề:** train nhiều lần rồi không nhớ model đang chạy sinh ra từ tham số nào.
- **Cách làm:** mỗi lần train là một *run* (params + metrics + model). Registry đánh số version,
  alias `champion` chỉ vào version được chọn.
- **Chưa làm:** app vẫn đọc file `.joblib`, chưa đọc từ registry.
- **Tự hỏi:** vì sao chọn `champion` bằng CV trên train mà không bằng `eval.csv`?

## 2. Data leakage (`common.groups`)
- **Vấn đề:** CV ra 0,98 vì "tra sua" ở train và "mua tra sua" ở validation. Model chỉ cần nhớ.
- **Cách làm:** `StratifiedGroupKFold`, mọi cách viết của một món nằm cùng một fold. Còn 0,72.
- **Bài học:** số đẹp bất thường thì nghi cách chia dữ liệu trước.
- **Tự hỏi:** với dữ liệu giao dịch nhiều người dùng, bạn sẽ group theo gì?

## 3. Quality gate (`gate.py`, chạy trong CI)
- **Vấn đề:** model mới tệ hơn vẫn lọt lên production.
- **Cách làm:** thua quá 0,01 thì exit 1, CI đỏ.
- **Bootstrap:** lấy mẫu lại 300 câu test 10.000 lần để xem hiệu số dao động bao nhiêu.
  Khoảng [-0,013; +0,053] chứa 0, nên chưa thể nói `words` tốt hơn.
- **Tự hỏi:** muốn khoảng này hẹp một nửa thì cần khoảng bao nhiêu câu test? (gợi ý: căn n)

## 4. Latency (`latency.py`)
- **p50/p95/p99:** p95 = 95% request nhanh hơn số này. Trung bình che mất các request chậm.
- **Warm và cold:** request đầu tiên phải import scikit-learn và nạp model.

## 5. Cold start (`warm_up` trong `alune/ml/category/model.py`)
- **Vấn đề:** lần đoán đầu mất vài giây, người dùng đầu tiên sau mỗi lần deploy phải chờ.
- **Cách làm:** gọi `warm_up()` trong `lifespan` (`alune/main.py`), trước khi server nhận request.
- **Đo trên máy Windows, process mới:** không warm-up, lần đầu 2004 ms; có warm-up, 0,58 ms
  (phần chờ 1075 ms chuyển sang lúc khởi động). Lần chạy đầu trong ngày từng thấy 6,8 s, nhiều
  khả năng do file chưa nằm trong cache của hệ điều hành. Chưa đo trên server Render.
- **Đo sai đã mắc:** con số "cold 8 ms" trước đó sai vì script đo đã import sklearn từ trước.
  Muốn đo cold start phải dùng process mới.
- **Trade-off:** khởi động lâu hơn, đổi lại request đầu nhanh.
- **Tự hỏi:** vì sao `warm_up` gọi `probabilities` chứ không gọi `classify`?

## 6. Prediction log (`_record`)
- **Vấn đề:** không ghi lại model trả lời gì thì không biết nó đang hỏng.
- **Quyết định:** mặc định tắt; không lưu nội dung ghi chú (dữ liệu chi tiêu); lỗi ghi file
  không được làm hỏng app; không đoán được thì ghi `none`.
- **Giới hạn:** trên Render, ổ đĩa mất sau mỗi lần deploy. Production thật sẽ đẩy log ra
  database hoặc dịch vụ log.

## 7. Drift (`drift.py`)
- **PSI:** so tỉ lệ từng nhóm giữa dữ liệu chuẩn và dữ liệu mới. < 0,1 ổn, > 0,25 đã đổi.
- **Không cần nhãn đúng,** nên chạy được trên production. Nhưng đổi không có nghĩa là sai.
- **Mẫu nhỏ thì nhiễu:** 3 dòng log cũng báo `CHANGED`.
- **Tự hỏi:** PSI báo đổi thì bạn làm gì tiếp theo? (gợi ý: lấy mẫu gán nhãn tay)

## Còn lại để tự làm
1. App nạp model theo alias của registry, lỗi thì dùng file sẵn có.
2. Load test qua HTTP bằng Locust, so p95 với số đo trong process.
