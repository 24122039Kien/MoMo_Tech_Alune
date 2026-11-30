# REPORT 04 — Chuyển graph agent sang LangGraph (30/11/2026)

> Người viết: Kiên (làm cùng Claude Code).
> Người đọc: Tu, Tài và Mentor.
> Nhánh: `feat/kien/langgraph`. Tiếp theo [report03.md](report03.md).

---

## Tóm tắt

| | |
|---|---|
| Đã làm | Viết lại graph trong `backend/alune/llm/graph/build.py` thành **LangGraph `StateGraph`** |
| Hành vi | **Giữ nguyên**: 6 lối ra, tự sửa tối đa 2 lần và dừng sớm, timeout từng agent, hạn chót cả lượt, `ensure`, trần chat đồng thời |
| Interface | Không đổi: `Orchestrator.run()` / `run_turn()`. API, router, frontend không phải sửa |
| Hợp đồng `schemas.py` | Không đổi (`openapi.json` sinh lại giống hệt) |
| Test | **463/463 pass**: 460 test cũ pass mà không sửa dòng nào, cộng 3 test mới riêng cho LangGraph |
| Chi phí thêm | Khoảng **3 ms mỗi lượt** (trung vị 1,3 ms → 4,6 ms), không đáng kể so với vài giây của LLM |
| Thư viện mới | `langgraph 1.2.24` (+ 23 gói đi kèm, đã ghim phiên bản trong `requirements-lock.txt`) |

---

## 1. Vì sao làm

- answer.md mục 2 (24/11) đề xuất LangGraph cho graph có giới hạn vòng lặp. Đến 28/11, decisions_2811 tạm cắt việc này vì lo không kịp. Ngày 30/11, Kiên quyết định làm, vì:
  - Đồ thị trở thành **khai báo rõ ràng**: node, cạnh, cạnh có điều kiện. Người đọc code và giám khảo nhìn ra luồng ngay, và **xuất được sơ đồ Mermaid tự động** từ chính code chạy thật (mục 3).
  - Dùng công cụ chuẩn của ngành cho hệ multi-agent (fan-out bằng `Send`, `recursion_limit`), thay vì tự viết điều phối.
  - Mở đường cho các bước sau: stream tiến trình từng node lên UI (dòng "Đang kiểm tra…", UI-04) bằng `astream`, và checkpointer nếu cần nhớ hội thoại dài.
- Đã cập nhật [decisions_2811.md](../plan_and_report/decisions_2811.md) (bỏ LangGraph khỏi dòng "Cắt", thêm ghi chú có ngày) và [flows.md](../plan_and_report/flows.md) (mục 2).

---

## 2. Cấu trúc graph

| Node | Việc | Cạnh ra |
|---|---|---|
| `router` | LLM chọn intent và agent; code giữ các luật LLM không được ghi đè (số tiền, luôn kiểm scam, thiếu giá thì hỏi lại) | Có agent: **`Send`** một lần cho mỗi agent tới `subagent`, chạy song song. Không có agent (chào hỏi, câu cấm): thẳng tới `compose` |
| `subagent` | Một lần chạy cho mỗi agent (credit, plan, scam, hoặc `single` ở chế độ 1 agent): vòng gọi tool tối đa 4 vòng, có timeout, rồi `ensure` | `compose`; LangGraph **chờ đủ mọi agent** rồi mới sang bước sau |
| `compose` | Code chọn recommendation; LLM viết các block (hoặc template nếu không có LLM) | Template: `finalize`. Có block: `check` |
| `check` | Verifier (code), rồi judge nếu bật `JUDGE_ONLINE` và verifier đã qua | Hết lỗi, đã sửa 2 lần, hoặc lần sửa không giảm lỗi: `finalize`. Còn lại: `revise` |
| `revise` | Composer viết lại theo danh sách lỗi | Có bản mới: `check`. LLM không trả lời: `finalize` |
| `finalize` | Chọn câu trả lời (`revised` / `partial` / `template`…), tính `meta.exit`, ghép thẻ, thêm hotline khi scam cao | `END` |

**State của graph** (`GraphState`, TypedDict):
- `findings` được gộp từ các agent chạy song song bằng reducer `operator.add`.
- `TurnState` và `ToolResults` là object dùng chung, các node cập nhật trực tiếp. **Không dùng checkpointer**, nên không có dữ liệu người dùng nào bị ghi ra ngoài.

