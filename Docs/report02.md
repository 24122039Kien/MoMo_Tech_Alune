# REPORT 02 — Backend: session, chat, hành động A–D, thang thoát (29/11/2026)

> Người viết: Kiên (Backend & LLM), làm cùng Claude Code.
> Người đọc: Tu, Tài và Mentor.
> Nhánh: `feat/kien/session-chat-actions` (10 commit, chưa merge vào `main`).
> Tiếp theo [report01.md](report01.md).

---

## Tóm tắt

| | |
|---|---|
| Đã kéo về | `main` mới nhất (`ed4112c`): ML toolbox thật, Scam Guard 3 tầng, 42 câu eval của Tu. Nhánh `feat/tai/frontend-ui` (11 commit) đã kéo về để theo dõi, **chưa merge** |
| Đã làm | Toàn bộ phần backend của Kiên trong decisions_2811.md mục 3 (ngày 28–30/11), trừ deploy |
| API mới | 14 endpoint: session, ví, giao dịch, bằng chứng, chat, credit, plan, scam check, 4 endpoint hành động |
| Test | **316/316 pass** (thêm 55 test mới), ruff sạch, web vẫn `tsc` + `next build` được với type mới |
| Chưa làm | Deploy (cần người thật đăng ký AWS); thử với API key thật |

---

## 1. Kiểm tra GitHub (29/11)

| Nhánh | Trạng thái |
|---|---|
| `main` | Có các PR #4 → #8 của Tu (từ lần merge 27/11 tới nay: 43 commit của Tu, 15 merge). Đã pull, local ngang với GitHub |
| `feat/tai/frontend-ui` | 11 commit mới chưa merge. Đã tạo nhánh local theo dõi. **Không merge** vì là việc đang làm của Tài |
| Các nhánh khác | Không còn gì chưa merge |

---

## 2. Bám tài liệu: vì sao không viết lại bằng LangGraph

Yêu cầu là làm đúng plan.md, implementation_plan.md và flows.md. Nếu plan nói LangGraph thì phải dùng LangGraph. Mình đã đọc lại cả ba file, và file chốt mới nhất:

| Tài liệu | Nói gì về LangGraph |
|---|---|
| **decisions_2811.md** (dòng 5: *"File này ưu tiên hơn plan.md và implementation_plan.md nếu mâu thuẫn"*) | Mục 1, dòng **"Cắt"**: *"Viết lại graph bằng LangGraph"*. Mục 2.1: *"Giữ graph của Kiên"* |
| implementation_plan.md 13.2 | *"Fan-out SONG SONG (asyncio.gather / LangGraph Send)"*: cách nào cũng được |
| plan.md | Không nhắc LangGraph |
| flows.md | Không nhắc LangGraph; mô tả đúng graph hiện tại |
| answer.md mục 2 (24/11, bản cũ hơn) | Đề xuất LangGraph, sau đó bị decisions_2811 cắt |

**Kết luận:** tài liệu có thứ tự ưu tiên cao nhất đã **chủ động cắt** LangGraph, nên mình **không** viết lại. Mọi chỗ khác mình làm đúng như tài liệu ghi, không thay bằng cách đơn giản hơn. Ví dụ:
- DB dùng **SQLAlchemy 2 + Alembic** như answer.md mục 7 đã chốt. Mình không lưu session trong bộ nhớ hay dùng dict cho nhanh.
- Postgres có driver sẵn (`psycopg`) để deploy.
- Luật A–D nằm trong file **`policy.yaml`** như decisions 2.2 yêu cầu, không viết cứng trong code.

---

## 3. Việc đã làm, đối chiếu với tài liệu

