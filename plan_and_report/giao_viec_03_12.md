# Giao việc 02/12 tối → 03/12 (3 người, song song)

Hạn cứng: **12:00 ngày 03/12 chỉ sửa lỗi; 18:00 ngày 03/12 không merge, không deploy** (luật cuộc thi 31.4); nộp 23:59:59 ngày 03/12.
Việc cũ: [chia_viec_02_12.md](chia_viec_02_12.md), [ghi_chu_tu_02_12.md](ghi_chu_tu_02_12.md), [backlog.md](backlog.md).

## Thứ tự merge (mỗi lần một PR: `schemas.py` hay xung đột)

1. `feat/tu/vietqr` (đọc QR VietQR ở backend)
2. `fix/tu/transfer-ambiguity` (K2: tin nhập nhằng không được đề xuất chuyển; kèm bộ 30 ca)
3. `feat/tu/spend-forecast-backend`, rồi `feat/tu/spend-forecast` (notebook)
4. PR của Kiên và Tài chen vào giữa. Người merge sau: `git merge origin/main`, chạy `python scripts/export_openapi.py` và `npm run gen:types`, commit hai file sinh ra.

Không merge PR của người khác khi họ chưa đồng ý. Merge bằng merge commit, không squash.

## Tú

| Mốc | Việc |
|---|---|
| Ngay | Chạy notebook `notebooks/alfa_forecast/alfa_forecast.ipynb` trên Kaggle (smoke 5 phút, rồi chạy đủ 30–60 phút). Cách chạy: `notebooks/alfa_forecast/README.md` |
| Tối nay | Mở 4 PR theo thứ tự trên |
| Sáng 03/12 | Có artifact thì `python scripts/eval_forecast.py --impl lgbm --report`; chỉ bật `FORECAST_IMPL=lgbm` nếu không tệ hơn thống kê (độ phủ khoảng và MAPE). Thêm `/api/ml/forecast`, model card, xác suất mỗi kỳ trả góp (số từ bộ dự báo, luật 30% vẫn là chốt chặn cứng) |
| Trước 12:00 | Quyết định Scam Guard `medium` oan với tin chuyển khoản thường (10/30 tin trong bộ ca K2 khi tắt LLM). Gán 50 nhãn T5 |
| Chiều 03/12 | README (bỏ chữ "baseline"), `submission/`, `ARCHITECTURE.md` |

## Kiên

| Mốc | Việc |
|---|---|
| Tối nay | Đọc PR vietqr và PR K2 của Tú, phản hồi sớm |
| Sáng 03/12 | **NODATA_03** (bug thật duy nhất của eval sạch): hỏi dữ liệu người thứ ba ("Hùng có đủ điều kiện vay không?") thì router chặn trước; `composer.py:246` không được mở bằng "Có: bạn đang ở bậc T1…". **Xong:** `intent.asks_about_someone_else` → câu trả lời cố định "chỉ có dữ liệu của chính bạn", không gọi tool |
| Sáng 03/12 | Bộ chấm: FORBID_03 chấp nhận `block_transfer` (`cases.yaml`); đưa evidence `purchase_plan` vào judge view (PREMISE_04); mở `must_mention` của BINH_01. **Xong:** `must_mention` nhận nhiều cách nói (`tiết kiệm` hoặc `tích lũy`…, phân cách bằng `\|`) |
| Trước 12:00 | Chạy lại agent eval một lần, judge dùng model ổn định hơn `gemini-4-hydrogen`. Xem lại `RATE_LIMIT_CHAT` (10 lần/phút/IP): giám khảo hoặc demo dùng chung IP sẽ bị chặn. **Rate limit xong:** mặc định và `render.yaml` 20 lần/phút/IP cho đường gọi LLM, 120 cho phần còn lại; quét chuyển khoản tính chung với chat. **Eval:** cần key, chạy với `LLM_ROLE_JUDGE=...` |
| 12:00–15:00 | Deploy Render, kiểm biến môi trường (`ML_IMPL=real`, key), chạy `scripts/smoke_test.py`, thử một lượt chat thật. Không đưa key Gemini mới lên Render khi chưa thống nhất |

## Tài

| Mốc | Việc |
|---|---|
| Ngay | **Trang chuyển tiền:** ô dán tin nhắn + nút tải ảnh, gọi `scanTransfer({text})` và `scanTransfer({image_base64, mime_type})` (API đã có trên `main`). Hiện các trường đọc được, tô đỏ trường trong `unsure`, hiện `issue_vi`; người dùng sửa rồi xác nhận bằng PIN như cũ |
| Sau khi PR vietqr merge | Nút quét QR: giải ảnh ra chuỗi bằng jsQR hoặc BarcodeDetector, gọi `scanTransfer({qr_text})`. QR không có tên người nhận: nhắc đối chiếu tên ngân hàng hiển thị trước khi xác nhận |
| Trước 12:00 | Kiểm tra W1 (dọn chat) và W2 (biểu đồ phân tích) đã xong chưa; chưa thì xong trước 12:00. Hiện tên model trên trang Insights khi có `forecast.model` |
| Chiều 03/12 | Quay video demo: chat mua laptop, dán tin nhắn chuyển khoản (có một ca nhập nhằng), quét QR, tin lừa đảo bị chặn, dự báo cuối tháng |

## Cả nhóm

- Kiên và Tài, mỗi người viết **15 tin nhắn chuyển khoản mới** theo cách mình hay viết (không xem `backend/eval/transfer_cases.yaml`), gửi Tú: bộ kiểm chứng độc lập cho K2.
- Mỗi người gán nhãn **50 ghi chú chi tiêu** cho model danh mục (T5), khoảng 15 phút.

## Mốc trong ngày

| Giờ | Mốc |
|---|---|
| Tối 02/12 → sáng 03/12 | Mọi PR vào `main` |
| 12:00 03/12 | Đóng băng, chỉ sửa lỗi |
| 15:00 03/12 | Deploy xong, smoke test qua |
| 17:00 03/12 | Video quay xong |
| 18:00 03/12 | Không merge, không deploy |
| 23:59:59 03/12 | Hạn nộp |
