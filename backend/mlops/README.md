# MLOps cho model phân loại danh mục

Model: TF-IDF + Logistic Regression (`alune/ml/category/`). Phần này không đổi cách app chạy.

## Chạy (trong `backend/`)

| Lệnh | Làm gì | Cần |
|---|---|---|
| `python -m mlops.track` | Train 4 cấu hình, log vào MLflow, đăng ký model, gắn alias `champion` | mlflow |
| `mlflow ui --backend-store-uri sqlite:///mlops/mlflow.db` | Xem và so sánh các run | mlflow |
| `python -m mlops.gate [--config words]` | Model mới có được thay model đang dùng không (exit 1 nếu không) | scikit-learn |
| `python -m mlops.latency` | p50 / p95 / p99 mỗi lần phân loại | scikit-learn |
| `python -m mlops.drift` | PSI trên đầu ra của model, dữ liệu lệch là mô phỏng | scikit-learn |

Trên máy Windows này MLflow bị Application Control chặn DLL, chạy `track` trong WSL (`~/alune_mlops`).

## Kết quả lần chạy 07/12

| Cấu hình | CV macro-F1 (train) | Accuracy eval.csv (300) |
|---|---|---|
| words | 0,983 | 0,910 |
| baseline (app đang dùng) | 0,981 | 0,890 |
| short-ngrams | 0,971 | 0,867 |
| strong-regularisation | 0,966 | 0,883 |

Latency trong process (Windows, sklearn 1.6.1): p50 0,51 ms, p95 0,78 ms, p99 0,99 ms. Chưa tính HTTP.

## Những điều phải hiểu, đừng nói quá

1. **CV 0,98 nhưng eval 0,89.** Dữ liệu train sinh từ danh sách cụm từ (một cụm có nhiều biến thể), nên
   biến thể của cùng một cụm rơi vào cả hai phía của fold. CV ở đây lạc quan. Cách sửa: `GroupKFold`
   theo cụm gốc.
2. **`words` hơn `baseline` 6 ghi chú trên 300.** Chưa đủ để kết luận. Cần bootstrap hoặc McNemar test.
3. **Chọn model bằng eval.csv là sai.** Test set chỉ để báo cáo và làm cổng chặn.
4. **Hai batch "bình thường" vẫn ra PSI 0,18** (vùng "watch"): 150 mẫu chia nhiều lớp thì PSI nhiễu.
   Ngưỡng 0,1 / 0,25 không dùng máy móc cho batch nhỏ.
5. **Drift không có nghĩa model sai.** PSI chỉ nói đầu vào hoặc đầu ra đã khác.
6. Run trong WSL dùng scikit-learn 1.9.1, còn app ghim 1.6.1: đừng đem model trong registry vào app.

## Việc tiếp theo (tự làm để học)

- [ ] `GroupKFold` theo cụm gốc, so lại CV với eval.
- [ ] Bootstrap khoảng tin cậy cho hiệu số `words` - `baseline`.
- [ ] App nạp model theo alias của registry, lỗi thì dùng file sẵn có.
- [ ] Load test qua HTTP bằng Locust.
- [ ] Log dự đoán (không lưu nội dung ghi chú) để drift chạy trên log.
