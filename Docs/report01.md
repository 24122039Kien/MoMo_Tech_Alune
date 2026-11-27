# REPORT 01 — Phần việc của Kiên (Backend & LLM), 23/11 → 27/11/2026

> Người viết: Kiên (làm cùng Claude Code, đã khai báo ở mục 7).
> Người đọc: Tu, Tài và Mentor.
> Báo cáo này gồm 2 phần: **phần A** tóm tắt mọi việc đã làm từ đầu cuộc thi, **phần B** mô tả chi tiết nhánh mới nhất `feat/kien/agent-graph` (task **KI-06b**, graph agent).

---

## Tóm tắt

| | |
|---|---|
| Đã vào `main` | Plan + answer, baseline monorepo (FastAPI + Next.js + CI), LLM gateway của Tu |
| Đang chờ review | `docs/kien/painpoint-analysis`, `docs/kien/team-workflow`, `feat/kien/agent-graph` |
| Graph agent (KI-06b) | Chạy được end-to-end trên dữ liệu demo; 3 kịch bản golden đúng, kể cả khi tắt hẳn LLM |
| Test backend | **102/102 pass** (65 test có sẵn + 37 test mới), ruff sạch, hợp đồng OpenAPI không đổi |
| Chưa làm | Endpoint `/api/chat` (cần session KI-03), dữ liệu và model thật, thử với API key thật |

---

# Phần A — Tổng hợp các việc đã làm

| Ngày | Việc | Kết quả | Trạng thái |
|---|---|---|---|
| 23/11 | Phân tích đề thi, thể lệ và docs HLBVN; viết kế hoạch 10 ngày | [plan.md](../plan_and_report/plan.md), [branch_git.md](../plan_and_report/branch_git.md) | Đã vào `main` |
| 23–24/11 | Chia việc 3 người, hợp đồng chung (schema, API, interface ML) | [implementation_plan.md](../plan_and_report/implementation_plan.md) | Đã vào `main` |
| 24/11 | Trả lời 11 câu hỏi của Tu (dữ liệu thật, multi-agent, eval, privacy...) | [answer.md](../plan_and_report/answer.md) | Đã vào `main` |
| 24/11 | Baseline monorepo: FastAPI (`/api/health`, `schemas.py`, xuất OpenAPI), Next.js 16 sinh type từ OpenAPI, CI (ruff, pytest, eslint, typecheck, build, kiểm tra lệch hợp đồng) | 8 commit trên `chore/kien/monorepo-baseline` | Đã vào `main` 25/11 |
| 26/11 | Phân tích pain point có số liệu, so với tính năng MoMo đã có, đề xuất định vị lại | [painpoint_analysis.md](../plan_and_report/painpoint_analysis.md) (nhánh `docs/kien/painpoint-analysis`) | Chờ review |
| 27/11 | Đọc, kiểm tra và merge nhánh LLM gateway của Tu (chạy test, kiểm tra lệch hợp đồng, quét secret) | Merge `5ca2de4` | Đã vào `main` |
| 27/11 | Quy trình làm việc nhóm: review xoay vòng, git hook ép quy ước, PR template | `rule.md`, `.githooks/`, PR template (nhánh `docs/kien/team-workflow`) | Chờ review |
| 27/11 | **Graph agent KI-06b** | 8 commit trên `feat/kien/agent-graph`, chi tiết ở phần B | Chờ review |

### Ba phát hiện chính của bản phân tích pain point (26/11)
1. Nỗi đau có bằng chứng mạnh nhất là **lừa đảo**. Theo CEO MoMo (05/2026), 50% nạn nhân lừa đảo tài chính trên MoMo năm 2025 là sinh viên dưới 22 tuổi.
2. Luận điểm "sinh viên không vay được vì không có CIC" không còn đúng với MoMo: Ví Trả Sau đã cho sinh viên vay đến 20 triệu. Nỗi đau thật là **vay quá dễ mà không biết mình có trả nổi không**.
3. MoMo đã có từng khối riêng lẻ (Điểm Tin Cậy, nhãn cảnh báo người nhận...). Khoảng trống còn lại là **giải thích**, **kiểm tra khả năng chi trả trước khi tiêu**, và **ngữ cảnh của lừa đảo**. Đề xuất định vị Alune là *trợ lý ở khoảnh khắc ra quyết định về tiền*.

