# Kiến trúc Alune

| | |
|---|---|
| Phạm vi | Toàn bộ repo: web, backend, AI, Scam Guard, ML, dữ liệu, kiểm thử, CI, triển khai |
| Đối chiếu với | `main` @ `02eabd5` (01/12/2026) |
| Người đọc | Thành viên nhóm, người bảo trì sau này, giám khảo, công cụ AI viết code |
| Cập nhật khi | Thêm hoặc bỏ một module, đổi luật ở mục 3, sửa một mục trong sổ nợ kỹ thuật (mục 16) |

Tài liệu mô tả **code đang có**. Chỗ nào ghi **(đích)** là quy ước muốn đạt mà code chưa theo hết; mọi chỗ lệch được ghi trong mục 16.

## Mục lục

1. [Bối cảnh](#1-bối-cảnh)
2. [Bản đồ repo](#2-bản-đồ-repo)
3. [Luật không được phá](#3-luật-không-được-phá)
4. [Thành phần khi chạy](#4-thành-phần-khi-chạy)
5. [Backend: các lớp](#5-backend-các-lớp)
6. [Backend: luồng xử lý chính](#6-backend-luồng-xử-lý-chính)
7. [Hệ AI: graph, agent, prompt, gateway](#7-hệ-ai-graph-agent-prompt-gateway)
8. [Scam Guard](#8-scam-guard)
9. [ML: từ notebook tới API](#9-ml-từ-notebook-tới-api)
10. [Dữ liệu và trạng thái](#10-dữ-liệu-và-trạng-thái)
11. [Web](#11-web)
12. [Bảo mật](#12-bảo-mật)
13. [Vận hành: cấu hình, log, giới hạn tải](#13-vận-hành-cấu-hình-log-giới-hạn-tải)
14. [Chất lượng: test, eval, CI](#14-chất-lượng-test-eval-ci)
15. [Thêm thứ mới thì đặt ở đâu](#15-thêm-thứ-mới-thì-đặt-ở-đâu)
16. [Sổ nợ kỹ thuật](#16-sổ-nợ-kỹ-thuật)
17. [Tài liệu liên quan và thuật ngữ](#17-tài-liệu-liên-quan-và-thuật-ngữ)

---

## 1. Bối cảnh

Alune là trợ lý tài chính cho sinh viên trong một ví điện tử **demo**. Nó trả lời câu hỏi về tiền của chính người dùng, xét một khoản mua có nên trả góp không, cảnh báo tin nhắn lừa đảo, và **đề xuất** hành động có tiền để người dùng tự xác nhận. Tiền và giao dịch đều là dữ liệu mô phỏng.

```text
  Người dùng (sinh viên, giám khảo)
        │ trình duyệt
        ▼
  ┌─────────────┐   HTTPS + bearer token   ┌──────────────────┐      ┌───────────────────────┐
  │ Web         │ ───────────────────────> │ API (FastAPI)    │ ───> │ Database              │
  │ Next.js 16  │                          │ backend/alune    │      │ SQLite dev / Postgres │
  └─────────────┘                          └──────────────────┘      └───────────────────────┘
        │ localStorage (tài khoản tự tạo,           │
        │ cài đặt, overlay cục bộ)                  ├──> LLM provider (Gemini; Anthropic, OpenAI,
                                                    │    Groq, Ollama khi cấu hình) qua gateway
                                                    └──> LangSmith (tùy chọn, tracing)
```

Hệ thống **không** kết nối ngân hàng, không chuyển tiền thật, không lưu thông tin định danh thật.

## 2. Bản đồ repo

| Thư mục / file | Nội dung | Deploy? | Phụ trách chính |
|---|---|---|---|
| `backend/alune/` | Mã nguồn API | Có (Docker image) | Kiên; ML và eval: Tú |
| `backend/tests/` | 30 file pytest | Không | Cả nhóm |
| `backend/eval/` | Eval agent (`run_eval.py`, `cases.yaml`), benchmark Scam Guard | Không | Tú |
| `backend/data/` | `personas.json` (3 persona demo) và mô tả `PERSONAS.md` | Có (copy vào image) | Tú |
| `backend/scripts/` | `export_openapi.py`, `smoke_test.py`, `build_personas.py` | Không | Kiên, Tú |
| `backend/fixtures/`, `backend/knowledge/` | Đang trống (`.gitkeep`) | Không | |
| `web/` | Ứng dụng Next.js | Có | Tài |
| `notebooks/` | Huấn luyện mô hình tín dụng và phân loại tin lừa đảo; chạy trên Kaggle | Không | Tú |
| `plan_and_report/` | Kế hoạch, quyết định, flow, luật judge, kết quả mô hình, quy ước git | Không | Cả nhóm |
| `Docs/` | Tài liệu tham khảo và báo cáo tiến độ, chỉ đọc | Không | |
| `Design/` | Ghi chú tham khảo thiết kế (NerdWallet, Revolut) | Không | Tài |
| `submission/` | Nơi đặt hồ sơ nộp bài (đang trống) | Không | Cả nhóm |
| `.github/` | CI, kiểm tra bảo mật phụ thuộc, smoke test chạy tay, mẫu PR | | Kiên |
| `.githooks/` | Chặn push lên `main`, kiểm tên nhánh và commit message | | |
| `dev.py` | Chạy backend và web cùng lúc, tự chọn cổng trống | | |

## 3. Luật không được phá

Mỗi luật có một nơi giữ bằng code. Sửa nơi đó cần cả nhóm đồng ý.

| # | Luật | Nơi giữ | Có test |
|---|---|---|---|
| R1 | Con số trong câu trả lời lấy từ code, không lấy từ model; block nào có số phải dẫn evidence khớp | `llm/verifier.py` | Có |
| R2 | Khuyến nghị không được trái quyết định của code và Scam Guard | `llm/verifier.py`, `llm/agents/composer.py` | Có |
| R3 | Trợ lý chỉ đề xuất; tiền chỉ đổi sau khi người dùng xác nhận; lúc xác nhận server xếp mức lại, không tin mức client gửi | `actions.py`, `policy.py`, `policy.yaml` | Có |
| R4 | Mọi node chạy được khi không có LLM; chuỗi provider nào cũng kết thúc bằng `template` | `llm/providers/`, `llm_providers.yaml` | Có |
| R5 | Người dùng xác định bằng token phiên, không bằng dữ liệu client gửi; mọi route `/api` cần phiên, trừ 3 route công khai có lý do | `sessions.py` | `test_route_guards.py` |
| R6 | Chữ người dùng nhập là dữ liệu, không phải lệnh; được bọc trong `<untrusted_data>` trước khi vào prompt | `llm/untrusted.py`, `llm/prompts/__init__.py` | Có |
| R7 | Regex Scam Guard báo mức cao là kết luận cuối; LLM chỉ được nâng mức rủi ro | `scam/guard.py` | Có |
| R8 | Dữ liệu gốc của persona không bao giờ bị ghi; thay đổi của một phiên nằm trong overlay của phiên đó | `wallet.py`, bảng `session_events` | Có |
| R9 | "Hôm nay" của ví demo lấy từ `clock.today()`; phiên, PIN, quota, log dùng giờ thật `clock.now()` | `clock.py`, `DEMO_TODAY` | Có |
| R10 | API key chỉ ở server (`backend/.env`, biến môi trường); không nằm trong `web/`, git hay log | `config.py`, `observability.py` | Một phần |
| R11 | Production từ chối chạy với SQLite hoặc mô hình giả | `config.production_problems()` | Có |

## 4. Thành phần khi chạy

| Thành phần | Công nghệ | Ghi chú |
|---|---|---|
| Web | Next.js 16, React, TypeScript, Tailwind 4, Node 24 | Chạy hoàn toàn ở trình duyệt cho phần lớn màn hình (`"use client"`) |
| API | FastAPI, Python 3.12, uvicorn | `alune/main.py`; 1 worker mặc định |
| Database | SQLAlchemy 2, Alembic | SQLite khi dev và test, Postgres 16 khi deploy và trong CI |
| Orchestration | LangGraph `StateGraph` | `llm/graph/build.py` |
| Mô hình tín dụng | Model Taiwan: LightGBM (5 fold) + calibrator + scorecard | File trong `ml/artifacts/taiwan/` |
| Phân loại tin lừa đảo | scikit-learn 1.6.1 (ghim phiên bản) | `scam/artifacts/` |
| Giọng nói | Mặc định VieNeu (`TTS_ENGINE=vieneu`, cần ~700 MB RAM); chưa cài hoặc lỗi thì dùng giọng trình duyệt | `tts.py` |

**Image Docker** (`backend/Dockerfile`): build 2 tầng, cài bằng `requirements-lock.txt`, chạy bằng user không phải root (uid 10001), có `HEALTHCHECK` gọi `/api/health`, đặt sẵn `APP_ENV=prod` và `ML_IMPL=real`. File không phải Python phải khai báo trong `[tool.setuptools.package-data]` của `pyproject.toml`, nếu không image sẽ thiếu.

**Môi trường deploy**: cấu hình Render, Dockerfile của web và Docker Compose đang nằm trên nhánh `feat/tai/frontend-ui`, **chưa có trên `main`** (xem D13).

## 5. Backend: các lớp

### 5.1 Luật phụ thuộc

**Module chỉ được import module cùng lớp hoặc lớp thấp hơn.** Lớp thấp không biết lớp cao tồn tại.

| Lớp | Tên | Module trong `backend/alune/` |
|---|---|---|
| 5 | HTTP | `main`, `middleware`, `routers/` |
| 4 | Use case | `chat`, `actions`, `transfer_scan`, `voice`, `voice_records`, `keepalive` |
| 3 | Agent | `llm/` trừ `llm/providers/` |
| 2 | Nghiệp vụ | `intent`, `receipts`, `transfer_read`, `vietqr`, `credit_plan`, `purchase_plan`, `spending`, `piggy_goal`, `policy`, `wallet`, `records`, `sessions`, `pin`, `personas`, `scam/`, `ml/`, `demo/`, `voice_amount`, `tts` |
| 1 | Cổng LLM | `llm/providers/` |
| 0 | Nền | `config`, `clock`, `db`, `models`, `migrations/`, `schemas`, `domain/`, `errors`, `sanitize`, `observability`, `concurrency` |

Cổng LLM nằm **dưới** lớp nghiệp vụ vì Scam Guard và quét hóa đơn (tầng 2) được phép gọi model. **Không còn import nào đi ngược chiều**: `tests/test_layers.py` hỏng ngay khi có import mới như vậy.

### 5.2 Vai trò từng module

**Lớp 0, nền**

| Module | Vai trò |
|---|---|
| `config.py` | Cấu hình duy nhất (pydantic-settings), đọc từ biến môi trường; `production_problems()` chặn cấu hình sai khi prod |
| `clock.py` | `now()` giờ thật, `today()` ngày demo, `wallet_now()` ngày demo kèm giờ thật |
| `db.py`, `models.py`, `migrations/` | Engine, session, 5 bảng (mục 10.2), 3 migration Alembic |
| `schemas.py` | Mọi model pydantic của request và response; **là hợp đồng API** |
| `domain/money.py` | Đọc và định dạng số tiền tiếng Việt |
| `domain/text.py` | `normalise`, `fold_vi`: chuẩn hóa và bỏ dấu tiếng Việt cho mọi luật regex |
| `domain/tool_output.py` | `ToolOutput`: dữ liệu và evidence một công cụ trả về |
| `domain/categories.py` | Tên hiển thị của danh mục giao dịch (Việt, Anh) |
| `errors.py` | `AluneError` (mã lỗi, HTTP status) và handler chung |
| `sanitize.py` | Bỏ ký tự vô hình, chuẩn hóa Unicode cho văn bản người dùng |
| `observability.py` | Log một dòng mỗi sự kiện, request id, ẩn trường kỹ thuật khi prod |
| `concurrency.py` | Threadpool cho việc nặng CPU (LightGBM, SHAP) |

**Lớp 1, cổng LLM** (`llm/providers/`): `gateway.py` chạy chuỗi fallback theo role; `keypool.py` xoay nhiều key và ngắt mạch key lỗi; `failures.py` phân loại lỗi (quota, quá tải, timeout) và tính thời gian chờ; `pricing.py` tính chi phí và chặn khi vượt `DAILY_BUDGET_USD`; `openai_compat.py` gọi mọi provider qua API tương thích OpenAI; `registry.py` dựng gateway từ `llm_providers.yaml`.

**Lớp 2, nghiệp vụ**

| Module | Vai trò |
|---|---|
| `intent.py` | Luật bằng code đoán ý tin nhắn (`rules_route`, `Route`): chạy cả khi không có model; router của agent dùng lại để sửa lựa chọn của model |
| `receipts.py` | Ảnh hóa đơn thành bản nháp giao dịch, gọi model qua gateway (role `vision`); không đọc được thì báo lỗi `receipt_unreadable`, không bịa số |
| `credit_plan.py` | `PlanningToolbox`: quyết định trả góp, các phương án trả, Scam Guard; dùng chung cho cả hai toolbox |
| `purchase_plan.py` | Kế hoạch mua trả về trong `ChatResponse.plan`: một kết luận, các bước có mốc ngày, các phương án khác kèm lý do. Tiết kiệm lâu hơn 26 tuần thì hướng sang mẫu rẻ hơn |
| `transfer_read.py` | Đọc ngân hàng, số tài khoản, tên, số tiền, nội dung từ tin nhắn (luật, không cần model; model chỉ điền phần thiếu và không thấy số tài khoản) hoặc từ ảnh (role `vision`), kèm độ tin cậy từng trường |
| `vietqr.py` | Đọc chuỗi VietQR (EMVCo/NAPAS) đã giải mã ở trình duyệt: kiểm CRC-16, lấy BIN → ngân hàng, số tài khoản, số tiền, nội dung; sai CRC, sai định dạng hay không phải VND thì báo lỗi, không đoán. Không có tên người nhận |
| `spending.py` | Trả lời bằng code các câu hỏi về tiền của chính mình: tiêu vào đâu, còn tiêu được bao nhiêu, hóa đơn sắp tới, để dành |
| `piggy_goal.py` | Đọc câu chat kiểu "Tạo quỹ du lịch 5 triệu" thành tên và mục tiêu heo đất (bằng code, không gọi model) |
| `policy.py` + `policy.yaml` | Xếp hành động có tiền vào mức xác nhận A–D; ngưỡng nằm trong YAML |
| `wallet.py` | Ví của một phiên = dữ liệu persona + overlay của phiên |
| `records.py` | Ghi, sửa, xóa giao dịch tự nhập (vào overlay) |
| `sessions.py` | Tạo phiên, băm token, dependency `CurrentSession` |
| `pin.py` | PIN demo: băm scrypt, đếm lần sai, khóa tạm |
| `personas.py` | Nạp `data/personas.json` |
| `scam/` | Scam Guard (mục 8) |
| `ml/` | Mô hình tín dụng (mục 9) |
| `demo/toolbox.py` | `DemoToolbox`: số liệu, điểm và lộ trình cố định khi `ML_IMPL=stub` và trong test của graph. Chế độ thật không phụ thuộc file này |
| `voice_amount.py`, `tts.py` | Đọc số tiền trong câu nói; chọn engine giọng đọc |

**Lớp 3, agent** (`llm/`): xem mục 7.

**Lớp 4, use case**

| Module | Vai trò |
|---|---|
| `chat.py` | Bao quanh graph: chuẩn bị lượt, lưu lịch sử, lưu evidence, biến khuyến nghị thành hành động chờ xác nhận |
| `actions.py` | Vòng đời hành động có tiền: đề xuất, xác nhận, hủy, hoàn tác |
| `transfer_scan.py` | `POST /api/transfer/scan`: ảnh, tin nhắn hoặc `qr_text` (VietQR) → Scam Guard → lệnh chuyển chờ xác nhận (B, C) hoặc bị chặn (D). Rủi ro của tin nhắn gốc lưu trong `params.source_risk` để lúc xác nhận vẫn tính |
| `voice.py`, `voice_records.py` | Câu nói thành bản nháp chuyển tiền hoặc bản nháp giao dịch |
| `keepalive.py` | Ping `/api/health` qua địa chỉ công khai (`RENDER_EXTERNAL_URL`, `KEEPALIVE_URLS`) để gói miễn phí của Render không ngủ |

**Lớp 5, HTTP**: `main.py` dựng app; `middleware.py` (rate limit, request id, header bảo mật); `routers/` gồm `session`, `wallet`, `assistant`, `actions`, `transfer`, `voice`, `meta`.

### 5.3 Quy ước

- **Router mỏng**: đọc request, gọi lớp dưới, trả response. Không viết query hay quy tắc nghiệp vụ trong router (không router nào query database hay gọi provider trực tiếp).
- Việc chặn I/O (database, LightGBM) chạy qua `run_in_threadpool` để không chặn event loop.
- Lỗi nghiệp vụ ném `AluneError(code, status)`; client hiển thị theo `code`, không theo câu chữ.
- Mọi lời gọi LLM đi qua `await get_gateway().chat(role, ChatRequest(...))`.
- Cấu hình đọc qua `get_settings()`, không đọc `os.environ` rải rác. Ngoại lệ có chủ đích: `llm/providers/registry.py` dò các biến `*_API_KEY_n` theo tên trong `llm_providers.yaml`.
- Comment và docstring viết vì sao, không lặp lại code làm gì.

## 6. Backend: luồng xử lý chính

### 6.1 Một request

```text
CORS → header bảo mật → request id → rate limit → router → CurrentSession (token → user)
     → use case / nghiệp vụ → response (lỗi thành JSON qua errors.py)
```

Middleware thêm sau nằm ngoài cùng, nên CORS bọc cả phản hồi 429 và 500.

### 6.2 Một lượt chat (`POST /api/chat`)

1. `chat.prepare`: nếu lượt trước hỏi lại để làm rõ, ghép câu trả lời vào câu hỏi đó.
2. `chat.answer_spending`: `spending.py` thử trả lời bằng code. Được thì lưu lượt và trả về, **không gọi model**.
3. `chat.contextualize`: câu hỏi nối tiếp ("thế còn…") mượn chủ đề câu trước.
4. Graph chạy (mục 7.1), kết thúc ở một trong sáu lối ra: `answered`, `revised`, `partial`, `clarify`, `template`, `handoff`.
5. `chat.finish`: lưu evidence cho `GET /api/evidence/{id}`, ghi tin lừa đảo đã thấy, biến khuyến nghị thành hành động chờ xác nhận.
6. `chat.remember_turn`: lưu lượt vào lịch sử hội thoại.

### 6.3 Hành động có tiền

```text
đề xuất (assistant hoặc người dùng) → xếp mức A–D theo policy.yaml → pending (hết hạn sau 5 phút)
   A: chạy ngay, hoàn tác được trong 10 giây
   B: cần PIN
   C: cần lý do, đếm ngược 10 giây, mã xác nhận, PIN
   D: chặn (ví dụ rủi ro lừa đảo cao)
xác nhận → xếp mức LẠI từ yêu cầu đã lưu và trạng thái hiện tại → kiểm PIN → UPDATE có điều kiện
   (mỗi action id chỉ dùng được một lần) → ghi session_event
```

### 6.4 Bản đồ API

| Router | Endpoint |
|---|---|
| `meta` | `GET /api/health` (công khai) |
| `session` | `GET /api/personas` (công khai), `POST /api/session` (công khai), `POST /api/session/reset`, `GET`/`POST /api/session/pin` |
| `wallet` | `GET /api/wallet`, `GET`/`POST /api/transactions`, `PUT`/`DELETE /api/transactions/{id}`, `GET /api/evidence/{id}` |
| `assistant` | `POST /api/chat`, `GET /api/credit`, `GET /api/credit/readiness`, `POST /api/plan`, `POST /api/scam/check`, `POST /api/receipt/scan` |
| `actions` | `POST /api/actions`, `POST /api/actions/{id}/confirm`, `/cancel`, `/undo` |
| `voice` | `POST /api/voice/parse`, `POST /api/voice/record`, `GET /api/voice/contacts`, `GET /api/voice/speech` (engine đang dùng), `POST /api/voice/speech` (trả file WAV) |

`/docs` và `/openapi.json` chỉ mở khi không phải prod.

## 7. Hệ AI: graph, agent, prompt, gateway

### 7.1 Graph

```text
router ──Send──> credit / plan / scam (song song, vòng tool có giới hạn)
       └──────> compose ──> check (verifier; judge nếu JUDGE_ONLINE=1)
                               ├─ đạt ──────────────> finalize
                               └─ chưa đạt ─> revise (tối đa 2 lần, dừng nếu lỗi không giảm)
```

| Phần | File | Ghi chú |
|---|---|---|
| Router | `llm/agents/router.py` | Model rẻ, kèm luật bằng code mà model không ghi đè được |
| Agent con | `llm/agents/subagents.py`, `base.py` | Vòng tool tối đa `MAX_TOOL_ROUNDS`; gọi lặp cùng tool cùng tham số thì nhắc một lần rồi dừng |
| Tool | `llm/tools.py` | Giao diện `Toolbox`; `user_id` lấy từ phiên, số tiền lấy từ câu người dùng chứ không từ model; trùng lệnh trong một lượt chỉ chạy một lần |
| Composer | `llm/agents/composer.py` | Code chọn khuyến nghị, model viết câu chữ; không có model thì code tự dựng câu trả lời |
| Verifier | `llm/verifier.py` | Kiểm tất định R1, R2 và câu nói đã làm việc có tiền |
| Judge | `llm/judge.py` | Rubric `judge-rubric v5`; dùng trong eval và khi bật `JUDGE_ONLINE` |
| Trạng thái | `llm/graph/state.py` | `TurnState` của một lượt |
| Lắp ráp | `llm/graph/build.py` | `Orchestrator`, `build_toolbox` chọn `DemoToolbox` hay `MLToolbox` theo `ML_IMPL` |

`ORCHESTRATION_MODE=single` thay graph bằng một agent duy nhất, dùng làm baseline khi so sánh trong eval. Giới hạn thời gian: `SUBAGENT_TIMEOUT_S` cho mỗi agent con, `TURN_DEADLINE_S` cho cả lượt.

### 7.2 System prompt

| File trong `llm/prompts/` | Dùng cho |
|---|---|
| `router.md` | Phân loại ý định và chọn agent |
| `composer.md` | Viết câu trả lời: giọng văn, luật về số và evidence |
| `credit_agent.md`, `plan_agent.md`, `scam_agent.md` | Ba agent con |
| `single_agent.md` | Chế độ một agent |

Quy ước:

- Dòng đầu là version, ví dụ `<!-- composer v3 -->`; `prompt_version()` đọc nó cho log và báo cáo eval. **Đổi nội dung thì tăng version.**
- `load_prompt()` tự nối luật về dữ liệu không tin cậy (R6) vào cuối mỗi prompt.
- Prompt là hướng dẫn, **không phải lớp bảo vệ**. Luật nào quan trọng phải có code kiểm lại (verifier, policy, Scam Guard).
- Đổi prompt thì chạy eval và so với bản trước (mục 14.2).
- Prompt viết bằng tiếng Việt; câu trả lời theo `language` của request (`vi` hoặc `en`).

Ngoài app, repo có hướng dẫn cho công cụ AI viết code: `web/AGENTS.md` (lưu ý về phiên bản Next.js) và chính tài liệu này. File `CLAUDE.md` và `.claude/` đang bị `.gitignore` nên chỉ có trên máy từng người (D14).

### 7.3 Gateway và role

`llm/llm_providers.yaml` khai báo provider, key (`GEMINI_API_KEY_1..10`, …), cách ép JSON, và chuỗi fallback theo role:

| Role | Chuỗi hiện tại |
|---|---|
| `router`, `subagent`, `composer`, `scam` | `gemini-3.5-flash-lite` → `gemini-3.1-flash-lite` → `template` |
| `judge` | `gemini-4-hydrogen` → `gemini-3.1-flash-lite` → `template` |

Ghi đè một role bằng `LLM_ROLE_<ROLE>=...`. Bảng giá trong cùng file dùng để tính chi phí. Log của gateway không chứa prompt, câu trả lời hay key.

## 8. Scam Guard

| Tầng | File | Hành vi |
|---|---|---|
| 1. Luật | `scam/rules.py`, `scam/rules.yaml` | Regex trên văn bản đã bỏ dấu và bỏ ký tự vô hình; mức cao là kết luận cuối, không gọi LLM |
| 2. LLM | `scam/llm.py` | Đọc các tin còn lại; chỉ được nâng mức rủi ro |
| 3. Mô hình nhỏ | `scam/classifier.py` | Khi không LLM nào trả lời, được nâng mức thấp lên trung bình |

Lắp ráp ở `scam/guard.py`. Kết quả luôn kèm tín hiệu trích nguyên văn từ tin nhắn và evidence. Tài khoản "bị cộng đồng báo cáo" là danh sách giả trong `policy.yaml`. Số liệu đánh giá: [plan_and_report/model_results/SCAM_GUARD.md](plan_and_report/model_results/SCAM_GUARD.md).

## 9. ML: từ notebook tới API

```text
notebooks/ (Kaggle) ──huấn luyện──> artifacts (LightGBM 5 fold, calibrator, danh sách feature)
        │                                   │ copy tay vào backend/alune/ml/artifacts/<bộ dữ liệu>/
        └──> plan_and_report/model_results/ (báo cáo, metric, hình)
                                            ▼
     ml/features/core.py ──> ml/scoring/credit.py ──> ml/toolbox.py (MLToolbox) ──> tool của agent
                             (artifacts/taiwan + 3 điều kiện chính sách ──> bậc T0 / T1)
```

- Backend gọi ML qua giao diện `Toolbox` (`llm/tools.py`). `ML_IMPL=stub` dùng `DemoToolbox`, `ML_IMPL=real` dùng `MLToolbox`; prod bắt buộc `real` (R11). `decide` và `plan_purchase` nằm ở `credit_plan.py`, dùng chung cho hai chế độ.
- **Model đang chạy là model Taiwan** (hành vi trả hóa đơn). Bậc do luật quyết định: đủ ba điều kiện cho vay có trách nhiệm và xác suất trễ hạn không quá 22,1%.
- **Model Alfa không chạy trong app**: 16 feature của nó chỉ đo nhịp giao dịch nên ba persona ra gần cùng một xác suất. `ml/features/portable.py` và `ml/artifacts/alfa/` được giữ để đo lại khi có dữ liệu ví thật. Lý do và giới hạn: [plan_and_report/model_results/ML_IN_APP.md](plan_and_report/model_results/ML_IN_APP.md).
- `ml/datagen/personas.py` và `scripts/build_personas.py` sinh `data/personas.json`.
- Mỗi lần chạy notebook được ghi trong `notebooks/KAGGLE_RUNS.md`.
- Hiện **không có** bước tự động kiểm artifact khớp với notebook đã tạo ra nó (D12).

## 10. Dữ liệu và trạng thái

### 10.1 Nguồn dữ liệu

| Dữ liệu | Nằm ở | Ai ghi |
|---|---|---|
| Persona demo (giao dịch, heo đất, hóa đơn) | `backend/data/personas.json` | Script sinh; **chỉ đọc** khi chạy |
| Thay đổi trong một phiên | Bảng `session_events` (overlay) | `actions.py`, `records.py` |
| Tài khoản tự tạo trên web | `localStorage` của trình duyệt | `web/lib/profile.ts` |
| Cài đặt, thông báo, lịch sử chat phía web | `localStorage` | `web/lib/settings.ts`, `actions.ts`, `chatSessions.ts` |

### 10.2 Bảng database

| Bảng | Nội dung |
|---|---|
| `sessions` | Phiên (băm sha256 của token), persona, PIN đã băm, số lần sai, thời điểm khóa |
| `session_events` | Overlay của phiên: giao dịch thêm, nạp heo đất, chuyển tiền đã xác nhận |
| `actions` | Hành động chờ xác nhận và trạng thái |
| `conversations` | Lịch sử hội thoại để trả lời câu nối tiếp |
| `evidence` | Evidence đã đưa ra, để mở lại bằng `GET /api/evidence/{id}` |

Phiên sống 2 giờ. `POST /api/session/reset` xóa overlay, hành động, hội thoại và evidence của phiên, nhưng giữ phiên và PIN. Đổi schema: sửa `models.py` và thêm migration trong `migrations/versions/`; ứng dụng tự chạy migration lúc khởi động khi `DB_AUTO_MIGRATE=true`.

### 10.3 Thời gian

Dữ liệu persona kết thúc ngày 30/11/2026, nên backend mặc định `DEMO_TODAY=2026-11-30` và web đọc `NEXT_PUBLIC_DEMO_TODAY` (cùng giá trị) vào `SIM_TODAY`. `/api/health` trả `demo_today`; web so hai giá trị mỗi lần mở app và cảnh báo trong console nếu lệch.

## 11. Web

### 11.1 Cấu trúc hiện tại

| Thư mục | Nội dung |
|---|---|
| `app/` | Route. `app/(app)/` là các màn có thanh tab: `wallet`, `transactions`, `transfer`, `chat`, `credit`, `plan`, `goal`, `subscriptions`, `analytics`, `profile`, `more`, `about`, `piggy`. Ngoài ra `app/page.tsx` (đăng nhập), `app/onboarding/` |
| `components/` | Khung app (`AppFrame`, `ContentColumn`, `TabBar`), dùng chung (`ui.tsx`, `ConfirmDialog`, `PinPad`, `icons`, …) trộn với theo màn (`wallet/`, `chat/`, `profile/`, `TransactionsScreen`) |
| `lib/` | Thư mục phẳng 18 file: gọi API, lưu trữ, định dạng, i18n và cả logic nghiệp vụ phía web |

| File `lib/` | Vai trò |
|---|---|
| `api.ts` | Client HTTP, gắn token, map lỗi; một phần kiểu dữ liệu lấy từ `types.gen.ts`, phần còn lại viết tay (D8) |
| `types.gen.ts`, `openapi.json` | Sinh từ backend, không sửa tay |
| `data.ts` | Chọn nguồn dữ liệu: persona demo đọc từ server, tài khoản tự tạo đọc từ trình duyệt |
| `actions.ts` | Overlay cục bộ: heo đất, trả góp, nhắc hẹn, thông báo, gói đăng ký (D7) |
| `session.ts`, `profile.ts` | Persona đang chọn, tài khoản tự tạo (mật khẩu băm PBKDF2 bằng Web Crypto) |
| `settings.ts`, `i18n.ts`, `serverText.ts` | Cài đặt, hàm `t(vi, en)`, dịch mã lỗi của server |
| `insights.ts`, `categories.ts`, `format.ts` | Phân tích chi tiêu phía web, danh mục, định dạng tiền và ngày |
| `useResource.ts`, `useVoice.ts` | Hook tải dữ liệu, hook ghi âm |

**Bố cục theo cỡ màn hình** (breakpoint của Tailwind):

| Cỡ | Khung | Điều hướng | Hộp thoại (sheet) |
|---|---|---|---|
| Điện thoại (< 768px) | Toàn màn hình, rộng tối đa 430px | `TabBar` 5 tab ở đáy; trang phụ vào từ màn Tổng quan | Trượt lên từ đáy |
| Tablet (`md`, ≥ 768px) | Toàn màn hình; nội dung trong `ContentColumn` rộng tối đa 720px | `TabBar` thành cột icon bên trái | Hiện giữa màn hình |
| Desktop (`lg`, ≥ 1024px) | Cột nội dung 780px, riêng `/wallet` 1.040px và chia 2 cột | Sidebar có chữ, thêm nhóm "Thêm" dẫn tới các trang phụ | Như tablet |

Trang đăng nhập và onboarding nằm ngoài `(app)`, từ tablet trở lên hiện thành một thẻ ở giữa. Mọi màn hình trong điều hướng khai báo một lần ở `lib/routes.ts` (tab, nhóm "Thêm" của sidebar, trang `/more`); thêm trang mới chỉ sửa file này.

### 11.2 Luật đang giữ được

- Chỉ `lib/` gọi backend; `app/` và `components/` không gọi `fetch`.
- Chỉ `lib/` đọc ghi `localStorage` / `sessionStorage`.
- `lib/` không import từ `components/` hay `app/`.
- Không có `any`, `@ts-ignore`, `console.log`; ESLint và `tsc` sạch.
- Không có API key nào trong web; web chỉ biết `NEXT_PUBLIC_API_URL`.

### 11.3 Cấu trúc (đích)

```text
web/
  app/                     chỉ route: ghép các feature, mỗi page vài chục dòng
  features/<tên>/          chat, wallet, transfer, goal, plan, credit, subscriptions, profile, ...
    components/            giao diện riêng của feature
    hooks/                 state và tải dữ liệu
    logic.ts               hàm thuần, không đụng React, test được
    copy.ts                chữ tiếng Việt và tiếng Anh
  components/ui/           nút, thẻ, hộp thoại, ô PIN dùng chung
  lib/                     api, storage, format, i18n: không chứa nghiệp vụ

Chiều phụ thuộc: app -> features -> components/ui -> lib
Feature không import feature khác; cần dùng chung thì đưa xuống components/ui hoặc lib.
```

Quy ước cho code mới: một file giao diện không quá ~300 dòng; logic tính toán không nằm trong file `.tsx`; chữ mới thêm vào `copy.ts` của feature thay vì viết `t("…", "…")` tại chỗ.

Cách tách một trang hiện có, mỗi bước một PR nhỏ, xong bước nào chạy `npm run lint && npm run typecheck && npm run build` và bấm thử màn đó:

1. Chuyển hàm thuần ra `logic.ts`.
2. Chuyển chữ ra `copy.ts`.
3. Gom state và tải dữ liệu vào hook.
4. Chia giao diện thành component.

Thứ tự nên tách (lớn nhất trước): `components/profile/SettingsAccordion.tsx` (~1.700 dòng), `app/(app)/chat/page.tsx` (~1.500, 18 `useState`), `plan` (~1.030), `goal` (~1.020, 23 `useState`).

Hệ thiết kế, mức xác nhận A–D trên giao diện và giọng văn: [web/DESIGN.md](web/DESIGN.md).

## 12. Bảo mật

| Mối lo | Biện pháp | Ở đâu |
|---|---|---|
| Giả danh người dùng khác | Token ngẫu nhiên, chỉ lưu sha256, user lấy từ token | `sessions.py` |
| Gọi route không cần phiên | Test quét toàn bộ OpenAPI | `test_route_guards.py` |
| Prompt injection qua tin nhắn | Bọc dữ liệu không tin cậy, luật cuối prompt, verifier, router có luật bằng code | `llm/untrusted.py`, `verifier.py` |
| Ký tự vô hình, chữ fullwidth lách regex | Chuẩn hóa trước khi kiểm | `sanitize.py` |
| Chuyển tiền ngoài ý muốn | Mức A–D, xếp lại khi xác nhận, PIN, action id dùng một lần, hết hạn 5 phút | `actions.py`, `pin.py` |
| Dò PIN | Băm scrypt, khóa 5 phút sau 5 lần sai (PIN 6 số chỉ có 1 triệu khả năng; thứ bảo vệ chính là giới hạn số lần) | `pin.py`, `policy.yaml` |
| Lộ thông tin kỹ thuật | Tắt `/docs` khi prod; ẩn trường debug trừ khi gửi `X-Admin-Key`; log không chứa prompt, key, số tài khoản | `main.py`, `observability.py` |
| Quét API làm tốn tiền LLM | Rate limit theo IP, giới hạn chat đồng thời, ngân sách ngày | `middleware.py`, `config.py`, `pricing.py` |
| Header trình duyệt | `SecurityHeadersMiddleware` | `middleware.py` |
| Phụ thuộc có lỗ hổng | `pip-audit` và `npm audit` trong CI | `.github/workflows/security.yml` |
| Image bị chiếm quyền | Chạy không phải root, không có pip trong image | `Dockerfile` |

Giới hạn đã biết: tài khoản tự tạo và mật khẩu của nó chỉ nằm trong trình duyệt, chỉ phục vụ demo; PIN không phải xác thực danh tính thật (không eKYC).

## 13. Vận hành: cấu hình, log, giới hạn tải

**Cấu hình**: mọi biến môi trường được liệt kê trong `backend/.env.example` và đọc qua `alune/config.py`. Nhóm chính: môi trường (`APP_ENV`, `ADMIN_KEY`, `LOG_FORMAT`), database (`DATABASE_URL`, `DB_AUTO_MIGRATE`), CORS (`ALLOWED_ORIGINS`), ML (`ML_IMPL`), LLM (`LLM_DISABLED`, `DAILY_BUDGET_USD`, `LLM_TIMEOUT_S`, `LLM_RETRIES`, các `*_API_KEY_n`), graph (`ORCHESTRATION_MODE`, `SUBAGENT_TIMEOUT_S`, `TURN_DEADLINE_S`, `MAX_TOOL_ROUNDS`, `JUDGE_ONLINE`), tải (`MAX_CONCURRENT_CHATS`, `RATE_LIMIT_*`), demo (`DEMO_TODAY`), giọng (`TTS_ENGINE`).

**Log**: một dòng mỗi sự kiện, JSON khi prod, kèm request id. Mã lỗi người dùng thấy (`#a1b2c3d4`) dẫn tới mọi dòng log của request đó. LangSmith bật bằng `LANGSMITH_TRACING`.

**Giới hạn tải**: rate limit, ngân sách LLM và cache đều **nằm trong bộ nhớ của một process**. Chạy nhiều worker hoặc nhiều instance thì mỗi process có giới hạn riêng, tức tổng giới hạn nhân lên. Vì vậy mặc định `WORKERS=1`. Muốn mở rộng ngang cần chuyển các bộ đếm này ra Redis hoặc database. Chi tiết: [Docs/SCALING.md](Docs/SCALING.md).

**Sức khỏe**: `GET /api/health` trả version, `ml_impl` và `demo_today`; Docker `HEALTHCHECK` và CI dùng nó. `keepalive.py` chỉ cần cho gói miễn phí của Render.

## 14. Chất lượng: test, eval, CI

### 14.1 Test

- 30 file trong `backend/tests/`. Mặc định chạy trên SQLite tạm; đặt `TEST_DATABASE_URL` thì chạy trên Postgres (CI làm vậy).
- Test không được gọi mạng thật; LLM được thay bằng bản giả.
- Test canh luật toàn cục: `test_route_guards.py` (R5), `test_agent_guards.py` (vòng tool, R6), `test_hardening.py`, `test_security.py`.
- Web: `npm test` (Vitest) cho hàm thuần trong `lib/` và `features/*/logic.ts`, chạy trong CI cùng lint, typecheck và build. Chưa có test giao diện tự động (Playwright).

### 14.2 Eval agent

`backend/eval/`: `cases.yaml` (47 case) chạy qua `/api/chat` thật hoặc trong process (`run_inprocess.py`), chấm bằng code (đúng loại khuyến nghị, grounding, đường đi tool, fallback, độ trễ) và LLM judge. Có so sánh hai lần chạy, đo đồng thuận judge với người chấm (Cohen's kappa) và kiểm định McNemar. Luật judge: [plan_and_report/judge_rules.md](plan_and_report/judge_rules.md). Các script `scam_*` đo riêng Scam Guard. Báo cáo ghi vào `eval/reports/`.

### 14.3 CI (`.github/workflows/`)

| Workflow | Khi nào | Kiểm |
|---|---|---|
| `ci.yml`: backend | Mỗi PR và push lên `main` | `ruff check`, `ruff format --check`, `pytest` trên Postgres 16, `openapi.json` khớp code |
| `ci.yml`: web | Như trên | `npm ci`, lint, typecheck, `types.gen.ts` khớp `openapi.json`, build |
| `ci.yml`: docker | Như trên | Build image, chạy với Postgres và `LLM_DISABLED=1`, chờ `/api/health`, kiểm không chạy bằng root, smoke test |
| `security.yml` | PR đổi file lock phụ thuộc, hoặc chạy tay | `pip-audit`, `npm audit` |
| `smoke-test.yml` | Chạy tay | Luồng demo trên URL đã deploy |

Git hook (`git config core.hooksPath .githooks`): chặn push thẳng lên `main`, kiểm tên nhánh `<type>/<member>/<feature>` và commit message. Quy ước đầy đủ: [plan_and_report/rule.md](plan_and_report/rule.md).

**Chưa có**: kiểm chiều phụ thuộc giữa các lớp (mục 5.1 và 11.3), đo coverage. Cho tới khi có, người review tự soát.

## 15. Thêm thứ mới thì đặt ở đâu

| Muốn thêm | Làm ở |
|---|---|
| Endpoint | Model trong `schemas.py` → hàm ở lớp nghiệp vụ hoặc use case → route trong `routers/`. Route `/api` mới phải đòi phiên, hoặc thêm vào `PUBLIC` của `test_route_guards.py` kèm lý do. Sau đó đồng bộ hợp đồng API (bên dưới) |
| Câu hỏi về tiền trả lời được bằng code | `spending.py`, thêm case vào `eval/cases.yaml` |
| Tool cho agent | `Toolbox` và khai báo tool trong `llm/tools.py`; cài đặt ở `ml/`, `scam/` hoặc `demo/` |
| Agent mới | Prompt mới trong `llm/prompts/` (có dòng version), đăng ký trong `llm/graph/build.py` |
| Đổi model hoặc provider | `llm/llm_providers.yaml` (chuỗi theo role và bảng giá) |
| Quy tắc lừa đảo | `scam/rules.yaml`, thêm mẫu vào `eval/scam_sets.json` |
| Ngưỡng xác nhận hành động | `policy.yaml` |
| Bảng hoặc cột | `models.py` và migration mới |
| Biến môi trường | `config.py` và `.env.example` |
| File dữ liệu đi kèm package | Khai báo trong `pyproject.toml` |
| Màn hình | Route trong `web/app/(app)/`, phần ruột theo mục 11.3 |
| Mô hình mới | Notebook trong `notebooks/`, kết quả vào `plan_and_report/model_results/`, artifact vào `ml/artifacts/` |

Đồng bộ hợp đồng API sau khi sửa `schemas.py` hoặc thêm endpoint (commit cả hai file sinh ra, CI báo lỗi nếu lệch):

```bash
cd backend && python scripts/export_openapi.py
cd ../web && npm run gen:types
```

## 16. Sổ nợ kỹ thuật

Mức: **Cao** ảnh hưởng người dùng hoặc an toàn; **Vừa** gây lỗi khi bảo trì; **Thấp** làm code khó đọc.

| ID | Vấn đề | Mức | Cách xử lý |
|---|---|---|---|
| D1 | `scam/guard.py`, `ml/toolbox.py`, `demo/toolbox.py` import `ToolOutput` từ `llm/tools.py` (lớp 2 → 3) | Vừa | **Đã xử lý 02/12**: `domain/tool_output.py` |
| D2 | `domain/money.py` và `spending.py` import `normalise`, `fold_vi` từ `llm/text.py` (lớp 0 và 2 → 3) | Vừa | **Đã xử lý 02/12**: `domain/text.py` |
| D3 | `spending.py` import `rules_route` từ `llm/agents/router.py` (2 → 3) | Vừa | **Đã xử lý 02/12**: `intent.py` (lớp nghiệp vụ) |
| D4 | `spending.py` import `CATEGORY_VI` từ `voice_records.py` (2 → 4) | Thấp | **Đã xử lý 02/12**: `domain/categories.py` |
| D5 | Quét hóa đơn gọi thẳng Gemini từ router: bỏ qua gateway (không tính ngân sách, không xoay key, lỗi bị nuốt không log) và trả **số liệu dựng sẵn** khi không đọc được ảnh | Cao | **Đã xử lý 02/12**: `receipts.py`, role `vision`; lỗi `receipt_unreadable` (422) |
| D6 | `main.py` (rate limit), `keepalive.py`, `routers/assistant.py` đọc `os.environ` trực tiếp; `KEEPALIVE_ENABLED` không có trong `.env.example` | Vừa | **Đã xử lý 02/12**: rate limit, keepalive, `PORT` trong `config.py` và `.env.example` |
| D7 | Web có hai nguồn sự thật: overlay ở server (`session_events`) và overlay ở `localStorage` (`lib/actions.ts`, ~970 dòng); heo đất, trả góp, gói đăng ký chỉ có ở trình duyệt nên chat không biết | Cao | Chuyển dần sang API của server; web chỉ giữ cài đặt giao diện |
| D8 | `lib/api.ts` có 22 interface viết tay song song với `types.gen.ts`; backend đổi schema thì TypeScript không báo | Vừa | **Đã xử lý 02/12**: alias của `types.gen.ts`; response đánh dấu trường có mặc định là bắt buộc (`schemas.Model`) |
| D9 | Web chưa có test tự động | Vừa | **Một phần 02/12**: Vitest cho hàm thuần (`web/tests/`), chạy trong CI; còn thiếu test luồng bằng Playwright |
| D10 | Danh sách persona viết tay trong `web/lib/data.ts` trùng `GET /api/personas`; `SIM_TODAY` trùng `DEMO_TODAY` | Thấp | **Một phần 02/12**: ngày demo từ env + kiểm tra với `/api/health`; danh sách persona vẫn ở web vì `usePersona()` đồng bộ |
| D11 | Trang web quá lớn, logic trộn giao diện, ~600 lời gọi `t(vi, en)` tại chỗ | Vừa | **Bắt đầu 02/12**: `features/credit/logic.ts` (bước 1 cho trang Tín dụng); các trang khác chưa tách |
| D12 | Artifact ML được copy tay, không có kiểm tra khớp với notebook | Thấp | Ghi hash artifact và commit notebook vào `KAGGLE_RUNS.md`, test kiểm hash |
| D13 | Cấu hình deploy (Render, Docker web, Compose) chưa vào `main` | Cao | **Đã xử lý 02/12**: `render.yaml`, `docker-compose.prod.yml`, `Caddyfile`, `web/Dockerfile`, `DEPLOY.md` vào `main` |
| D14 | Hướng dẫn cho công cụ AI (`CLAUDE.md`, `.claude/`) bị gitignore; mỗi người một bản | Thấp | Thống nhất một bản và commit, hoặc dựa vào tài liệu này |
| D15 | Hàm quá phức tạp: `gateway.chat` (86 câu lệnh), `composer.template_blocks`, `verifier.verify`, `policy.classify`, `scam/rules.fold` | Thấp | **Đã xử lý 02/12**: tách `gateway.chat`, `policy.classify`, `rules.fold`, `composer.template_blocks` (mỗi loại khối một hàm), `verifier.verify` (`_block_problems`, `_number_problems`, `_recommendation_problems`) |
| D16 | Tài liệu lệch code: `ml/service.py` nhắc `service_stub.py` không tồn tại; `main.py` dẫn `docs/SCALING.md` trong khi file ở `Docs/`; luật trong `composer.md` đánh số lộn xộn | Thấp | **Một phần 02/12**: `ml/service.py` đã bỏ, đường dẫn `Docs/SCALING.md` đã sửa; còn số thứ tự luật trong `composer.md` |
| D17 | Rate limit, ngân sách LLM, cache nằm trong bộ nhớ process | Thấp (với demo) | Chỉ cần xử lý khi chạy nhiều worker |
| D18 | `README.md` vẫn ghi trạng thái "baseline" | Vừa | Viết lại trước khi nộp |
| D19 | Danh sách điều hướng khai báo ở nhiều nơi: `TABS` và `MORE_LINKS` trong `TabBar.tsx`, trang `/more`, mảng `also` quyết định tab nào sáng | Thấp | **Đã xử lý 02/12**: `web/lib/routes.ts` |
| D20 | `MLService` (`ml/service.py`) không được dùng, trong khi `ml/__init__.py` ghi backend chỉ gọi ML qua nó; `MLToolbox` kế thừa `DemoToolbox` nên chế độ thật phụ thuộc code demo | Vừa | **Đã xử lý 02/12**: bỏ `ml/service.py`; phần chung ở `credit_plan.py` |
| D21 | `active_week_ratio` trong `portable.py` đếm cặp (năm, tuần), notebook đếm số tuần; lệch ở 84/2.000 ví ngẫu nhiên. Test hiện chỉ so 6/16 feature trên dữ liệu đều | Thấp (app không dùng feature này) | Đếm theo số tuần; thêm test so trực tiếp với hàm của notebook |

## 17. Tài liệu liên quan và thuật ngữ

| Tài liệu | Nội dung |
|---|---|
| [README.md](README.md) | Cài đặt và chạy local |
| [plan_and_report/flows.md](plan_and_report/flows.md) | Sơ đồ flow và kịch bản kiểm thử |
| [plan_and_report/decisions_2811.md](plan_and_report/decisions_2811.md) | Quyết định kỹ thuật và phạm vi |
| [plan_and_report/judge_rules.md](plan_and_report/judge_rules.md) | Luật và ngưỡng của LLM judge |
| [plan_and_report/backlog.md](plan_and_report/backlog.md) | Việc để sau và việc không làm, kèm lý do |
| [plan_and_report/rule.md](plan_and_report/rule.md) | Quy ước git và làm việc nhóm |
| [plan_and_report/model_results/](plan_and_report/model_results/ML_IN_APP.md) | Kết quả mô hình và cách dùng trong app |
| [backend/data/PERSONAS.md](backend/data/PERSONAS.md) | Ba persona demo |
| [web/DESIGN.md](web/DESIGN.md) | Hệ thiết kế giao diện |
| [web/AGENTS.md](web/AGENTS.md) | Lưu ý cho công cụ AI khi sửa web |

| Thuật ngữ | Nghĩa |
|---|---|
| Persona | Một sinh viên giả lập với lịch sử giao dịch (An, Bình, Chi) |
| Phiên | Một lần chọn persona; có token riêng, sống 2 giờ |
| Overlay | Những gì một phiên thay đổi, chồng lên dữ liệu gốc mà không sửa nó |
| Evidence | Một sự thật do code tính, có id, được câu trả lời dẫn tới |
| Mức A–D | Mức xác nhận của hành động có tiền, từ chạy ngay có hoàn tác (A) tới bị chặn (D) |
| Template | Câu trả lời code tự dựng khi không có LLM |
| Lối ra (exit) | Cách một lượt chat kết thúc: `answered`, `revised`, `partial`, `clarify`, `template`, `handoff` |
| Grounding | Tỉ lệ con số trong câu trả lời khớp evidence |
