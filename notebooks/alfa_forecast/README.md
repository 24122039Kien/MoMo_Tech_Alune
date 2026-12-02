# Model dự báo chi tiêu (Alfa → Alune)

Notebook `alfa_forecast.ipynb` (sinh từ `alfa_forecast.py`) train 3 model LightGBM quantile
(q15, q50, q85) dự báo **một người sẽ tiêu bao nhiêu trong N ngày tới** (N = 3, 7, 14, 30).
App dùng nó cho số "cuối tháng" trên trang Insights khi `FORECAST_IMPL=lgbm`.

## Ý tưởng chính

- Mọi feature và cả target đều **chia cho mức tiêu trung bình mỗi ngày của chính người đó**
  (91 ngày gần nhất). Model không thấy rúp hay đồng, chỉ thấy "mấy tuần qua so với bình
  thường của bạn thế nào". Nhờ vậy model học trên khách Alfa-Bank vẫn đọc được ví sinh viên.
- Code tính feature nằm ở `backend/alune/insights/forecast_features.py` và được **chép
  nguyên văn** vào notebook (khối `shared features`). Test
  `backend/tests/test_forecast.py::test_the_notebook_has_the_same_feature_code` báo lỗi nếu
  hai bản khác nhau. Sửa feature: sửa ở backend rồi chép lại khối đó vào notebook.
- Chia train/valid/test **theo người dùng** (70/15/15, hash của `app_id`): các ngày cắt của
  một người luôn nằm cùng một phần.
- So với 3 cách ngây thơ trên cùng tập test: trung vị các cửa sổ N ngày trước đó (≈ "trung
  vị các tháng trước"), tốc độ N ngày gần nhất (≈ "tốc độ tới nay"), và bootstrap các tuần
  (đúng cách app đang làm). Báo pinball loss, tỉ lệ số thật nằm trong khoảng q15–q85 (mục
  tiêu ~70%), MAPE (chỉ các mẫu y ≥ 0,1) và WAPE của số giữa; paired bootstrap theo người
  dùng cho chênh lệch WAPE ở N = 30.

## Chạy trên Kaggle

1. `python notebooks/build_ipynb.py` (đã chạy sẵn, file `.ipynb` có trong repo).
2. Kaggle → **Create → New Notebook → File → Import Notebook** → chọn
   `notebooks/alfa_forecast/alfa_forecast.ipynb`.
3. **Settings**: Internet **On**, Accelerator **None** (CPU).
4. Giữ `SMOKE = True`, **Run All** (khoảng 5 phút, 2 shard). Đọc ô **Data checks**:
   - Bảng `income_flag`: code nhiều giao dịch nhất phải là chi tiêu. Nếu nhìn số liệu thấy
     sai, đặt tay `SPEND_CODE` / `INCOME_CODE` ở ô cấu hình.
   - Dòng `amnt quantiles`: nếu số tiền trông như đã lấy log (dồn trong một khoảng hẹp) thì
     cộng `amnt` không phải cộng tiền thật; ghi rõ điều này trong báo cáo.
5. Đổi `SMOKE = False` → **Save Version → Save & Run All**. Ước tính 30–60 phút
   (50 shard × 4.000 người × 3 ngày cắt × 4 horizon ≈ 2,4 triệu mẫu). Hết RAM thì giảm
   `USERS_PER_SHARD`.
6. Tab **Output** → tải `alune_forecast_output.zip`.

## Sau khi tải về

```powershell
# trong thư mục repo
New-Item -ItemType Directory -Force backend/alune/ml/artifacts/forecast
# chép spend_q15.txt, spend_q50.txt, spend_q85.txt, spend_forecast.json vào thư mục trên
```

So sánh trên 120 lần dự báo của 3 persona (cùng tháng, cùng ngày cắt, cùng hóa đơn):

```powershell
cd backend; python scripts/eval_forecast.py --impl lgbm --report
```

Kết quả ở `plan_and_report/model_results/INSIGHTS_backtest_lgbm.md`. Chỉ đặt
`FORECAST_IMPL=lgbm` khi model **không tệ hơn** stats trên cả độ phủ khoảng lẫn MAPE (xem
mục rủi ro trong `REPORT.md` của lần chạy). Artifact lỗi hoặc thiếu file thì app tự quay về
stats và trường `forecast.model` ghi `stats/1 (thay lgbm: ...)`.