### Quy trình nhóm đề xuất (27/11)
- Không push thẳng lên `main`; mọi thay đổi qua PR, tác giả tự merge bằng "Create a merge commit".
- **Review xoay vòng theo ngày:** ngày chẵn Kiên → Tu → Tài → Kiên, ngày lẻ đảo chiều. Reviewer phải chạy thử, viết tóm tắt 3 dòng, và trình bày lại 2 phút ở buổi sync.
- Hook `commit-msg` và `pre-push` chặn: sai định dạng commit, dòng Co-authored-by của công cụ AI, push lên `main`, tên nhánh sai.
- Rủi ro lớn nhất: `main` chưa được khóa. Repo private cần GitHub Pro mới bật được branch protection; có thể lấy miễn phí qua GitHub Student Developer Pack.

---

# Phần B — Graph agent (KI-06b), nhánh `feat/kien/agent-graph`

## B1. Mục tiêu và Definition of Done

Theo [implementation_plan.md](../plan_and_report/implementation_plan.md) mục 13.2 và 13.7:

> **KI-06b** — Graph 13.2: router, 3 sub-agent song song, composer, cắm verifier; `ORCHESTRATION_MODE`.
> **DoD:** 3 câu mẫu An/Bình/Chi đúng; log thấy 3 sub-agent chạy chồng thời gian.

| Tiêu chí | Kết quả |
|---|---|
| Câu mẫu của An | ✅ T1, `approve`, trả góp 3 kỳ `affordable = true` |
| Câu mẫu của Bình | ✅ T0, `save_first`, lộ trình lên T1 trong 6 tuần (≤ 8 tuần) |
| Câu mẫu của Chi | ✅ `risk = high`, `advance_fee_loan`, 3 dấu hiệu trích nguyên văn, có `safe_alternatives` |
| Sub-agent chạy chồng thời gian | ✅ Test: 3 agent mỗi agent 0,3 giây, cả lượt dưới 0,75 giây. Log `agent_turn ... timeline=` ghi thời điểm bắt đầu/kết thúc từng bước |
| `ORCHESTRATION_MODE` | ✅ `single` (1 agent cầm mọi tool) và `multi` (router + 3 sub-agent) |
| Cắm verifier | ✅ Bản đầu (KI-07 sẽ mở rộng) |

## B2. Bối cảnh: graph được viết khi các phần khác chưa có

Khi bắt đầu, `main` chỉ có `/api/health`, gateway của Tu và judge. **Chưa có** ML stub (TU-01), plan calculator (KI-05), Scam Guard (KI-08), session (KI-03) hay fixture. Vì vậy, theo nguyên tắc **mock-first** (implementation_plan mục 0):
- Graph chỉ gọi dữ liệu qua **một interface `Toolbox`**. Khi bản thật xong, chỉ cần cắm vào, không phải sửa graph.
- `alune/demo/toolbox.py` là bản **giả** cho 3 persona golden. Các con số vẫn do code tính từ vài chỉ số gốc, để câu trả lời luôn truy được về evidence.

## B3. Luồng một câu hỏi

```
tin nhắn
   │
   ▼
[1] Router ── LLM chọn intent + agent; CODE đọc số tiền và áp luật an toàn
   │
   ▼
[2] Credit Agent ─┐
    Plan Agent  ──┼── chạy SONG SONG, mỗi agent: LLM tự gọi tool (≤ 4 vòng, có timeout)
    Scam Agent  ──┘   rồi CODE tự gọi các tool bắt buộc nếu LLM bỏ sót ("ensure")
   │
   ▼
    CODE chọn recommendation từ decision và kết quả Scam Guard
   │
   ▼
[3] Composer ── LLM viết 2–4 block, mỗi số phải trỏ evidence_id
   │
   ▼
[4] Verifier (code) ── sai → sửa 1 lần ── vẫn sai → bỏ block sai ── không còn gì → template
   │
   ▼
[5] Judge (tùy chọn, JUDGE_ONLINE=1) ── dùng chung 1 lượt sửa với verifier
   │
   ▼
ChatResponse (đúng hợp đồng 3.7)
```

## B4. Các file đã thêm