| Yêu cầu | Nguồn | Đã làm |
|---|---|---|
| Session + `/api/chat` | decisions mục 1 (P0), 28–29/11 | ✅ |
| Sửa schema: `pending_action`, `meta.exit`, `meta.steps` | decisions 2.2 | ✅ (chỉ **thêm**, không đổi trường cũ) |
| Thang thoát 6 lối ra, tự sửa **tối đa 2 lần**, dừng sớm nếu không giảm lỗi | decisions 2.1, flows 7 | ✅ |
| Mức tự chủ A–D, `policy.yaml`, `POST /api/actions/{id}/confirm`, xếp mức lại khi xác nhận, mỗi `action_id` dùng 1 lần, hết hạn sau 5 phút | decisions 2.2, flows 9 | ✅ |
| Session 2 giờ, lớp phủ riêng mỗi session, reset | flows 11 | ✅ |
| Ví, giao dịch (lọc, phân trang), bằng chứng có giao dịch gốc | implementation_plan 3.6 | ✅ |
| Credit, plan, scam check | implementation_plan 3.6, flows 10 | ✅ (dùng Scam Guard 3 tầng của Tu) |
| Lỗi theo một dạng chuẩn, kể cả lỗi dữ liệu đầu vào | flows AP-01, AP-07 | ✅ |
| Đọc tiền viết tắt và viết bằng chữ ("1tr8", "một triệu rưỡi") | flows RT-08, RT-09 | ✅ |
| Deploy | decisions 2.7 | ⏳ cần người thật đăng ký AWS (decisions mục 4) |

---

## 4. Thiết kế chính

### 4.1 Session và lớp phủ
- Chọn persona → `POST /api/session` → trả **Bearer token** ngẫu nhiên. DB chỉ lưu **sha256 của token**, nên lộ DB không lộ token dùng được.
- Mọi endpoint khác lấy `user_id` **từ token**, không bao giờ từ client. Header `X-User-Id` bị bỏ qua (có test AP-02).
- Dữ liệu gốc của persona (Tu sinh trong `alune/ml/datagen`) **không bao giờ bị ghi**. Hành động của mỗi session là `session_events` (lớp phủ). Hai giám khảo dùng chung persona Bình không thấy hành động của nhau (AP-03). Reset là xóa lớp phủ (AP-04).

### 4.2 Bảng DB (SQLAlchemy 2 + Alembic, migration `0001`)

| Bảng | Dùng cho |
|---|---|
| `sessions` | token (hash), persona, hạn 2 giờ |
| `session_events` | chuyển tiền, nạp heo, trả góp, kết quả kiểm tra lừa đảo |
| `actions` | hành động chờ xác nhận, mức, trạng thái, mã xác nhận, hạn hoàn tác |
| `conversations` | nhớ câu hỏi đang chờ giá (lối ra `clarify`) |
| `evidence` | bằng chứng của các câu trả lời, cho drawer `/api/evidence/{id}` |

- App tự chạy migration khi khởi động (`DB_AUTO_MIGRATE=1`).
- Có test kiểm tra **migration khớp đúng với model**, nên không thể thêm cột mà quên migration.
- **Một lỗi đã sửa:** SQLite không lưu múi giờ, nên giờ Việt Nam bị đọc lại như giờ UTC, lệch 7 tiếng (hết hạn, đếm ngược và hoàn tác đều sai). Giờ mọi cột thời gian lưu bằng UTC và đọc ra có múi giờ, chạy đúng trên cả SQLite lẫn Postgres.

### 4.3 Mức tự chủ A–D (`alune/policy.yaml` + `alune/policy.py`)

| Mức | Điều kiện (đọc từ `policy.yaml`) | Xử lý |
|---|---|---|
| A | Nạp heo của chính mình ≤ 200.000đ | Người dùng tự bấm thì làm luôn; Hoàn tác trong 10 giây |
| B | Chuyển cho người đã từng nhận ≤ 2.000.000đ; trả góp trong hạn mức | Thẻ xác nhận 1 chạm |
| C | Người nhận lần đầu; > 3 lần mức chuyển thường lệ; scam `medium` | Bắt buộc lý do + đếm ngược 10 giây + mã xác nhận giả lập; **backend kiểm cả ba** |
| D | Scam `high`; tài khoản bị báo cáo; **tài khoản xuất hiện trong tin lừa đảo vừa kiểm tra**; phương án trả góp không hợp lệ | Chặn, kèm hotline, không có nút tiếp tục |

