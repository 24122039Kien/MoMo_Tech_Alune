# Dữ liệu persona demo: nguồn và cách neo số liệu

> Dùng cho README (Điều 12.4: ghi rõ nguồn, phạm vi, căn cứ dữ liệu) và để trả lời giám khảo khi được hỏi "số này lấy từ đâu?".

## 1. Đây là dữ liệu gì

- `personas.json` là lịch sử ví **tự sinh (semi-synthetic)** của 3 sinh viên hư cấu An, Bình và Chi. Dữ liệu kéo dài 9 tháng (03–11/2026), mỗi người khoảng 330 giao dịch.
- Dùng **chỉ để demo** (màn ví, chip bằng chứng, 3 kịch bản). **Không dùng để train model**: model train trên dữ liệu thật, công khai (Home Credit, Kaggle).
- Không có dữ liệu của người thật. Tên quán và nơi làm việc là tên chung, không phải thương hiệu thật.
- Sinh bằng `python scripts/build_personas.py` với seed cố định. Code nằm ở `alune/ml/datagen/personas.py`.

## 2. Nguồn dùng để neo số liệu

| Nguồn | Mẫu | Thời gian | Số liệu dùng |
|---|---|---|---|
| Khảo sát của Q&Me, theo bài [CafeBiz 25/06/2025](https://cafebiz.vn/sinh-vien-dai-hoc-viet-nam-tieu-trung-binh-64-trieu-vnd-thang-nhung-thuong-xuyen-an-mi-goi-176250625135320522.chn) | 200 sinh viên, Hà Nội và TP.HCM | 05/2025 | Chi tiêu trung bình 6,4 triệu/tháng chưa tính học phí (ở riêng 6,9 triệu, ở cùng bố mẹ 4,2 triệu); 50% có việc làm thêm, thu nhập phổ biến 3–4,9 triệu/tháng; gia đình hỗ trợ trung bình 4,6 triệu/tháng (ở riêng 5 triệu, ở cùng gia đình 3,6 triệu); mua sắm online trung bình 660.000đ/tháng |
| [Q&Me, Vietnam university lifestyle](https://qandme.net/en/report/vietnam-university-lifestyle.html) | 1.000 sinh viên, Hà Nội và TP.HCM | 07/2017 | Khoảng một nửa chi tiêu dành cho ăn uống |

**Giới hạn của nguồn:** mẫu nhỏ, chỉ 2 thành phố lớn, nên đây là **mốc tham chiếu, không phải thống kê đại diện cả nước**. Số liệu năm 2025 lấy qua bài báo, chưa đọc được báo cáo gốc. Hai nguồn khác năm và khác cách đo, nên không gộp với nhau.

## 3. Cách neo từng persona

Ví **không chứa toàn bộ chi tiêu** của sinh viên: tiền nhà gia đình trả thẳng cho chủ trọ hay bữa ăn ở nhà không đi qua ví. Vì vậy chi tiêu qua ví thấp hơn tổng chi tiêu trong khảo sát. Khảo sát được dùng để neo những phần **có** đi qua ví.

| Persona | Hoàn cảnh | Neo theo khảo sát | Chi tiêu qua ví/tháng |
|---|---|---|---|
| **An**, năm 3 | Sống cùng gia đình, làm thêm ở quán cà phê | Thu nhập làm thêm 3,2–4,0 triệu, **nằm trong mức phổ biến 3–4,9 triệu**; mua sắm 390.000đ, dưới mức trung bình 660.000đ; ăn uống khoảng 63% chi tiêu qua ví | khoảng 3,2 triệu (tổng chi tiêu của người ở cùng bố mẹ là 4,2 triệu) |
| **Bình**, năm 2 | Thuê trọ, gia đình trả tiền nhà trực tiếp và gửi 1,8 triệu tiêu vặt; làm thiết kế tự do | Mua sắm khoảng 1,38 triệu, **khoảng 2,1 lần mức trung bình** (nhân vật mua sắm bốc đồng); thu nhập tự do 0–2,6 triệu, thất thường | khoảng 3,6 triệu (tổng chi tiêu của người ở riêng là 6,9 triệu, phần chênh chủ yếu là tiền nhà) |
| **Chi**, năm 1 | Nhà ở quê khó khăn, gia đình gửi 500.000đ; dạy kèm buổi tối | Thu nhập 1,0–1,1 triệu, **thấp hơn mức phổ biến** (có chủ ý: sinh viên năm 1, gia đình khó khăn là nhóm dễ bị lừa vay online); ăn uống khoảng 68% | khoảng 1,7 triệu |

Các con số trong bảng được **kiểm tra tự động** trong `tests/test_personas.py`, nhóm test "anchored to the public survey". Sửa thông số persona mà vượt khỏi khoảng của khảo sát thì test báo lỗi.

## 4. Những gì tự đặt (không có nguồn)

- Hóa đơn điện thoại (80.000–120.000đ) và điện nước (150.000–280.000đ) mỗi tháng.
- Số lần giao dịch mỗi tháng (khoảng 18 lần ăn uống, 6 lần đi lại, 3 lần giải trí, 3 lần mua sắm) và giờ giao dịch.
- Thói quen nạp heo đất.
- Các chỉ số của kịch bản demo (bảng 3.9 trong implementation_plan.md): An đủ điều kiện, Bình có 2/6 tháng chi nhiều hơn thu và 1 hóa đơn trễ, Chi không có hóa đơn trễ.

Nên nói thẳng điều này khi thuyết trình: *persona được dựng để minh họa kịch bản, mức tiền được neo theo khảo sát công khai; con số đánh giá model đến từ dữ liệu thật.*