| File | Dòng | Nội dung |
|---|---|---|
| `alune/domain/money.py` | 106 | Đọc số tiền tiếng Việt ("1,8 triệu", "1.8tr", "1.800.000đ", "500k"), %, số đếm ("6/6 tháng", "3 kỳ"). Mỗi số giữ **dung sai theo cách người viết làm tròn**: "1,8 triệu" chấp nhận ±50.000, "1.800.000đ" phải khớp chính xác |
| `alune/llm/tools.py` | 231 | Interface `Toolbox` (6 tool), định nghĩa tool cho LLM, `ToolRunner` cho mỗi lượt |
| `alune/demo/toolbox.py` | 398 | **Dữ liệu demo** cho An, Bình, Chi; rule Scam Guard tạm |
| `alune/llm/verifier.py` | 156 | Cổng chặn: số không khớp evidence, evidence_id không tồn tại, câu "đã chuyển tiền", recommendation trái quyết định |
| `alune/llm/prompts/*.md` | 6 file | Prompt tiếng Việt, có số phiên bản ở dòng đầu (`<!-- router v1 -->`) |
| `alune/llm/agents/router.py` | 145 | LLM router + luật code không cho LLM ghi đè |
| `alune/llm/agents/base.py` | 75 | Vòng gọi tool có giới hạn, dùng chung cho mọi sub-agent |
| `alune/llm/agents/subagents.py` | 79 | Cấu hình 3 sub-agent + agent đơn, và các tool bắt buộc (`ensure`) |
| `alune/llm/agents/composer.py` | 218 | Code chọn recommendation; LLM viết lời; template không cần LLM |
| `alune/llm/graph/state.py` | 66 | Trạng thái của một lượt, dòng thời gian các bước |
| `alune/llm/graph/build.py` | 289 | `Orchestrator`: nối các bước, giới hạn thời gian, sửa 1 lần, trần chat đồng thời |
| `tests/test_agent_graph.py` | 372 | 37 test |

Sửa nhỏ: `config.py` và `.env.example` (6 biến mới), `pyproject.toml` (đóng gói prompt vào package, vì Docker cài ở chế độ không editable; đã kiểm tra prompt có trong wheel).

**Không sửa hợp đồng** `schemas.py`: `web/lib/openapi.json` sinh lại không khác.

## B5. Các cơ chế an toàn

| Rủi ro | Cách chặn | Có test |
|---|---|---|
| LLM bịa hoặc gõ sai số tiền | Số tiền do code đọc từ câu hỏi; tham số `amount` khác do LLM truyền vào tool bị thay bằng số của code | ✅ |
| LLM bịa số trong câu trả lời | Verifier so từng số với evidence mà block trỏ tới, theo dung sai làm tròn | ✅ |
| LLM tự đổi quyết định | Recommendation do **code** chọn; verifier kiểm tra lại khớp `decision.status` và rủi ro scam | ✅ |
| Trợ lý nói như đã làm hộ ("mình đã chuyển...") | Verifier từ chối. Câu khuyên kiểu "nếu bạn đã chuyển tiền thì..." vẫn hợp lệ | ✅ |
| Prompt injection bảo router bỏ qua scam | Code luôn thêm Scam Agent khi thấy dấu hiệu lừa đảo, bất kể LLM nói gì | ✅ |
| `user_id` bị LLM đổi | Không tool nào nhận `user_id` từ LLM; lấy từ phiên | Theo thiết kế |
| Sub-agent treo | Timeout riêng (mặc định 10 giây); hết giờ thì code vẫn gọi tool bắt buộc → vẫn có quyết định | ✅ |
| Sub-agent gọi tool mãi | Tối đa `MAX_TOOL_ROUNDS` vòng (mặc định 4) | ✅ |
| Lặp vô hạn composer ↔ verifier/judge | Đúng 1 lượt sửa cho cả lượt, đếm bằng code | ✅ |
| Cả lượt quá lâu | Hạn chót tổng (mặc định 25 giây) truyền vào mọi lần gọi LLM | Theo thiết kế |
| Quá tải | Quá `MAX_CONCURRENT_CHATS` thì trả ngay lỗi 503 "đang bận" | ✅ |
| LLM sập, hết ngân sách, `LLM_DISABLED=1` | Mọi bước có đường không cần LLM; câu trả lời vẫn đủ số và evidence (`meta.fallback = true`) | ✅ |
| Một tool bị 2 agent gọi trùng | Chạy 1 lần mỗi lượt, có cache | Theo thiết kế |

