# Chia việc 02/12 → 03/12 (3 người, song song)

Hạn cứng: **18:00 ngày 03/12 không merge, không deploy** (luật cuộc thi 31.4); nộp 23:59:59 ngày 03/12. Mục tiêu: mọi PR vào `main` trước **tối 02/12 tới sáng 03/12**, chiều 03/12 chỉ test, deploy, quay video, nộp.
Nhánh `feat/` vẫn được dùng dù đang trong giai đoạn đóng băng của `git-conventions.md` (cả nhóm đã đồng ý bỏ qua, riêng mốc 18:00 03/12 thì không).
Danh sách đầy đủ việc đã bàn: [ghi_chu_tu_02_12.md](ghi_chu_tu_02_12.md). Việc cũ: [backlog.md](backlog.md).

## 1. Luật chơi để không đạp chân nhau

1. **Chia theo file, không chia theo tính năng.** Mỗi file dưới đây có một chủ; người khác muốn sửa thì nhắn chủ.

   | File | Chủ |
   |---|---|
   | `web/app/(app)/chat/page.tsx` và các trang web | Tài |
   | `llm/composer`, prompt, `llm/providers/gateway.py`, `receipts.py` | Kiên |
   | `policy.py`, `actions.py`, `sessions.py`, `records.py`, `pin.py` | Tú (đã sửa ở PR 16) |
   | `ml/**`, module `insights/` mới, `voice_records.py` | Tú |
   | `wallet.py`, `models.py`, migration | Không ai sửa, trừ khi làm C1 (xem mục 5) |

2. **`schemas.py`, `web/lib/openapi.json`, `web/lib/types.gen.ts` là điểm nóng.** Merge **từng PR một**. Người merge sau: `git merge origin/main`, chạy `python scripts/export_openapi.py` rồi `npm run gen:types`, commit hai file sinh ra.
3. Mỗi PR dưới 400 dòng (file sinh ra và file dữ liệu không tính). Nhánh `<type>/<member>/<feature>`, commit `type(scope): mô tả`, không dòng AI co-author.
4. Trước khi mở PR: `ruff check . && ruff format --check . && pytest -q` (backend), `npm run lint && npm run typecheck && npm test` (web).
5. Báo trong nhóm khi mở PR và khi merge. Không merge PR của người khác nếu họ chưa nói đồng ý.

## 2. Phần việc từng người (làm theo thứ tự)

### Tú (ML, dữ liệu, luật tiền)
| # | Việc | Ghi chú |
|---|---|---|
| T1 | Push và mở PR `feat/tu/category-model` | Đã commit, test qua. Cần Kiên hoặc Tài đọc qua |
| T2 | **Chốt schema `insights`** (dự báo cuối tháng, khoản bất thường, câu giải thích) và đưa Tài **file JSON mẫu** | Trong 30 phút đầu; Tài cần nó để vẽ biểu đồ |
| T3 | **Voice chuyển cho nhiều người** (2–5): mỗi người một action, **không đổi luật nào**, y như chuyển riêng từng người | **Backend xong**, PR #22 (đã bỏ luật "tổng cả lượt": nó làm chuyển một câu khó hơn chuyển hai lần riêng). Còn giao diện (W3) |
| T4 | Module `insights/`: dự báo cuối tháng, khoản bất thường, giải thích dễ hiểu (nấc 2 và 3) | Dùng thống kê, test biên |
| T5 | Gán nhãn tay 50 câu cho model danh mục (cả nhóm làm, mục 4) | |
| T6 | Cập nhật `ARCHITECTURE.md` sau khi PR refactor của Kiên vào `main` | D21 đã xong, thêm khóa phiên và `ml/category` |

### Kiên (backend, LLM, deploy)
| # | Việc | Ghi chú |
|---|---|---|
| K1 | **Sửa kế hoạch cho câu "mua laptop 50 triệu"** trong phần soạn trả lời: một kết luận, kế hoạch 3 bước có mốc thời gian, phương án khác để sau "Xem phương án khác". Không còn chuỗi như "1563% thu nhập min". Không trả khối "ghi sổ giao dịch" cho một khoản chưa mua | Thống nhất với Tài định dạng trả về (mục 3) |
| K2 | **Chuyển tiền từ ảnh hoặc tin nhắn** (kiểu Cake): LLM vision qua gateway điền ngân hàng, số tài khoản, số tiền, nội dung; tạo action chờ xác nhận; đi qua Scam Guard và bậc A–D như mọi action | Không bao giờ tự chuyển |
| K3 | Tách PR refactor `refactor/kien/tech-debt` thành 3 phần (backend, web, deploy) | Hiện 70 file, +3.872/-1.524 dòng |
| K4 | Deploy và smoke test; kiểm một lượt chat thật sau khi tách `gateway.chat` | Cấu hình prod giờ từ chối cấu hình yếu, kiểm biến môi trường trên Render |

