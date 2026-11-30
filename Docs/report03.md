# REPORT 03 — Gộp toàn bộ nhánh vào `main` (30/11/2026)

> Người viết: Kiên (làm cùng Claude Code).
> Người đọc: Tu, Tài và Mentor.
> Tiếp theo [report02.md](report02.md). Theo yêu cầu, đợt này **merge thẳng vào `main`, không qua PR**.

---

## Tóm tắt

| | |
|---|---|
| `main` trước khi gộp | `586187f` |
| `main` sau khi gộp | **`aaca695`**, đã push |
| Số nhánh đã gộp | 5 (+ 2 commit Tài đẩy thêm trong lúc gộp) |
| Commit mới vào `main` | 30 commit không tính merge: Kiên 14, Tu 10, Tài 6 |
| Thay đổi | 80 file, +13.136 / −1.618 dòng (khoảng một nửa là 2 file hợp đồng sinh tự động) |
| Conflict | 10 đoạn trong 2 file code (`assistant.py`, `transfer/page.tsx`) + 2 file hợp đồng sinh tự động; đã xử lý hết |
| Kiểm tra | Backend **460/460 test pass**, ruff sạch, hợp đồng không lệch; web ESLint, `tsc`, `next build` pass; không lọt secret |
| Nhánh còn chưa merge | **Không còn** |

---

## 1. Đã gộp những gì

Thứ tự gộp theo quan hệ giữa các nhánh: 3 nhánh của Tu được xây nối tiếp trên nhánh của Kiên, nên nhánh của Kiên phải vào trước.

```
main ── session-chat-actions (Kiên) ── action-pin (Tu) ── voice-transfer (Tu) ── voice-records (Tu)
   └── frontend-ui (Tài)
```

| Thứ tự | Nhánh | Người | Chức năng chính |
|---|---|---|---|
| 1 | `feat/kien/session-chat-actions` | Kiên | Session theo persona (Bearer token), DB (SQLAlchemy + Alembic), ví có lớp phủ theo session, `/api/chat` có 6 lối ra và tự sửa 2 lần, mức A–D + `/api/actions`, đọc tiền viết tắt và viết bằng chữ. Chi tiết: [report02.md](report02.md) |
| 2 | `feat/tu/action-pin` | Tu | **PIN demo** khi xác nhận mức B và C; trang chuyển tiền xác nhận trên server bằng bàn phím PIN |
| 3 | `feat/tu/voice-transfer` | Tu | **Chuyển tiền bằng giọng nói**: đọc câu lệnh thành bản nháp, hỏi lại nếu chưa nghe đủ số tiền, đọc lại để xác nhận (VieNeu-TTS, dự phòng bằng giọng của trình duyệt) |
| 4 | `feat/tu/voice-records` | Tu | **Ghi chi tiêu bằng giọng nói**, trả lời câu hỏi về tiền, lưu ghi chép trên server; tách bộ đếm rate limit của chat riêng và gửi CORS cả khi trả 429 |
| 5 | `feat/tai/frontend-ui` | Tài | Nối trả góp, nạp heo, PIN hồ sơ vào `/api/actions`; Subscription Tracker; sửa hiển thị phương án, ngân sách; ẩn dòng `tools_called` và độ trễ trong chat |

Trước đợt này, `main` đã có sẵn các commit Tài merge trực tiếp ngày 29/11: quét hóa đơn bằng Gemini Vision, nhắc nhở, ngân sách, xuất CSV/PDF, chuông thông báo.

---

## 2. Conflict và cách xử lý

