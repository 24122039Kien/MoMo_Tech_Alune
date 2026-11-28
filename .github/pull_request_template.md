## PR này làm gì
<!-- 1–3 câu. Ghi task ID: KI-xx / TU-xx / TA-xx -->

Task:

## Cách kiểm tra
- [ ] Backend: `ruff check .` · `ruff format --check .` · `pytest -q`
- [ ] Web: `npm run lint` · `npm run typecheck` · `npm run build`
- [ ] Không áp dụng (chỉ sửa tài liệu)

Các bước thử tay:

## Ảnh chụp màn hình
<!-- Bắt buộc nếu sửa UI. Xóa mục này nếu không có -->

## Hợp đồng
- [ ] Không đụng hợp đồng
- [ ] Có sửa `schemas.py` / `ml/service.py` / DB → đã báo nhóm, đã sinh lại `openapi.json` + `types.gen.ts`, **cần 2 approve**

## Reviewer theo lịch xoay vòng
<!--
Ngày chẵn = Xuôi: Kiên → Tu, Tu → Tài, Tài → Kiên
Ngày lẻ  = Ngược: Kiên → Tài, Tài → Tu, Tu → Kiên
Chi tiết: plan_and_report/rule.md mục 4
-->
Hôm nay: Xuôi / Ngược → reviewer:

## Tự kiểm trước khi mở PR
- [ ] Tên nhánh `<type>/<member>/<feature>`
- [ ] Commit dạng `type(scope): mô tả`, không có dòng ghi công của công cụ AI
- [ ] Đã `git merge origin/main` mới nhất, không còn conflict
- [ ] Không có secret, `.env`, `kaggle.json`, dữ liệu thô