**Giới hạn:**
- Vòng sửa do cạnh có điều kiện kiểm soát (đếm `revisions`, dừng sớm).
- `recursion_limit = 12` là lưới an toàn cuối: một lượt thường đi tối đa 9 super-step. Nếu chạm giới hạn thì vẫn trả lời bằng template, không lỗi 500 (có test).
- Timeout từng agent và hạn chót cả lượt nằm trong node, như trước.

**Không dùng `interrupt()`:** trợ lý không bao giờ tự làm hành động có tiền. Việc xác nhận nằm ở `/api/actions/{id}/confirm`, nơi backend xếp mức lại và mỗi action chỉ dùng được 1 lần (report02). `interrupt()` chỉ dừng rồi chạy tiếp graph, không thay được các kiểm tra đó.

---

## 3. Sơ đồ (xuất tự động bằng `Orchestrator.mermaid()`)

```mermaid
graph TD;
	__start__([__start__]):::first
	router(router)
	subagent(subagent)
	compose(compose)
	check(check)
	revise(revise)
	finalize(finalize)
	__end__([__end__]):::last
	__start__ --> router;
	router -.-> subagent;
	router -.-> compose;
	subagent --> compose;
	compose -.-> check;
	compose -.-> finalize;
	check -.-> revise;
	check -.-> finalize;
	revise -.-> check;
	revise -.-> finalize;
	finalize --> __end__;
```

Nét đứt là cạnh có điều kiện. Cạnh `router -.-> subagent` là `Send`, chạy song song 1–3 lần tùy câu hỏi.

---

## 4. Kiểm tra

| Kiểm tra | Kết quả |
|---|---|
| 460 test cũ (graph, API, action, ML, gateway…) | **Pass, không sửa test nào** |
| 3 test mới (`tests/test_langgraph.py`) | Đúng node và cạnh như flows.md; xuất được Mermaid; chạm `recursion_limit` vẫn trả lời và giữ đúng quyết định |
| Chạy song song (AG-01) | 3 agent mỗi agent 0,3 giây, cả bước dưới 0,75 giây, giống như trước |
| `ruff check`, `ruff format --check` | Sạch |
| Hợp đồng API | Không đổi |
| Cài lại theo `requirements-lock.txt` | Đủ, không xung đột |

**Đo chi phí điều phối** (200 lượt, không gọi LLM, trên máy Kiên):

| Graph | Trung vị | p95 |
|---|---|---|
| `asyncio` (bản trên `main`) | 1,33 ms | 1,90 ms |
| LangGraph | 4,59 ms | 5,66 ms |

Compile graph chỉ chạy **một lần** khi tạo `Orchestrator` (3,5 ms). Một lượt chat thật tốn vài giây cho LLM, nên phần chênh khoảng 3 ms không ảnh hưởng tới độ trễ người dùng cảm nhận.

---

## 5. Những điều nhóm cần biết

1. **Thêm 24 gói phụ thuộc** (`langgraph`, `langchain-core`, `langsmith`…). CI và Docker cài theo `requirements-lock.txt` nên phiên bản đã cố định. Ai làm backend thì chạy lại `pip install -c requirements-lock.txt -e ".[dev]"`.
2. **LangSmith tracing phải tắt** (`LANGSMITH_TRACING=false`, đã ghi trong `.env.example`). Nếu bật, trace sẽ gửi nội dung hội thoại ra dịch vụ bên ngoài, trái với nguyên tắc privacy (answer.md mục 7).
3. **Code ở các module khác không phải đổi:** router, sub-agent, composer, verifier, judge, ToolRunner, Scam Guard vẫn là các hàm cũ; LangGraph chỉ thay phần điều phối.
4. Đây là thay đổi **sát feature freeze (22:00 30/11)**. Mức rủi ro thấp vì hành vi được 460 test giữ nguyên, nhưng vẫn nên cả nhóm chạy thử 3 kịch bản demo sau khi merge.

---

## 6. Việc có thể làm tiếp (nếu còn giờ, sau khi đã có URL thật)

| Việc | Lợi ích |
|---|---|
| `POST /api/chat/stream` (SSE) dùng `graph.astream(stream_mode="updates")` | Dòng "Đang kiểm tra…" theo từng node thật (UI-04), không phải chờ cả lượt |
| Đưa sơ đồ Mermaid ở mục 3 vào slide kiến trúc | Giám khảo thấy được graph chạy thật |

## Phụ lục: công cụ AI đã dùng
- **Claude Code** (Anthropic): hỗ trợ viết lại graph, viết test, đo hiệu năng và viết báo cáo. Kiên đã chạy toàn bộ test trước khi commit.
