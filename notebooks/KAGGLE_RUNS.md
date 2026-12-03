# KAGGLE RUNS: sổ theo dõi các notebook train model

> Ai chạy notebook nào thì **ghi link, trạng thái và kết quả vào bảng dưới**, rồi gửi file zip output cho Tu.
> Code gốc là file `.py`; file `.ipynb` để upload được sinh bằng `python notebooks/build_ipynb.py`.
> Không bao giờ đưa API key, `kaggle.json` hay dữ liệu thô vào repo.

## 1. Danh sách notebook

| # | Notebook (file để upload) | Model | Dữ liệu (giấy phép) | Accelerator | Thời gian ước tính | Output zip | Người chạy | Link Kaggle | Trạng thái |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `alfa_credit/alfa_lgbm.ipynb` | Logistic regression, LightGBM (đủ feature và bản portable) | Alfa Card Transactions (CC BY 4.0), 8,27 GB | None (CPU) | SMOKE 5–10 phút; full khoảng 1–2 giờ | `alune_alfa_output.zip` | Tu | https://www.kaggle.com/code/tranngocthanhtu/alfa-lgbm | Full xong (29/11, 7,7 giờ): kết quả ở `run1_alfa_lgbm/`, model portable ở `backend/alune/ml/artifacts/alfa/` |
| 2 | `alfa_credit/alfa_sequence.ipynb` | BiGRU + Transformer, 3 seed mỗi loại, ensemble | Alfa Card Transactions (CC BY 4.0) | **GPU T4 x2** | SMOKE 3–5 phút; full ước tính 5–10 giờ (tự dừng trước 10,5 giờ) | `alune_alfa_sequence_output.zip` | Tu | https://www.kaggle.com/code/tranngocthanhtu/alfa-sequence-new (link cũ: alfa-sequence) | Full xong (29/11, 4,3 giờ): kết quả ở `run1_alfa_sequence/` |
| 3 | `taiwan_credit/taiwan_credit.ipynb` | Logistic regression, LightGBM + kiểm tra công bằng (giới tính, tuổi, hôn nhân) | UCI Default of Credit Card Clients (CC BY 4.0), 5 MB | None (CPU) | 3–5 phút | `alune_taiwan_output.zip` | tài khoản chuyenhocielts | https://www.kaggle.com/code/chuyenhocielts/taiwan-credit | Lần 2 xong (28/11): **dùng được**, model đã vào `backend/alune/ml/artifacts/taiwan/` |
| 4 | `scam_sms/scam_sms_classic.ipynb` | Rule, Naive Bayes, Logistic regression, Linear SVM (n-gram ký tự + từ) | Vietnamese SMS scam dataset (CC BY 4.0), 2.991 tin | None (CPU) | 2–5 phút | `alune_scam_classic_output.zip` | tài khoản chuyenhocielts | https://www.kaggle.com/code/chuyenhocielts/scam-sms-classic | Lần 3 xong (28/11): đã xuất bản bỏ dấu vào `backend/alune/scam/artifacts/` |
| 5 | `scam_sms/scam_sms_phobert.ipynb` | PhoBERT fine-tune, so sánh fp32 và int8 | Vietnamese SMS scam dataset (CC BY 4.0) | **GPU T4 x2** (1 GPU cũng được) | 15–25 phút | `alune_scam_phobert_output.zip` | tài khoản quinmeei | https://www.kaggle.com/code/quinmeei/scam-sms-phobert | Lần 1 xong (29/11): kém model nhỏ, không đưa vào app |
| 6 | `alfa_forecast/alfa_forecast.ipynb` | LightGBM quantile (q15/q50/q85) dự báo chi tiêu N ngày tới, so với 3 cách ngây thơ | Alfa Card Transactions (CC BY 4.0) | None (CPU) | SMOKE ~5 phút; full ước tính 30–60 phút | `alune_forecast_output.zip` | Tu | (Kaggle, 02/12) | Full xong (02/12, 197.911 người). Hơn bootstrap tuần ở độ phủ khoảng (71% so với 49% ở 30 ngày), nhưng MAPE trên persona 10,2% so với 8,3% của stats: giữ `FORECAST_IMPL=stats`. Kết luận: `plan_and_report/model_results/run1_alfa_forecast/KET_LUAN.md` |

**Chạy song song được:** notebook 1, 3, 4 dùng CPU, chạy cùng lúc không ảnh hưởng nhau. Notebook 2 và 5 dùng GPU và **chia chung quota GPU khoảng 30 giờ/tuần của mỗi tài khoản**. Nhờ **người khác chạy notebook 5 trên tài khoản của họ**, để không tốn quota của tài khoản chạy notebook 2.

## 2. Cách chạy (giống nhau cho mọi notebook)