Nguyên tắc đã cài:
- **Trợ lý chỉ đề xuất.** Hành động do chat tạo (`origin = assistant`) luôn chờ xác nhận, kể cả mức A. Chỉ khi chính người dùng bấm thì mức A mới chạy ngay.
- **Khi xác nhận, backend xếp mức lại từ đầu**, từ yêu cầu đã lưu và trạng thái lúc đó. Ví dụ AC-08: đề xuất chuyển ở mức C, rồi người dùng kiểm tra một tin lừa đảo có chính số tài khoản đó, thì lúc xác nhận bị chặn ở mức D. Gửi `"level": "A"` lên cũng vô ích.
- **Mỗi `action_id` dùng 1 lần:** chuyển sang `done` bằng câu `UPDATE ... WHERE status = 'pending'` có điều kiện, nên 2 lần xác nhận cùng lúc cũng chỉ trừ tiền 1 lần (AC-06).
- Hết hạn sau 5 phút (AC-07); không phải chủ thì 403 (AC-09); không đủ số dư thì 422.

### 4.4 Thang thoát của graph (decisions 2.1)

| `meta.exit` | Khi nào |
|---|---|
| `answered` | Verifier (và judge, nếu bật) qua ngay |
| `revised` | Qua sau 1–2 lần sửa |
| `partial` | Bỏ block sai, giữ block đúng |
| `clarify` | Muốn mua mà chưa nói giá; câu sau trả lời "15 triệu" thì backend tự ghép lại câu hỏi (nhớ 10 phút) |
| `template` | LLM lỗi, hết ngân sách, hoặc không còn block đúng |
| `handoff` | Scam `high` (tự thêm hotline) hoặc câu ngoài phạm vi |

- **Tự sửa:** tối đa 2 lần; dừng ngay nếu lần sửa không giảm số lỗi; bản đã sửa cũng phải qua judge.
- **Hạn chót cả lượt:** router, sub-agent, composer và judge đều bị cắt theo `TURN_DEADLINE_S`, nên lượt chat luôn có câu trả lời trước 25 giây (AG-10).
- `meta.steps` có tên bước, trạng thái và thời gian, để bảng "Cách Alune hoạt động" của Tài hiển thị.
- **Chat đề xuất hành động:**
  - An được đề xuất **trả góp 3 kỳ ở mức B**;
  - Bình được đề xuất **nạp heo theo kế hoạch tích lũy**;
  - Chi thì không có đề xuất nào, chỉ có hotline.

### 4.5 Bảng API

| Method | Path | Ghi chú |
|---|---|---|
| GET | `/api/personas` | Không cần token |
| POST | `/api/session` | `{persona_id}` → `{token, expires_at, persona}` |
| POST | `/api/session/reset` | Xóa lớp phủ |
| GET | `/api/wallet` | Số dư, heo đất, hóa đơn sắp tới (đã cộng lớp phủ) |
| GET | `/api/transactions` | `?category&from&to&limit&cursor` |
| GET | `/api/evidence/{id}` | Bằng chứng + giao dịch gốc |
| POST | `/api/chat` | `ChatResponse` + `pending_action` |
| GET | `/api/credit` | Bậc + lộ trình lên bậc kế tiếp |
| POST | `/api/plan` | `{amount, item}` → quyết định + phương án |
| POST | `/api/scam/check` | Scam Guard 3 tầng; ghi lại tài khoản trong tin lừa đảo |
| POST | `/api/actions` | Người dùng tự tạo hành động |
| POST | `/api/actions/{id}/confirm` | `{reason_vi?, confirm_code?}` |
| POST | `/api/actions/{id}/cancel` | |
| POST | `/api/actions/{id}/undo` | Chỉ mức A, trong 10 giây |

---

## 5. Kiểm tra

| Kiểm tra | Kết quả |
|---|---|
| `pytest` toàn bộ backend | **316 passed** |
| `ruff check`, `ruff format --check` | Sạch |
| Sinh lại `openapi.json` + `types.gen.ts` | Đã commit cùng PR (theo luật decisions mục 3) |
| Web trên `main` với type mới | `tsc --noEmit` pass, `next build` pass |
| Wheel (Docker cài kiểu này) | Có đủ `policy.yaml`, migration, mẫu migration |
| Chạy thử toàn luồng qua HTTP trên SQLite tạm | Session → ví → chat → bằng chứng → xác nhận → nạp heo → hoàn tác → chặn D → reset đều đúng |

