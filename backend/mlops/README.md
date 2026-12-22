# MLOps cho model phân loại danh mục

Model: TF-IDF + Logistic Regression (`alune/ml/category/`). Phần này không đổi cách app chạy.

## Chạy (trong `backend/`)

| Lệnh | Làm gì | Cần |
|---|---|---|
| `python -m mlops.track` | Train 4 cấu hình, log vào MLflow, đăng ký model, gắn alias `champion` | mlflow |
| `mlflow ui --backend-store-uri sqlite:///mlops/mlflow.db` | Xem và so sánh các run | mlflow |
| `python -m mlops.gate [--config words]` | Model mới có được thay model đang dùng không, và model đang dùng còn đạt điểm lúc train không (exit 1 nếu không) | scikit-learn |
| `python -m mlops.latency` | p50 / p95 / p99 mỗi lần phân loại | scikit-learn |
| `python -m mlops.drift` | PSI trên đầu ra của model, dữ liệu lệch là mô phỏng | scikit-learn |

Trên máy Windows này MLflow bị Application Control chặn DLL, chạy `track` trong WSL (`~/alune_mlops`).

## Log dự đoán

Đặt `CATEGORY_PREDICTION_LOG=data/predictions.jsonl` (biến môi trường của backend, mặc định tắt),
dùng app, rồi `python -m mlops.drift --log data/predictions.jsonl`. Log chỉ có nhãn, độ tin cậy,
thời gian và số từ, không có nội dung ghi chú.

## Kết quả lần chạy 07/12

| Cấu hình | CV macro-F1 chia theo món (train) | Accuracy eval.csv (300) |
|---|---|---|
| baseline (app đang dùng, `champion`) | 0,718 | 0,890 |
| words | 0,701 | 0,910 |
| short-ngrams | 0,675 | 0,867 |
| strong-regularisation | 0,668 | 0,883 |

Hiệu số accuracy `words` - `baseline`: +0,020, khoảng 95% (bootstrap ghép cặp) [-0,013; +0,053].

Latency trong process (Windows, sklearn 1.6.1): p50 0,51 ms, p95 0,78 ms, p99 0,99 ms. Chưa tính HTTP.

## Những điều phải hiểu, đừng nói quá

1. **Đã sửa leakage.** Chia fold thường cho CV 0,98 vì biến thể của cùng một món nằm cả hai phía.
   `StratifiedGroupKFold` theo món còn 0,72. Con số này thấp hơn eval (0,89) vì mỗi fold phải đoán
   món **chưa từng thấy**, khó hơn thực tế. Việc gom nhóm là heuristic (món dài nhất có trong câu).
2. **`words` chưa chứng minh được là hơn `baseline`:** khoảng 95% chứa 0. CV còn xếp `baseline` trên.
3. **Chọn model bằng eval.csv là sai.** Test set chỉ để báo cáo và làm cổng chặn.
4. **Hai batch "bình thường" vẫn ra PSI 0,18** (vùng "watch"): 150 mẫu chia nhiều lớp thì PSI nhiễu.
   Ngưỡng 0,1 / 0,25 không dùng máy móc cho batch nhỏ.
5. **Drift không có nghĩa model sai.** PSI chỉ nói đầu vào hoặc đầu ra đã khác.
6. Run trong WSL dùng scikit-learn 1.9.1, còn app ghim 1.6.1: đừng đem model trong registry vào app.

## Việc tiếp theo (tự làm để học)

- [ ] App nạp model theo alias của registry, lỗi thì dùng file sẵn có.
- [ ] Load test qua HTTP bằng Locust.
