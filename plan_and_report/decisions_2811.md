# CHỐT 28/11 — Làm gì, ai làm, bỏ gì (còn 5 ngày)

> Viết 28/11/2026. Hạn nộp: **23:59 03/12**, nhóm tự đặt hạn nộp sớm 18:00 03/12.
> Sơ đồ flow và kịch bản kiểm thử: [flows.md](flows.md).
> File này **ưu tiên hơn** plan.md và implementation_plan.md nếu mâu thuẫn. Ai không đồng ý một dòng thì nhắn nhóm trong hôm nay. Không ai phản đối thì coi như đã chốt.

---

## 0. Tình hình (đọc code ngày 28/11)

| Phần | Trạng thái |
|---|---|
| LLM gateway, judge, eval harness | Đã vào `main` |
| Graph agent (router, 3 sub-agent, composer, verifier) | Xong, 102 test pass, nhánh `feat/kien/agent-graph` chờ Tu review |
| Rate limit, cache, semaphore | Nhánh `feat/tai/backend-scaling`, **xung đột** với nhánh Kiên ở `config.py` và `.env.example` |
| `/api/chat`, session | **Chưa có** |
| ML thật (features, model, SHAP, what-if) | **Chưa có**, đang dùng `DemoToolbox` (số giả) |
| Scam Guard thật | **Chưa có**, đang dùng regex tạm |
| **Giao diện (web/)** | **Chưa có màn hình nào**, rủi ro lớn nhất |
| Deploy | Chưa có |

## 1. Phạm vi đã chốt

**Không thêm agent mới.** Giữ 3 sub-agent: Credit, Plan, Scam. Cái thiếu bây giờ là dữ liệu thật và giao diện, không phải thêm agent.

| Mức | Việc |
|---|---|
| **P0, không có thì không nộp** | `/api/chat` + session; giao diện 4 màn (chọn persona, ví, chat có chip bằng chứng, chuyển tiền + Scam Guard); model thật thay `DemoToolbox`; mức tự chủ A–D + thẻ xác nhận; deploy; slide, video, guide, README |
| **P1, nên có** | Thang thoát + `meta.exit`; khuôn thông báo 4 phần; kiểm định judge (mục 4 của judge_rules.md); PSI monitoring; TF-IDF + SVM cho scam |
| **P2, nếu còn giờ** | PhoBERT int8 (chỉ làm thí nghiệm, lên slide); Berka và UCI Taiwan làm đối chứng |
| **Cắt** | nhiều backend Render free + tự ping; Alfa, GRU, CatBoost; Ops cockpit; persona Dũng |

> **Cập nhật 30/11 (Kiên):** graph đã được viết lại bằng **LangGraph** (`StateGraph`, fan-out bằng `Send`, `recursion_limit`), giữ nguyên hành vi và toàn bộ test. Lý do và số đo: [Docs/report04.md](../Docs/report04.md).

## 2. Quyết định kỹ thuật

### 2.1 Graph
Giữ graph của Kiên (khung DAG, bên trong có vòng agent và vòng tự sửa, đều có giới hạn). Bổ sung:
- **Tự sửa tối đa 2 lần**, dừng sớm nếu lần sau không giảm số lỗi.
- **6 lối ra**, ghi vào `meta.exit`:

| Lối ra | Khi nào |
|---|---|
| `answered` | Verifier và judge đều qua ngay |
| `revised` | Qua sau khi sửa |
| `partial` | Bỏ bớt block sai, giữ phần đúng |
| `clarify` | Thiếu giá hoặc tên món: hỏi lại người dùng (cần session) |
| `template` | LLM lỗi hoặc hết ngân sách |
| `handoff` | Lừa đảo nguy cơ cao hoặc câu ngoài phạm vi: chặn, đưa hotline |

### 2.2 Mức tự chủ theo rủi ro
Trợ lý **không bao giờ tự làm hành động có tiền**. Nó trả về `pending_action`, và **code** xếp mức theo luật trong `backend/alune/policy.yaml`:

| Mức | Điều kiện | Xử lý |
|---|---|---|
| **A. Tự động** | Chỉ đọc dữ liệu; nạp heo đất ≤ 200.000đ vào heo của chính mình | Làm luôn, hiện nút **Hoàn tác** trong 10 giây |
| **B. Xác nhận 1 chạm** | Chuyển cho người đã từng nhận ≤ 2.000.000đ; trả góp trong hạn mức | Thẻ xác nhận: số tiền, người nhận, phí, kỳ hạn |
| **C. Xác nhận tăng cường** | Người nhận lần đầu; số tiền > 3 lần mức chuyển thường lệ; scam `medium` | Hỏi lý do chuyển tiền, đếm ngược 10 giây, nhập mã xác nhận giả lập |
| **D. Chặn** | Scam `high`; tài khoản trong danh sách bị báo cáo | Không cho làm; hiện dấu hiệu, hotline, lựa chọn an toàn |