**55 test mới**, theo đúng ID trong flows.md mục 14 (đã cập nhật cột "Có chưa" thành ✅):
- **AP-01, 02, 03, 04, 07:** token, user lấy từ phiên, lớp phủ riêng, reset, tin nhắn quá dài.
- **AC-01 → AC-09:** đủ 9 kịch bản mức A–D.
- **AG-05, AG-06, AG-10:** tool ngoài danh sách bị từ chối; tool gọi trùng chỉ chạy 1 lần; trả lời trước hạn chót.
- **VR-07, VR-10, JG-07, RT-08, RT-09, AP-08:** recommendation trái quyết định; % so với tỷ lệ; judge lỗi không chặn câu trả lời; tiền viết tắt và viết bằng chữ; prompt injection không đổi quyết định.
- Đủ 6 lối ra, 2 lần sửa, dừng sớm, bảng policy 11 trường hợp, migration khớp model.

Một test cũ được sửa theo luật mới: judge giờ chấm cả bản đã sửa, nên được gọi 2 lần thay vì 1.

---

## 6. Những điều nhóm cần biết

1. **Tài:** frontend trên nhánh `feat/tai/frontend-ui` đang giả lập ví và lớp phủ bằng `localStorage`, và gọi API bằng header `X-User-Id`. Backend bây giờ đã có thật theo hợp đồng. Khi chuyển sang, Tài cần:
   - gọi `POST /api/session`, giữ `token`, gửi `Authorization: Bearer <token>` cho mọi request;
   - đổi `/api/credit/readiness` thành **`/api/credit`** (đúng mục 3.6);
   - **bỏ file `backend/alune/routers/assistant.py` trong nhánh của Tài** khi merge `main`, vì nó trùng tên với file mới của mình và trùng cả `/api/chat`, `/api/plan`, `/api/scam/check`;
   - dùng `pending_action` và `/api/actions/{id}/confirm` cho thẻ xác nhận A–D, thay cho lớp phủ trên trình duyệt.
2. **`MAX_CONCURRENT_CHATS` mặc định là 3** (theo cấu hình Render của Tài, đã merge ngày 28/11), không phải 10.
3. **Dữ liệu persona chưa có khoản chuyển cho cá nhân nào**, nên mọi người nhận lần đầu đều ở mức C. Muốn demo mức B thì chuyển 2 lần cho cùng một người. Tu có thể thêm vài khoản chuyển cho bạn bè vào dữ liệu sinh nếu muốn demo B ngay từ đầu.
4. **Trả góp** chỉ được ghi nhận (mô phỏng), không trừ số dư ngay, vì trả góp trả theo tháng.
5. **Hotline:** chỉ ghi "tổng đài chính thức của ví hoặc ngân hàng" và **113** (công an), không bịa số tổng đài nào khác. Câu chữ sửa được trong `policy.yaml`.
6. `.venv` của máy Kiên trước đó thiếu numpy, lightgbm và scikit-learn (thư viện Tu thêm), nên 1 file test ML không chạy. Đã cài đủ theo `requirements-lock.txt`. Ai gặp lỗi tương tự thì chạy `pip install -c requirements-lock.txt -e ".[dev]"`.
7. Bộ đếm rate limit của Tài là biến dùng chung cấp module, nên test gửi nhiều request có thể làm test khác bị 429. Test của mình tự dùng bộ đếm riêng và không sửa code của Tài. Có thể cân nhắc đưa bộ đếm vào trong instance của middleware.

---

## 7. Việc tiếp theo

| Ưu tiên | Việc | Người |
|---|---|---|
| 1 | **Deploy** (AWS Free plan hoặc Render Starter); hạn chót tối 30/11 phải có URL thật (decisions 2.7) | Kiên, cần 1 người đăng ký AWS |
| 2 | Tài nối frontend vào API thật (mục 6.1) | Tài |
| 3 | Chạy thử với API key thật, mỗi provider 1 câu (GW-10); thêm giá Gemini vào `llm_providers.yaml` | Kiên |
| 4 | Load test 10 và 30 người chat cùng lúc (PF-01, PF-02) | Kiên |
| 5 | README kỹ thuật, khai báo công cụ AI (02/12) | Kiên |

## Phụ lục: công cụ AI đã dùng
- **Claude Code** (Anthropic): đọc tài liệu, viết code, test và báo cáo này. Kiên đã chạy toàn bộ test và đọc lại trước khi commit.