1. Kaggle → **Create → New Notebook → File → Import Notebook**, chọn file `.ipynb` ở bảng trên (lấy từ repo, thư mục `notebooks/`).
2. Thanh bên phải → **Settings**: **Internet On** (lần đầu phải xác minh số điện thoại), **Accelerator** đúng như cột trong bảng.
3. Notebook 1 và 2 có `SMOKE = True` ở ô code đầu: chạy **Run All** một lần để thử (chỉ 2 file dữ liệu), đọc log, rồi đổi `SMOKE = False`.
4. **Save Version → Save & Run All (Commit)**. Notebook chạy nền, có thể đóng tab.
5. Chạy xong: mở version → tab **Output** → tải file **zip**.
6. Ghi link và trạng thái vào bảng trên, dán bảng kết quả trong `REPORT.md` vào mục 3, gửi file zip cho Tu.
7. Lỗi thì gửi **ô bị lỗi + vài dòng cuối của log** (`run_log.txt` hoặc output của ô đó).

## 3. Kết quả (điền sau khi chạy)

| # | Ngày chạy | Phiên bản Kaggle | Chỉ số chính | Ghi chú |
|---|---|---|---|---|
| 1 | 29/11 | full | 963.811 hồ sơ. `lgbm_all` AUC 0,787 [0,780; 0,793], `logreg_all` 0,757; `lgbm_portable` (16 feature) 0,702, `logreg_portable` 0,675 | Chênh lệch đều có ý nghĩa (paired bootstrap). Báo cáo: `run1_alfa_lgbm/` |
| 2 | 29/11 | full | GRU 0,780 ± 0,001 (3 seed), Transformer 0,768 ± 0,001; ensemble 3 GRU 0,790 [0,784; 0,796] | Gần bằng `lgbm_all`, dùng chuỗi giao dịch thô. Chưa kiểm tra hai notebook có cùng tập test. Báo cáo: `run1_alfa_sequence/` |
| 3 | 28/11 | lần 1 | `lgbm_all` AUC 0,781; `logreg_all` 0,749; portable 0,71–0,75 | Scorecard và bản monotone **bị lỗi**, không dùng số của 2 model này. Báo cáo: `plan_and_report/model_results/run1_taiwan/` |
| 4 | 28/11 | lần 1 | Test bỏ tin trùng: PR-AUC 0,867, recall 0,87 ở ngưỡng cao | Báo nhầm 7/9 tin bình thường trong bộ kịch bản; bỏ dấu làm recall còn 0,67. Báo cáo: `run1_scam_classic/` |
| 3 | 28/11 | lần 2 | `lgbm_portable` (monotone) AUC 0,736 [0,720; 0,753], hơn scorecard +0,012 và logistic +0,019 (có ý nghĩa); `lgbm_all` 0,780 | Scorecard 0,724, đủ dấu, 6 feature. Báo cáo: `run2_taiwan/` |
| 4 | 28/11 | lần 2 | `logreg_char_word_fold_aug`: test sạch PR-AUC 0,887, P/R 0,75/0,92; báo nhầm tin chat 2/9; bỏ dấu vẫn giữ recall 0,92 | Báo cáo: `run2_scam_classic/` |
| 4 | 28/11 | lần 3 | Xuất `logreg_char_word_fold_aug`, ngưỡng 0,582; chỉ số giống lần 2; vẫn sót kịch bản `phishing_bank` | Báo cáo: `run3_scam_classic/` |
| 5 | 29/11 | lần 1 | Test sạch PR-AUC 0,773 ± 0,025 (model nhỏ 0,887); int8 284 MB, 57 ms, phải chọn lại ngưỡng | Báo cáo (chép từ log): `run1_scam_phobert/` |

## 4. Sau khi có output

| Output | Đặt ở đâu trong repo | Dùng cho |
|---|---|---|
| `lgbm_portable.txt`, `_calibrator.json`, `_features.json` (notebook 1 hoặc 3) | `backend/alune/ml/artifacts/` | `MLToolbox`: chấm điểm trong app |
| `scam_classifier.joblib`, `scam_classifier_config.json` (notebook 4) | `backend/alune/scam/artifacts/` | Scam Guard tầng 2 |
| `spend_q15.txt`, `spend_q50.txt`, `spend_q85.txt`, `spend_forecast.json` (notebook 6) | `backend/alune/ml/artifacts/forecast/` | `LGBMForecaster` khi `FORECAST_IMPL=lgbm`; so trước bằng `python scripts/eval_forecast.py --impl lgbm` |
| `REPORT.md`, ảnh `.png` | `plan_and_report/model_results/` | Slide, model card |
| Model PhoBERT (notebook 5) | **Không đưa vào repo** (khoảng 540 MB) | Chỉ lên slide, trừ khi bản int8 đủ nhanh |

## 5. Không làm trên Kaggle

- **LLM (router, composer, judge, phân loại scam bằng LLM):** cần API key, không đưa key lên Kaggle. Chạy bằng `backend/eval/run_eval.py` trên máy có key.
- **So sánh LLM với model scam nhỏ:** `cd backend && python -m eval.scam_llm_benchmark --limit 40` để thử, bỏ `--limit` để chạy đủ (khoảng 700 lần gọi). Dùng đúng các tập test của notebook; báo cáo ở `backend/eval/reports/scam_llm_<label>.md`.
- **Home Credit:** điều khoản chỉ cho dùng dữ liệu cho chính cuộc thi đó (xem `decisions_2811.md`).
