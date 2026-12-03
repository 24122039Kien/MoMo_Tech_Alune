# Model dự báo chi tiêu (Alfa): kết luận 03/12/2026

Artifact: `backend/alune/ml/artifacts/forecast/` (phiên bản 20261202, sha256 khớp `spend_forecast.json`). Chạy full trên Kaggle CPU, 197.911 người, 2.328.396 mẫu, chia train/valid/test theo người.

## Trên dữ liệu thật (Alfa, tập test, h = 30 ngày)

| | LightGBM | Bootstrap các tuần (cách app đang dùng) | Trung vị các kỳ trước |
|---|---|---|---|
| Pinball loss | 0,301 | 0,344 | 0,420 (chỉ q50) |
| Độ phủ khoảng 15–85 (mục tiêu 70%) | **71%** | 49% | – |
| WAPE | 57,8% | 61,3% | 61,5% |

LightGBM hơn trung vị các kỳ trước khoảng 3,75 điểm WAPE (95% CI [-4,02; -3,49], paired bootstrap theo người). Lợi thế rõ nhất là khoảng tin cậy: bootstrap các tuần chỉ phủ 49% ở h = 30, model phủ 71%. Sai số vẫn lớn (MAPE 61%): chi tiêu thẻ từng ngày của một người rất nhiễu.

## Trên 3 persona demo (backtest 120 lần, `INSIGHTS_backtest_lgbm.md`)

| | stats (đang dùng) | lgbm |
|---|---|---|
| Trong khoảng "7 trên 10" | 79% | 82% |
| MAPE số giữa | **8,3%** | 10,2% |
| Trung vị các tháng trước (105 lần) | 5,1% | 5,1% |

## Quyết định

`FORECAST_IMPL` **giữ `stats`**. Quy tắc đã ghi: chỉ bật `lgbm` khi không tệ hơn stats trên cả độ phủ lẫn MAPE; trên persona, MAPE tệ hơn (10,2% so với 8,3%). Persona là dữ liệu giả, đều và có hóa đơn cố định, nên thống kê đơn giản khớp tốt; Alfa là thẻ thật, nhiễu hơn nhiều.

## Giới hạn cần nói thật

- Trong Alfa, `amnt` đã được chuẩn hóa (p1–p99: 0,18–0,64), không phải số tiền thật; model học trên đơn vị "chi so với mức bình thường của chính người đó", nên không chứng minh gì về số tiền VND.
- Đây là khách hàng ngân hàng, không phải sinh viên.
- Vì vậy lgbm được giữ làm bản có thể bật bằng một biến môi trường (và làm bằng chứng cho kiến trúc đổi model được), không làm mặc định.