## B6. Kết quả chạy thử 3 câu golden khi tắt hẳn LLM

Đây là đường dự phòng tệ nhất (không có model nào). Có LLM thì câu chữ tự nhiên hơn nhưng số liệu và quyết định giữ nguyên.

**An — "Mua tai nghe 1,8 triệu trả góp được không?"**
> Bạn đủ điều kiện cho khoản này. Bạn có thu nhập đều 6/6 tháng. Hạn mức bậc T1 là 3.000.000đ.
> Phương án mình đề xuất: Trả góp 3 kỳ: 600.000đ/tháng, bằng 19% thu nhập tháng thấp nhất.

`recommendation = installment (inst_3)`, 2/2 khẳng định có evidence.

**Bình — "Mình muốn mua laptop 15 triệu"**
> Lúc này chưa nên mua trả góp. Bạn đang ở bậc T0, vì vậy nên tích lũy trước rồi mới mua trả góp. 2/6 tháng gần đây bạn chi nhiều hơn thu.
> Phương án mình đề xuất: Tích lũy 4.500.000đ (30% giá) trong 34 tuần, mỗi tuần 135.000đ.
> Để lên bậc T1 trong khoảng 6 tuần: Nạp heo đất 100.000đ mỗi tuần trong 6 tuần; Giữ mua sắm bốc đồng dưới 20% chi tiêu.

`recommendation = snpl`, 3/3 khẳng định có evidence. Con số 34 tuần là trung thực: code chỉ cho tiết kiệm tối đa 30% thu nhập tháng thấp nhất.

**Chi — dán tin "Vay online duyệt 5 phút, chuyển phí hồ sơ 500k vào STK ... để giải ngân ngay"**
> Tin nhắn này có dấu hiệu lừa đảo, mức rủi ro cao.
> Các dấu hiệu: "phí hồ sơ"; "duyệt 5 phút"; "chuyển phí hồ sơ 500k vào STK". Đừng chuyển tiền. Đây là kịch bản lừa đảo quen thuộc; hãy chặn người gửi và báo cáo tin nhắn.

`recommendation = block_transfer`. Router không coi "500k" trong tin lừa đảo là giá món hàng.

## B7. Test

37 test mới trong `tests/test_agent_graph.py`:
- **Golden** (4): An, Bình, Chi, và câu "Sao mình chưa được trả góp?" phải được hiểu là câu hỏi về bậc chứ không phải muốn mua.
- **Router** (5): chào hỏi, câu cấm, mua chưa có giá, mua có giá, mua kèm tin lừa đảo (đủ 3 agent).
- **Đường có LLM** (7): đủ các bước, số sai thì sửa 1 lần, vẫn sai thì bỏ block, không còn gì thì dùng template, câu "đã chuyển tiền" bị từ chối, router bị injection vẫn phải kiểm tra scam, số tiền lấy từ câu hỏi chứ không từ LLM.
- **Giới hạn** (6): song song, timeout, giới hạn vòng tool, trả lời "đang bận", chế độ single, judge online.
- **Đọc số và verifier** (15): 7 cách viết số tiền, từ dễ nhầm với đơn vị ("3 kỳ", "năm 3", "2 đợt"), dung sai làm tròn, câu khuyên hợp lệ.

LLM trong test là bản giả có kịch bản sẵn, **không gọi mạng, không tốn tiền**.

**Cách chạy:**
```bash
cd backend
.venv/Scripts/python -m pytest -q                 # toàn bộ: 102 test
.venv/Scripts/python -m pytest -q tests/test_agent_graph.py
```

**Tự chạy thử 1 câu** (không cần API key, dùng dữ liệu demo):
```python
import asyncio
from alune.llm.graph.build import Orchestrator
from alune.demo.toolbox import DemoToolbox
from alune.llm.providers.registry import get_gateway   # LLM_DISABLED=1 → template

r = asyncio.run(Orchestrator(get_gateway(), DemoToolbox()).run_turn(
    "u_an", "Mua tai nghe 1,8 triệu trả góp được không?"))
print([b.text for b in r.answer_blocks], r.meta)
```
Trên Windows, đặt `PYTHONIOENCODING=utf-8` để in được tiếng Việt.