- `pending_action` gồm `action_id`, `type`, `amount`, `recipient`, `level`, `expires_at` (5 phút), `reasons_vi`.
- Bấm xác nhận thì gọi `POST /api/actions/{action_id}/confirm`. **Backend xếp mức lại từ đầu**, không tin dữ liệu frontend gửi. Mỗi `action_id` chỉ dùng được 1 lần (idempotency).
- Cần sửa `schemas.py`: thêm `pending_action` vào `ChatResponse`; thêm `exit` và `steps` (danh sách bước: tên agent, trạng thái, thời gian, đã có sẵn trong `TurnState.timeline`) vào `ChatMeta`, để bảng "Cách Alune hoạt động" và dòng "Đang kiểm tra…" của DESIGN.md có dữ liệu. **Đã chốt trong file này**, Kiên sửa trong 1 PR kèm `types.gen.ts`.

### 2.3 Khuôn thông báo
Mọi thông báo và câu trả lời quan trọng có 4 phần:
1. **Chuyện gì:** 1 câu, nói quyết định trước.
2. **Vì sao:** 1–3 dấu hiệu hoặc số liệu, có chip bằng chứng.
3. **Nên làm gì:** đúng 1 nút chính.
4. **Lối thoát:** lựa chọn an toàn, hoặc Hoàn tác.

3 mức hiển thị, Tài làm UI:

| Mức | Dùng khi | Màu |
|---|---|---|
| Thông tin | Kết quả, mẹo | Trung tính |
| Cảnh báo | Mức C; vượt ngưỡng chi trả | Vàng |
| Nguy hiểm | Mức D | Đỏ |

Mức đỏ chỉ dùng cho mức D, để người dùng không bị mệt cảnh báo mà bỏ qua. Câu chữ mô tả hành vi bằng số, không chê người dùng (luật R8 của judge).

### 2.4 Judge
Xem [judge_rules.md](judge_rules.md): 9 luật R1–R9, mức Critical/Major/Minor, cách kiểm định bằng nhãn tay, ngưỡng phát hành. Đã cài vào `judge.py` (rubric v2).

### 2.5 Model và dữ liệu (Tu)

| Bài toán | Dataset | Model | Vào app |
|---|---|---|---|
| Credit | Home Credit (Kaggle) | Logistic regression (scorecard) so với LightGBM; calibration isotonic; TreeSHAP | LightGBM nếu tốt hơn rõ ràng, nếu không thì scorecard |
| Credit, đối chứng | UCI Taiwan, Berka (P2) | Cùng bộ model | Không, chỉ lên slide |
| Scam | SMS tiếng Việt 2026 (CC BY 4.0) + bộ 2017 + tin tự viết theo 6 kịch bản | Rule, TF-IDF + SVM, LLM; PhoBERT int8 nếu kịp | Rule + TF-IDF/SVM + LLM khi chưa chắc |

- Persona An/Bình/Chi: sinh 9 tháng giao dịch, **khớp các con số đang có trong `DemoToolbox`**, để graph và test không lệch.
- Model thật vào app qua `MLToolbox` (cùng interface `Toolbox`). Chọn bằng `ML_IMPL=real`. Giữ `DemoToolbox` cho test.
- Mọi lần train đều ghi bằng MLflow chạy local: cùng cách chia dữ liệu, cùng seed, cùng chỉ số (AUC, PR-AUC, KS, Brier).

### 2.6 Monitoring
Viết `backend/alune/ml/monitoring.py` + script xuất báo cáo.

| Chỉ số | Báo động khi |
|---|---|
| PSI từng feature (so với dữ liệu train) | > 0,2 |
| Phân bố bậc T0/T1/T2 | Lệch > 10 điểm % |
| Grounding rate | < 95% |
| Judge pass | < 90% |
| Fallback | > 10% |
| Latency p95 | > 15 giây |
| Chi phí | > 80% `DAILY_BUDGET_USD` |
| Recall scam trên tập test | < 90% |

### 2.7 Deploy
- **Backend:**
  1. Ưu tiên **AWS Free plan** cho tài khoản mới (credit 100–200$, không bị trừ tiền nếu không nâng cấp): EC2 2 GB ở Singapore, Docker, Caddy cho `https`.
  2. Dự phòng **Render Starter** (7$/tháng, tính theo giây, khoảng 2–3$ cho đợt thi).
  3. **Chỉ 1 backend.** Không dùng Render free (ngủ sau 15 phút, 750 giờ/tháng cho cả workspace).
