# Scam SMS, PhoBERT: lần chạy 1 (29/11/2026)

> Chép từ log Kaggle (https://www.kaggle.com/code/quinmeei/scam-sms-phobert), chưa có file zip.
> vinai/phobert-base-v2, 4 epoch, tối đa 128 token, seed 42/43/44, tách từ pyvi, 2 GPU T4, 6,9 phút.
> fit 2.154, validation 240, test 597, test đã bỏ tin gần trùng 496, kịch bản 22.

## Seed tốt nhất (chọn theo F1 validation), test chính thức 597 tin

| Biến thể | PR-AUC | P@0,5 | R@0,5 | F1@0,5 | P / R ở ngưỡng 0,947 | Kích thước MB | ms/tin (CPU, 2 luồng) |
|---|---|---|---|---|---|---|---|
| fp32 GPU | 0,909 | 0,787 | 0,937 | 0,855 | 0,851 / 0,905 | | |
| fp32 CPU | 0,908 | 0,787 | 0,937 | 0,855 | 0,851 / 0,905 | 540,1 | 96,2 |
| int8 CPU | 0,890 | 0,931 | 0,766 | 0,840 | 0,000 / 0,000 | 283,6 | 57,4 |

## Trung bình 3 seed

| Tập | PR-AUC | F1@0,5 | Precision / recall ở ngưỡng cao |
|---|---|---|---|
| test | 0,889 ± 0,018 | 0,871 ± 0,030 | 0,862 / 0,897 |
| test bỏ tin gần trùng | 0,773 ± 0,025 | 0,759 ± 0,051 | 0,736 / 0,803 |
| kịch bản Alune | 0,926 ± 0,004 | 0,776 ± 0,012 | 0,680 / 0,872 |

## So với model nhỏ (`logreg_char_word_fold_aug`, `run3_scam_classic/`)

| Chỉ số | PhoBERT fp32 | TF-IDF + logistic |
|---|---|---|
| PR-AUC, test | 0,889 ± 0,018 | 0,956 |
| PR-AUC, test bỏ tin gần trùng | 0,773 ± 0,025 | 0,887 |
| Precision / recall ở ngưỡng cao, test sạch | 0,74 / 0,80 | 0,75 / 0,92 |
| Kịch bản: precision / recall ở ngưỡng cao | 0,68 / 0,87 | 0,86 / 0,92 |
| Kích thước | 540 MB (int8 284 MB) | 2,6 MB |
| Độ trễ CPU | 96 ms (int8 57 ms) | khoảng 2 ms |

**Quyết định đề xuất: không đưa PhoBERT vào app**; dùng model nhỏ làm tầng 2.

## Giới hạn của lần chạy này

- So sánh **không cùng tiền xử lý**: notebook PhoBERT chưa có các sửa lỗi sau EDA (xóa tiền tố
  nhà mạng, bỏ tin trùng trong train, thêm tin kiểu chat). Kết quả không chứng minh PhoBERT
  kém hơn nói chung.
- Validation tách từ train chưa bỏ trùng: F1 validation khoảng 0,99 trong khi F1 test sạch khoảng
  0,76. Epoch, seed và ngưỡng được chọn trên validation lạc quan này.
- int8 (dynamic quantization, chỉ lớp Linear, đo trên một seed): PR-AUC giảm ít (0,908 → 0,890)
  nhưng xác suất bị lệch; ngưỡng 0,947 không bắt được tin nào và recall ở 0,5 giảm từ 0,94
  xuống 0,77. Lượng tử hóa xong phải chọn lại ngưỡng trên validation.