## B8. Các quyết định cần nhóm biết

1. **Không dùng LangGraph**, viết bằng `asyncio` thuần. answer.md mục 2 ghi LangGraph, mục 13.2 để mở. Lý do:
   - Đồ thị là DAG cố định, vòng duy nhất là lượt sửa có giới hạn. LangGraph không thêm gì cho cấu trúc này.
   - Việc xin phép trước hành động liên quan tới tiền làm bằng thẻ xác nhận trên frontend (trợ lý không bao giờ tự làm), nên không cần `interrupt()`.
   - Ít thư viện hơn, dễ giải thích với giám khảo.

   Nếu nhóm vẫn muốn LangGraph, có thể thay ruột `build.py` mà không đổi interface.
2. **Code chọn recommendation, LLM chỉ viết lời.** Đây là cách chắc nhất để `recommendation.type` luôn khớp `decision.status`.
3. **LLM vẫn là lõi**: router, sub-agent tự chọn tool, composer viết câu trả lời. Phần "ensure" chỉ là lưới an toàn, nên LLM lỗi chỉ làm câu trả lời kém mượt chứ không làm mất quyết định.
4. **Router không coi số tiền trong tin nhắn lừa đảo là giá món hàng**: chỉ đọc số tiền khi câu có từ mua sắm ("mua", "trả góp", "sắm").

## B9. Giới hạn hiện tại (nói thẳng)

- **Dữ liệu demo là giả**, chỉ có 3 user (`u_an`, `u_binh`, `u_chi`). Rule Scam Guard trong demo chỉ là bản tạm, chưa phải KI-08.
- **Chưa có `/api/chat`**: cần session theo persona (KI-03). Tài chưa gọi được graph từ frontend; bộ eval của Tu chưa chạy được.
- **Chưa thử với LLM thật**: máy không có API key. Cần chạy thử 1 câu cho mỗi provider, nhất là Claude qua endpoint tương thích OpenAI với JSON schema strict.
- **Verifier mới là bản đầu**: chưa ghi grounding rate vào `llm_logs`, chưa có đủ các dạng số (ví dụ "một triệu rưỡi"). Phần này thuộc KI-07.
- **Hợp đồng chưa có chỗ cho `pending_action`** (thẻ xác nhận) và các trường trace của mục 13.2 (agents_called, provider, chi phí). Hiện chỉ ghi vào log. Muốn trả về cho frontend thì phải sửa `schemas.py`, mà sửa hợp đồng cần cả nhóm đồng ý.
- **PR lớn**: khoảng 2.250 dòng, vượt nhiều so với mức khoảng 400 dòng đề xuất trong `rule.md`. Đã tách thành 8 commit theo từng lớp để dễ review từng phần.

## B10. Việc tiếp theo

| Ưu tiên | Việc | Người |
|---|---|---|
| 1 | KI-03: session theo persona + `POST /api/chat` gọi graph | Kiên |
| 2 | Thay `DemoToolbox` bằng ML thật qua `ml/service.py` khi TU-01..07 xong; giữ demo cho test | Tu + Kiên |
| 3 | KI-05 plan calculator thật, KI-08 Scam Guard thật (rule + classifier + kiểm tra quote) | Kiên |
| 4 | KI-07: mở rộng verifier, ghi grounding rate | Kiên |
| 5 | Chạy thử với API key thật; thêm giá Gemini vào `llm_providers.yaml` (hiện bị tính là 0 USD) | Kiên |
| 6 | Sửa bảng task 13.7: KI-06a (gateway) đã do Tu làm | Cả nhóm |
| 7 | Chốt các đề xuất D1–D8 trong painpoint_analysis.md (định vị, kịch bản của Chi) | Cả nhóm |

---

## Phụ lục: công cụ AI đã dùng (cho README, Điều 28.4)

- **Claude Code** (Anthropic): hỗ trợ đọc tài liệu, tra cứu số liệu, viết code, test và tài liệu trong các phần của Kiên. Kiên chịu trách nhiệm toàn bộ nội dung, đã chạy test và đọc lại trước khi commit.