| Nhánh | File | Vấn đề | Cách xử lý |
|---|---|---|---|
| session-chat-actions | `backend/alune/routers/assistant.py` | Trên `main`, Tài đã sửa router cũ (header `X-User-Id`) và thêm **quét hóa đơn** (`/api/receipt/scan`) vào cùng file | Giữ toàn bộ phần quét hóa đơn. Các endpoint chat, plan, credit, credit/readiness, scam dùng **session**. Giữ bản sửa của Tài: Scam Guard **chỉ quét nội dung tin nhắn**, không quét tên người nhận (trước đó gây báo nhầm) |
| | | `/api/receipt/scan` không cần đăng nhập mà mỗi lần gọi tốn tiền Gemini | Thêm yêu cầu session. Web gọi qua `apiPost`, nên vẫn tự gửi token |
| | `web/lib/types.gen.ts` | Hai bên cùng sinh lại | Sinh lại từ backend sau khi gộp |
| action-pin | `assistant.py` | Ngắt dòng khác nhau | Lấy bản của Tu (đã ngắt dòng đúng chuẩn), giữ đủ import cho quét hóa đơn |
| | `web/app/(app)/transfer/page.tsx` | **Tài** xếp mức A–D ngay trên trình duyệt; **Tu** để server xếp mức qua `/api/actions` nhưng lại quét chuỗi "chuyển vào STK …", mà chính chuỗi này khớp luật lừa đảo nên lần chuyển nào cũng bị báo nhầm | Lấy luồng **server xếp mức** của Tu (đúng decisions_2811 mục 2.2: backend xếp mức, không tin frontend) + cách quét **chỉ nội dung tin nhắn** của Tài |
| voice-transfer | `assistant.py`, `transfer/page.tsx` | Tu cũng đã tự sửa đúng lỗi báo nhầm trên; hai bên chỉ khác chú thích, docstring | Lấy docstring của Tu, giữ chú thích hiện tại |
| voice-records | `transfer/page.tsx` | Tu truyền thêm `user_id` vào kiểm tra lừa đảo | Lấy bản của Tu |
| frontend-ui | (không có) | | Merge thẳng, kể cả 2 commit Tài đẩy thêm lúc 17:57 và 18:07 |

**Nguyên tắc chung:** khi hai bên làm cùng một việc, chọn bản đúng với tài liệu chốt (`decisions_2811.md`, `flows.md`). Bản sửa lỗi của ai thì giữ lại, dù code xung quanh lấy từ bên kia. `openapi.json` và `types.gen.ts` luôn được sinh lại từ backend, không sửa tay.

---

## 3. Kiểm tra sau khi gộp

| Kiểm tra | Kết quả |
|---|---|
| Cài thư viện backend theo `requirements-lock.txt` | Đủ, không xung đột |
| `ruff check`, `ruff format --check` | Sạch (123 file) |
| `pytest` toàn bộ backend | **460 passed** |
| Sinh lại `openapi.json` / `types.gen.ts` | Không lệch so với bản đã commit |
| Web: ESLint, `tsc --noEmit`, `next build` | Đều pass |
| Quét secret trong phần thay đổi | Không có `.env`, `kaggle.json`, `.db`, hay chuỗi giống API key |

**Đã sửa thêm:** trước đợt này, `assistant.py` trên `main` có **4 lỗi ruff** (dòng quá dài), nên job lint của CI trên `main` đang đỏ. Bản gộp đã sạch.

---

## 4. Những điều nhóm cần biết

1. **Đợt này bỏ qua PR và review.** `main` thay đổi không qua người duyệt, và hook `pre-push` được bỏ qua cho lần push này theo yêu cầu. Nên dành 30 phút ở buổi sync tối để mỗi người lướt phần conflict ở mục 2 liên quan tới mình.
2. **Mọi lời gọi API từ web giờ đều đi qua session.** `web/lib/api.ts` tự xin token theo persona, gửi `Authorization: Bearer`, và xin lại token khi gặp 401. Ai viết hàm gọi API mới thì dùng `apiGet`/`apiPost`, đừng gọi `fetch` trực tiếp.
3. **`/api/receipt/scan` giờ cần session.** Nếu có màn hình gọi bằng `fetch` trần thì sẽ bị 401.
4. **Trang chuyển tiền: mức A–D do server quyết định.** Frontend chỉ hiển thị mức trả về trong `pending_action`, không tự tính lại.
5. Dữ liệu persona chưa có khoản chuyển cho bạn bè nào, nên lần chuyển đầu tiên luôn ở mức C (xem report02 mục 6).

---

## 5. Việc tiếp theo (theo decisions_2811.md)

| Hạn | Việc | Người |
|---|---|---|
| **22:00 30/11** | **Feature freeze** | Cả nhóm |
| **Tối 30/11** | **URL chạy thật** (AWS Free plan, không kịp thì Render Starter); hiện **chưa deploy** | Kiên, cần 1 người đăng ký AWS |
| 01/12 | Chạy E2E 14.12 của flows.md trên link thật; thử API key thật cho từng provider (GW-10) | Kiên, Tu |
| 01/12 | Chạy eval thật, kiểm định judge | Tu |
| 02/12 | README kỹ thuật, khai báo công cụ AI; slide, video, guide | Kiên, Tài |

## Phụ lục: công cụ AI đã dùng
- **Claude Code** (Anthropic): hỗ trợ gộp nhánh, xử lý conflict, chạy kiểm tra và viết báo cáo này. Kiên chịu trách nhiệm cho kết quả gộp.
