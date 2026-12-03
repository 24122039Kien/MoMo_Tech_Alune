# Alune

Trợ lý tài chính AI cho sinh viên: dám nói "có", "chưa" hoặc "đừng", và luôn chứng minh vì sao. Dự án dự thi **MoMo Tech Contest 2026**.

> Trạng thái: **baseline** (khung monorepo). README đầy đủ theo yêu cầu nộp bài sẽ được viết ở task KI-12, gồm: tài sản có sẵn, thư viện OSS, công cụ AI đã dùng và nguồn dữ liệu.

## Cấu trúc

```
├── plan_and_report/   # plan, implementation plan, câu hỏi/trả lời của nhóm, quy ước git
├── backend/           # FastAPI (Python 3.12): API, LLM, Scam Guard, ML (alune/ml)
├── web/               # Next.js 16 + TypeScript + Tailwind
├── notebooks/         # EDA, thử nghiệm ML (không deploy)
├── submission/        # nguồn slide, guide, kịch bản video
└── Docs/              # tài liệu tham khảo HLBVN (chỉ đọc)
```

Chi tiết xem [plan_and_report/implementation_plan.md](plan_and_report/implementation_plan.md).

**Đọc trước khi code:**
- [plan_and_report/flows.md](plan_and_report/flows.md): sơ đồ flow (đơn giản → chi tiết) và kịch bản kiểm thử
- [plan_and_report/decisions_2811.md](plan_and_report/decisions_2811.md): quyết định, phạm vi, lịch tới 03/12
- [plan_and_report/judge_rules.md](plan_and_report/judge_rules.md): luật và ngưỡng của LLM judge
- [web/DESIGN.md](web/DESIGN.md): hệ thiết kế giao diện

## Chạy local

**Backend** (cần Python 3.12):

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -c requirements-lock.txt -e ".[dev]"
cp .env.example .env
uvicorn alune.main:app --reload       # http://localhost:8000/api/health
pytest -q && ruff check . && ruff format --check .
```

**Web** (cần Node.js 24 LTS):

```bash
cd web
npm ci
cp .env.example .env.local
npm run dev                           # http://localhost:3000
```

## LLM gateway, eval và smoke test (backend)

- **Gateway** (`backend/alune/llm/providers/`): mọi agent gọi LLM qua `await get_gateway().chat(role, ChatRequest(...))`. Provider và chuỗi fallback theo role nằm trong `backend/alune/llm/llm_providers.yaml`, key nằm trong `.env` (`*_API_KEY_1`, `*_API_KEY_2`…). Chuỗi nào cũng kết thúc bằng `template`: khi mọi provider lỗi, hết ngân sách ngày (`DAILY_BUDGET_USD`) hoặc `LLM_DISABLED=1`, kết quả có `is_template = True` và code tự dựng câu trả lời.
- **Eval** (`backend/eval/`): `python -m eval.run_eval --url http://localhost:8000 --label <cấu-hình>` chạy `cases.yaml` qua `/api/chat` thật, chấm bằng code + LLM judge, ghi `eval/reports/<label>.md`. `--compare` ra bảng so sánh các lần chạy; `--review-sample 30` và `--agreement` đo độ đồng thuận judge với người chấm.
- **Harness gate** (`backend/eval/harness_gate.py`): cả bộ case chạy qua graph thật không có model, chấm bằng code, chạy trong CI ở mọi PR. Sensor nào đã qua thì không được trượt lại (ratchet). Xem [HARNESS.md](HARNESS.md).
- **Kiểm thử ngoài** (cũng chạy trong CI, job `promptfoo` và `data-quality`; chạy tay như sau): `cd backend/promptfoo && npx promptfoo@latest eval -c promptfooconfig.yaml --no-cache` (8 test an toàn qua HTTP, cần API ở :8000) và `python data_checks/validate_personas.py` (Great Expectations trên dữ liệu demo, cài `data_checks/requirements.txt` trước).
- **Smoke test**: `python scripts/smoke_test.py --url https://<backend>` chạy luồng demo trên bản đã deploy. Có workflow chạy tay "Smoke test (deployed API)" trên GitHub.
- **Docker**: `docker build -t alune-api backend` rồi `docker run --env-file backend/.env -p 8000:8000 alune-api`.

## Đồng bộ hợp đồng API (backend → web)

Sau khi sửa `backend/alune/schemas.py` hoặc thêm endpoint:

```bash
cd backend && python scripts/export_openapi.py   # ghi web/lib/openapi.json
cd ../web && npm run gen:types                   # ghi web/lib/types.gen.ts
```

CI sẽ báo lỗi nếu hai file này không khớp với code.

## Quy trình đóng góp

Theo [plan_and_report/branch_git.md](plan_and_report/branch_git.md) và [plan_and_report/rule.md](plan_and_report/rule.md):
- Nhánh đặt tên `<type>/<member>/<feature>`.
- Commit theo dạng `type(scope): mô tả`.
- Mở PR vào `main`, reviewer theo lịch xoay vòng trong rule.md mục 4.
- **Không squash** khi merge.

Sau khi clone, cài git hook một lần để kiểm tra tên nhánh và commit message:

```bash
git config core.hooksPath .githooks
```
