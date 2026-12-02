# Phân tích chi tiêu: dự báo cuối tháng và khoản bất thường

Code: `backend/alune/insights/` (`stats.py` là phần tính toán, `__init__.py` ghép kết quả và câu giải thích).
Endpoint: `GET /api/insights?as_of=YYYY-MM-DD`. Có thể bỏ `as_of`, khi đó mặc định là hôm nay. Nếu có `as_of` thì không được sau hôm nay; khi đó app chỉ dùng giao dịch tới ngày đó, nên có thể tua lại và so dự báo với số thật.
Schema: `InsightsResponse` trong `schemas.py`. JSON mẫu cho web nằm ở `web/tests/fixtures/insights_p_binh_1112.json` (giữa tháng, có dự báo và khoản bất thường) và `insights_p_an_1130.json` (ngày cuối tháng).

## Cách tính (nói được cho sinh viên nghe)

| Phần | Cách làm | Câu hiện cho người dùng |
|---|---|---|
| Đã chi tháng này | Cộng các khoản tiền ra. Không tính tiền nạp heo đất. Khoản bạn bè trả lại trong 3 ngày thì trừ vào bữa đi chung | "Tới hết ngày 12/11 bạn đã chi 1,5 triệu." |
| Số giữa của dự báo | Lấy phần cuối tháng bạn thường tiêu: trung vị các tháng trước, tính theo mỗi ngày còn lại, cộng hóa đơn sắp đến hạn đúng số tiền | "Cả tháng 11 sẽ khoảng 3,4 triệu" |
| Khoảng "7 trên 10" | Lấy ngẫu nhiên từng tuần chi tiêu thật trong 13 tuần qua, ghép đủ các ngày còn lại, làm 2.000 lần. Khoảng là phân vị 15 đến 85 | "7 trên 10 khả năng nằm trong 2,8 triệu đến 4,1 triệu" |
| Khoản bất thường | So với 6 tháng trước cùng danh mục, khoản phải thỏa đủ ba điều: gấp 2,5 lần trung vị, lớn hơn trung vị + 4 × 1,4826 × MAD, và lớn hơn ít nhất 97 trên 100 khoản cũ. Ngoài ra phải từ 50 nghìn trở lên | "Gấp 4 lần một khoản ăn uống thường của bạn; 99 trên 100 khoản trước nhỏ hơn nó" |
| Danh mục tăng | Tới cùng ngày của tháng, danh mục đó gấp 1,5 lần trung vị các tháng trước và hơn ít nhất 100 nghìn | "Giải trí tháng này đã 226 nghìn, thường chỉ 89 nghìn (gấp 2,5 lần)" |

Không gọi LLM. Cùng một ngày thì kết quả luôn giống nhau, vì seed của phần ngẫu nhiên là ngày đó.

## Kiểm tra lùi (`python scripts/eval_forecast.py`)

Mỗi persona (3), mỗi tháng từ 4 đến 11 (8 tháng), và 5 ngày cắt (5, 10, 15, 20, 25) cho 120 lần dự báo. Mỗi lần chỉ dùng giao dịch tới ngày cắt, rồi so với tổng thật của tháng. Bảng đầy đủ ở `INSIGHTS_backtest.md`.

| | Kết quả |
|---|---|
| Số thật nằm trong khoảng "7 trên 10" | 79% (lý tưởng 70%: khoảng hơi rộng, tức là thận trọng) |
| Sai số trung bình của số giữa (MAPE) | 8,3% |
| Cách đơn giản 1: chi tới nay chia số ngày, nhân cả tháng | 23,6% |
| Cách đơn giản 2: trung vị tổng các tháng trước | **5,1%, tốt hơn model** |

**Vì sao cách 2 thắng:** bộ sinh dữ liệu (`ml/datagen/personas.py`) cố định tổng mỗi danh mục trong tháng (±5%) rồi mới rải ra các ngày. Vì vậy tháng nào đầu tháng tiêu nhiều thì cuối tháng chắc chắn tiêu ít, và trung vị tháng cũ gần như là đáp án đúng có sẵn. Chi tiêu thật không vận hành như vậy. Mình không chỉnh model để khớp với kiểu dữ liệu giả này. Test chỉ yêu cầu model phải thắng cách 1, và khoảng phải phủ từ 60% đến 85%.

## Giới hạn, nói thẳng

- Toàn bộ dữ liệu là dữ liệu mô phỏng của 3 persona và rất đều. Con số 8,3% chưa chứng minh được gì cho người thật.
- Bản demo có `DEMO_TODAY = 30/11`, là ngày cuối tháng, nên phần dự báo chỉ còn số đã chi. Muốn thấy khoảng dự báo thì web truyền `as_of`, ví dụ `2026-11-12` (tua lại ngày 12).
- Cần ít nhất 4 tuần lịch sử mới dự báo, và 3 tháng trọn để có số giữa và mức "thường".
- Khoản bạn bè trả lại chỉ được ghép khi đến trong 3 ngày và nhỏ hơn bữa đó.