- **Frontend:** Vercel.
- **LLM:** gateway hiện tại. Thử thêm Bedrock làm provider nếu tài khoản AWS dùng được Claude.
- Giữ 1 cơ chế giới hạn đồng thời: `MAX_CONCURRENT_CHATS` của graph. Semaphore LLM trong nhánh của Tài chỉ giữ nếu đo được là cần.
- **Hạn chót:** tối 30/11 phải có URL chạy thật. Không xong AWS thì chuyển ngay sang Render Starter.

### 2.8 Thiết kế giao diện
- Hệ thiết kế nằm ở [web/DESIGN.md](../web/DESIGN.md), theo định dạng DESIGN.md (tham khảo awesome-design-md, MIT): màu, chữ, khoảng cách, component, mức xác nhận A–D, khuôn thông báo, giọng văn tiếng Việt.
- Token đã nối vào `web/app/globals.css` (Tailwind v4 `@theme`). Component dùng class (`bg-brand`, `bg-danger-bg`...), **không viết mã màu trực tiếp**.
- `web/AGENTS.md` trỏ tới DESIGN.md, nên khi Tài nhờ AI sinh màn hình, giao diện tự giữ một phong cách.
- Màu thương hiệu là xanh ngọc (jade), **không dùng hồng MoMo và logo MoMo**, để tránh bị coi là mạo danh.
- Desktop chia 2 cột: app bên trái, bảng "Cách Alune hoạt động" bên phải (các agent đã chạy, tool đã gọi, bằng chứng, kết quả verifier), để giám khảo xem trên laptop thấy được AI đang làm gì.

## 3. Phân việc và lịch

| Ngày | Kiên | Tu | Tài |
|---|---|---|---|
| **28/11** | Sửa xung đột với nhánh Tài, merge graph; bắt đầu session + `/api/chat` | Review và merge graph của Kiên; sinh giao dịch 3 persona; tải Home Credit | **Chuyển sang frontend**: chọn persona, ví (dữ liệu giả), khung chat |
| **29/11** | Xong `/api/chat`; sửa schema (`pending_action`, `exit`); thang thoát | Features + `tx_ids`; scorecard + LightGBM + calibration + SHAP | Chat gọi `/api/chat` thật; chip bằng chứng; các thẻ (credit, plan, scam, what-if) |
| **30/11** | Mức tự chủ A–D + `/api/actions/.../confirm`; Scam Guard (rule + classifier); **deploy** | `MLToolbox` (decide, what-if); TF-IDF + SVM; dataset scam 6 kịch bản | Màn chuyển tiền + Scam Guard; thẻ xác nhận A–D; khuôn thông báo |
| **01/12** | Sửa lỗi tích hợp; chạy thử với key thật | **Chạy eval thật** + kiểm định judge; PSI; model card | Responsive, hoàn thiện UX; quay thử video |
| **02/12** | README kỹ thuật, khai báo công cụ AI | Slide phần ML/AI, số liệu eval | Slide, guide 1 trang, **video** |
| **03/12** | Release gate (judge_rules.md mục 5), **đóng băng deploy**, nộp trước 18:00 | | |

**Luật làm việc trong 5 ngày này:**
- Sửa `schemas.py` phải báo nhóm và đi kèm `types.gen.ts` mới trong cùng PR.
- PR nhỏ, review trong vòng 2 giờ. Người review không trả lời kịp thì tác giả tự merge nếu CI xanh và đã nhắn nhóm.
- Đúng 21:00 mỗi tối sync 15 phút: mỗi người nói đã xong gì, mai làm gì, đang kẹt gì.
- Bị kẹt hơn 1 giờ thì hỏi ngay, không ngồi một mình.

## 4. Việc cần người thật làm

- [ ] Một người chưa từng có tài khoản AWS đăng ký **Free plan** (bước nhập thẻ và OTP phải tự làm).
- [ ] Tu đăng nhập Kaggle và **chấp nhận điều khoản** Home Credit trước khi tải.
- [ ] Cả nhóm chốt kịch bản của Chi: giữ "phí hồ sơ vay" hay đổi sang "giả danh công an" (D5 trong painpoint_analysis.md). **Mặc định nếu tối nay chưa chốt: giữ "phí hồ sơ vay"**, vì code và test đã chạy theo kịch bản này; "giả danh công an" đưa vào bộ eval.
- [ ] Gửi khảo sát người dùng nếu còn kịp, để có bằng chứng cho P6 (người dùng không tin AI).