### Tài (web)
| # | Việc | Ghi chú |
|---|---|---|
| W1 | **Dọn chat**: bỏ "(Mức A)", "Bậc T1 · 642 điểm" khỏi giao diện thường (đưa vào "Chi tiết kỹ thuật" có thể mở), bỏ thẻ ghi sổ khi người dùng mới hỏi mua, thêm nút "Xem phương án khác" | Việc thuần giao diện, làm ngay |
| W2 | **Trang biểu đồ phân tích**: chi theo danh mục, đường chi lũy kế so với dự báo, khoản bất thường | Làm trên JSON mẫu của Tú (T2) |
| W3 | Giao diện **tải ảnh chuyển khoản** (K2) và **màn xác nhận hai người nhận** bằng vân tay mô phỏng (T3) | Chờ hợp đồng API của Kiên và Tú |
| W4 | Thêm test web cho phần mới (`npm test` đã có trong CI) | |

## 3. Hợp đồng phải thống nhất trước (15 đến 30 phút đầu)

- **Kế hoạch (K1 ↔ W1):** Kiên trả `plan` có: `summary_vi` (một câu kết luận), `steps[]` (mỗi bước: `text_vi`, `when`), `alternatives[]` (mỗi phương án: tên, một câu mô tả, `affordable`). Tài chỉ render, không tự tính số.
- **Insights (T2 ↔ W2):** Tú chốt, đưa file JSON mẫu vào `web/tests/fixtures/` hoặc gửi trong nhóm; mọi con số kèm khoảng "7 trên 10 khả năng".
- **Chuyển nhiều người (T3 ↔ W3), đã chốt, có trong PR #22:**
  1. `POST /api/voice/parse-many` `{text}` trả `VoiceBatchDraft`: `transfers[]` (mỗi phần tử là `VoiceDraft` như `/voice/parse`: `amount`, `recipient_name`, `recipient_account`, `note`, `known_contact`, `missing`...), `total` (null khi còn khoản thiếu số tiền), `issue_vi` (có khi không điền gì: người dùng từ chối, quá 5 người, không hiểu), `readback_vi`, `spoken_vi`. Một người thì `transfers` có đúng một phần tử.
  2. Người dùng kiểm tra rồi web gọi `POST /api/actions/batch` `{transfers: [ActionRequest, ...]}` (2–5 khoản, đều là `transfer`). Trả `PendingAction[]`, mỗi cái có `params.batch_id`. Tất cả hoặc không gì: một khoản lỗi thì không khoản nào được tạo. Lỗi hay gặp: `insufficient_balance` (tổng lớn hơn số dư), `missing_recipient`, `not_a_transfer` (đều 422).
  3. Mỗi người xác nhận riêng bằng `POST /api/actions/{id}/confirm` như chuyển lẻ: bậc nào thì cần đúng thứ đó (B: PIN; C: PIN, lý do, đếm ngược, mã). **Mỗi người là một giao dịch riêng**: người thứ hai lỗi thì người thứ nhất vẫn xong, người thứ hai không trừ gì; web hiện kết quả từng người.
  4. "Vân tay" là bước giao diện mô phỏng; server không kiểm được nó và vẫn cần PIN ở mỗi lần confirm. Đề xuất: hỏi PIN một lần cho cả lượt, giữ trong bộ nhớ của trang trong lúc xác nhận, xóa ngay sau đó, không lưu `localStorage`.
  5. Chưa có luật cộng dồn theo thời gian: chuyển hai câu riêng hay một câu đều xét từng khoản như nhau.
- **Chuyển từ ảnh (K2 ↔ W3):** một endpoint nhận ảnh hoặc văn bản, trả `ActionResponse` đang chờ xác nhận, kèm các trường AI đọc được và độ tin cậy từng trường để web hiện cho người dùng sửa.

## 4. Việc cả nhóm làm cùng

- **Gán nhãn tay cho model danh mục**: mỗi người viết 50 ghi chú chi tiêu theo cách mình hay ghi (không xem `backend/data/category/`), gán nhãn trong 9 danh mục, gửi Tú. Khoảng 15 phút mỗi người.
- Đọc qua PR của nhau trước khi merge (trừ khi hết giờ).
- **Chiều 03/12 trước 18:00:** deploy, smoke test, quay video, nộp. README còn ghi "baseline" và `submission/` còn trống: việc này cần có chủ, đề xuất Tú viết README, Tài quay video, Kiên lo deploy và file nén.

## 5. Việc có thể cắt nếu thiếu thời gian

| Việc | Quyết định |
|---|---|
| Chuyển giao dịch persona vào database (C1) | Chỉ làm nếu **Kiên** còn thời gian, làm riêng và cuối cùng; trong lúc đó không ai đụng `wallet.py`. Không kịp thì ghi là hướng phát triển |
| Tiệm giặt ủi theo vị trí, nối API MoMo, tài khoản tự tạo vào database | Cắt khỏi cuộc thi (lý do trong ghi chú) |
| Tổng kết tuần, giọng điệu kiểu Cleo, heo đất có kế hoạch | Làm sau cùng, sau khi K1 và T4 xong |

## 6. Thứ tự merge gợi ý

1. T1 (model, ít xung đột) và PR docs này.
2. W1 (dọn chat, chỉ web).
3. K3 (refactor tách nhỏ), mỗi phần một lần.
4. K1, rồi T3 và K2 (đều đụng `schemas.py`: từng cái một).
5. T4 và W2.
6. Từ 12:00 ngày 03/12: chỉ sửa lỗi; sau 18:00 không đụng `main`.
