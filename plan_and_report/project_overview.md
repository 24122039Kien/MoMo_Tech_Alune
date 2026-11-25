# Giới thiệu dự án Alune

**Alune** là trợ lý tài chính cá nhân và thanh toán tích hợp AI dành cho sinh viên, chạy trên nền tảng một ví điện tử mô phỏng. Dự án được phát triển để dự thi **MoMo Tech Contest 2026**, kết hợp giữa hai chủ đề: **Trợ lý AI (Thanh toán & Tài chính)** và **Chống lừa đảo**.

> **Lưu ý trạng thái hiện tại:** Mã nguồn trong repository hiện đang ở giai đoạn **baseline** (khung monorepo với `schemas.py` hợp đồng API đầy đủ, endpoint `/api/health` và giao diện Next.js cơ bản). Kiến trúc và các luồng hoạt động chi tiết dưới đây được tổng hợp từ tài liệu thiết kế của nhóm (`plan_and_report/plan.md` và `plan_and_report/implementation_plan.md`).

---

## 1. Mục đích của dự án

Sinh viên (18–23 tuổi) là nhóm người dùng có tần suất sử dụng ví điện tử cao nhưng thường chưa có thu nhập cố định và chưa có lịch sử tín dụng (hệ thống ngân hàng truyền thống thường trả về "N/A"). Điều này dẫn đến bốn vấn đề lớn:

1. **Quyết định chi tiêu theo cảm tính:** Không biết chính xác sức chi trả của bản thân khi muốn mua sắm khoản lớn (laptop, điện thoại, học phí...), dễ dẫn đến mất cân đối dòng tiền.
2. **Bị từ chối nhưng không biết cách cải thiện:** Các hệ thống chấm điểm truyền thống chỉ trả về "duyệt" hoặc "từ chối" như một hộp đen, không cho người dùng lộ trình cụ thể để đạt điều kiện.
3. **Thiếu niềm tin vào chatbot tài chính:** Các trợ lý AI thông thường hay trả lời chung chung hoặc tự suy diễn/bịa số liệu, khiến người dùng không dám tin tưởng để ra quyết định tài chính.
4. **Dễ trở thành mục tiêu lừa đảo khi thiếu tiền:** Khi cần tiền gấp, sinh viên dễ sập bẫy các app vay đòi "phí hồ sơ/giải ngân", việc nhẹ lương cao hoặc shop giả mạo.

**Mục tiêu của Alune:**
- Xây dựng một trợ lý tài chính **dám nói "có", "chưa" hoặc "đừng"** thay vì khuyến khích vay bằng mọi giá.
- **Evidence-first (Mọi khẳng định đều có bằng chứng):** Mọi con số và khuyến nghị đều gắn với giao dịch hoặc chỉ số thực tế để người dùng tự kiểm chứng.
- **Don't reject, negotiate:** Khi chưa đủ điều kiện, trợ lý không chỉ từ chối mà đề xuất phương án thay thế (ưu tiên tích lũy trước — *Save-Now-Pay-Later*) và lộ trình cải thiện cụ thể (*What-if*).
- **Bảo vệ chủ động:** Tích hợp lá chắn chống lừa đảo (**Scam Guard**) ngay trong luồng chuyển tiền và tư vấn lối thoát tài chính an toàn.

---

## 2. Kiến trúc tổng quan

Dự án tổ chức theo mô hình monorepo gồm 2 phần chính (giao tiếp qua REST API với hợp đồng dữ liệu đồng bộ từ `backend/alune/schemas.py` sang `web/lib/types.gen.ts`):

- **Frontend (`web/`):** Next.js 16 + TypeScript + Tailwind CSS (hướng mobile-first PWA), hiển thị ví mô phỏng, khung chat với trợ lý, thẻ bằng chứng tương tác, bảng so sánh phương án thanh toán và cảnh báo lừa đảo.
- **Backend (`backend/`):** FastAPI (Python 3.12) kết hợp:
  - **ML & Scoring (`alune/ml/`):** Sinh dữ liệu tổng hợp (5.000 sinh viên ảo), trích xuất 25–35 đặc trưng hành vi kèm danh sách `tx_ids`, chấm điểm tín dụng (Rule Scorecard + LightGBM + TreeSHAP) và tìm lộ trình *What-if*.
  - **Domain Logic (`alune/domain/plan.py`):** Tính toán các phương án thanh toán và dòng tiền bằng code thuần (LLM không tự tính toán).
  - **LLM Orchestrator & Evidence Verifier (`alune/llm/`):** Điều phối tool calling và kiểm chứng lại toàn bộ con số, quyết định trong câu trả lời của LLM.
  - **Scam Guard (`alune/scam/`):** Phát hiện dấu hiệu lừa đảo 2 tầng (Rules + LLM Classifier).

---

## 3. Luồng hoạt động chi tiết

### 3.1. Kiến trúc xử lý dữ liệu và phản hồi tổng thể

```mermaid
flowchart TD
    U["Người dùng / BGK (Web UI)"] -->|"1. Chọn Persona hoặc gửi yêu cầu"| API["FastAPI Backend + Session Overlay"]
    
    API -->|"Chat / Tư vấn mua sắm"| LLM["LLM Orchestrator (Tool Calling)"]
    API -->|"Chuyển tiền / Kiểm tra tin nhắn"| SG["Scam Guard (Tầng 1: Rules + Tầng 2: LLM)"]
    
    LLM -->|"Gọi tools"| ML["ML Service (Features, Scoring, SHAP, What-if)"]
    LLM -->|"Gọi tools"| PLAN["Plan Calculator (Code thuần)"]
    LLM -->|"Gọi tools"| SG
    
    ML -->|"Dữ liệu + evidence_id"| LLM
    PLAN -->|"Phương án + dòng tiền + evidence_id"| LLM
    
    LLM -->|"JSON có cấu trúc (answer_blocks + evidence_ids)"| VER["Evidence Verifier (Kiểm chứng số liệu & quyết định)"]
    VER -->|"Sai số / Thiếu bằng chứng"| LLM
    VER -->|"Hợp lệ"| UI["Trả về UI: Câu trả lời + Thẻ bằng chứng + Biểu đồ"]
    SG -->|"Rủi ro cao"| BLOCK["Chặn mềm + Cảnh báo trích dẫn + Gợi ý an toàn"]
```

### 3.2. Các luồng nghiệp vụ chính

#### Luồng 1: Khởi tạo phiên dùng thử (Persona & Session Overlay)
1. Người dùng vào ứng dụng và chọn 1 trong các persona sinh viên mẫu (ví dụ: **An** — thu nhập làm thêm đều; **Bình** — thu nhập thất thường, chi tiêu biến động; **Chi** — đang cần tiền gấp và gặp tin nhắn vay lừa đảo).
2. Backend cấp `session_token` thông qua `POST /api/session`.
3. Mọi thao tác phát sinh trong lúc dùng thử (chuyển tiền, nạp heo đất) được lưu vào lớp phủ riêng theo từng session (`session_events`), không làm thay đổi dữ liệu gốc của persona. Nhờ đó nhiều người có thể thử nghiệm cùng một persona song song mà không ảnh hưởng lẫn nhau, và có thể đặt lại trạng thái bất kỳ lúc nào qua `/api/session/reset`.

#### Luồng 2: Chấm điểm Credit Readiness & Lộ trình What-if
1. Hệ thống tổng hợp các đặc trưng từ lịch sử giao dịch ví (nhịp thu nhập, **tháng thu nhập thấp nhất**, tỷ lệ chi thiết yếu, độ biến động chi tiêu, lịch sử trả hóa đơn đúng hạn, nhịp nạp heo đất, giao dịch P2P...). Mỗi đặc trưng lưu kèm danh sách `tx_ids` đóng góp.
2. Mô hình chấm điểm (Scorecard luật minh bạch + LightGBM đã hiệu chỉnh xác suất) xếp hạng người dùng vào các bậc **T0** (chỉ tích lũy), **T1** (hạn mức nhỏ 1–3 triệu) hoặc **T2** (3–8 triệu).
3. **TreeSHAP** trích xuất top 3 yếu tố tích cực và top 3 yếu tố tiêu cực, chuyển thành giải thích tiếng Việt kèm `evidence_id`.
4. Nếu người dùng ở bậc thấp, thuật toán **What-if** tìm thay đổi nhỏ nhất trên các yếu tố người dùng tự điều chỉnh được (ví dụ: tiết kiệm thêm mỗi tuần, trả hóa đơn đúng hạn trong N tháng) để đưa ra lộ trình lên bậc.

#### Luồng 3: Tư vấn mua sắm & Kiểm chứng bằng chứng (Chat + Evidence Verifier)
1. Người dùng đặt câu hỏi tự nhiên (ví dụ: *"Mình muốn mua laptop 15 triệu, trả góp được không?"*).
2. **LLM Orchestrator** gọi các tool nội bộ (`score_user`, `plan_purchase`, `what_if`, `get_transactions`...).
3. **Plan Calculator** kiểm tra điều kiện từ kết quả chấm điểm và tính toán khả năng chi trả dựa trên nguyên tắc an toàn: *khoản trả hằng tháng không vượt quá ngưỡng % thu nhập của tháng thấp nhất trong 6 tháng gần nhất*. Từ đó sinh ra các phương án hợp lệ (`pay_now`, `snpl`, `installment`, `wait`) cùng bảng dòng tiền dự kiến.
4. LLM tổng hợp câu trả lời dưới dạng JSON có cấu trúc, gắn `evidence_id` vào từng khối nội dung (`answer_blocks`).
5. **Evidence Verifier** (chạy bằng code) kiểm tra:
   - Mọi con số tiền, phần trăm, thời gian trong văn bản phải khớp với dữ liệu trong `evidence` tương ứng.
   - Khuyến nghị (`recommendation.type`) phải khớp với quyết định do code tính (`decision.status`), ngăn LLM tự ý đổi quyết định.
   - Nếu vi phạm, hệ thống yêu cầu LLM sinh lại; nếu vẫn sai sẽ loại bỏ block không có căn cứ hoặc chuyển sang fallback template.
6. Giao diện hiển thị câu trả lời kèm các chip bằng chứng; người dùng bấm vào chip sẽ mở danh sách các giao dịch gốc đã tạo nên kết luận đó.

#### Luồng 4: Lá chắn chống lừa đảo trong luồng chuyển tiền (Scam Guard)
1. Khi người dùng thực hiện chuyển tiền (`POST /api/transfer`) hoặc dán tin nhắn/thông tin đáng ngờ vào `POST /api/scam/check`, dữ liệu đi qua 2 tầng kiểm tra:
   - **Tầng 1 (Rules):** Kiểm tra các tín hiệu nhanh như người nhận lần đầu kèm số tiền lớn bất thường, tài khoản nằm trong danh sách báo cáo, từ khóa nhạy cảm (*"phí hồ sơ"*, *"phí giải ngân"*, *"việc nhẹ lương cao"*...) và ngữ cảnh giục gấp.
   - **Tầng 2 (LLM Classifier):** Phân loại kịch bản lừa đảo (`advance_fee_loan`, `job_scam`, `fake_shop`...) và bắt buộc trích nguyên văn đoạn văn bản đầu vào (`quote`) làm bằng chứng (code tự động loại bỏ các tín hiệu nếu `quote` không phải chuỗi con nguyên văn).
2. Nếu mức độ rủi ro là **high** và người dùng chưa xác nhận cảnh báo, API chuyển tiền trả về mã `409` kèm kết quả phân tích để UI thực hiện **chặn mềm** (hiển thị cảnh báo, các dấu hiệu trích dẫn, đếm ngược xác nhận).
3. Ngay sau khi cảnh báo, hệ thống gợi ý các lựa chọn an toàn thay thế (`safe_alternatives`) như mở kế hoạch tích lũy hợp pháp hoặc liên hệ người thân/hotline.

---

## 4. Thuật ngữ chuyên ngành cốt lõi (Fintech, AI & Anti-Fraud)

Các thuật ngữ chuyên ngành chuẩn dùng trong tài liệu kỹ thuật, slide bảo vệ và giao tiếp với Hội đồng chuyên môn (CTO / Head of AI & Data):

### 4.1. Credit Risk & Digital Lending (Tín dụng số & Quản trị rủi ro)
- **Thin-file / Credit Invisible:** Nhóm người dùng chưa có hoặc có rất ít dữ liệu tại trung tâm tín dụng truyền thống (CIC), thường bị hệ thống cũ trả về "N/A".
- **Alternative Credit Scoring:** Chấm điểm tín dụng thay thế dựa trên dữ liệu hành vi số (dòng tiền ví điện tử, lịch sử thanh toán hóa đơn, nhịp tiết kiệm).
- **Probability of Default (PD) & Probability Calibration:** Xác suất vỡ nợ được hiệu chỉnh (Isotonic / Platt scaling) để điểm số phản ánh đúng xác suất rủi ro thực tế.
- **Graduated Credit Ladder:** Cơ chế cấp hạn mức theo bậc thang (T0 → T1 → T2), mở rộng dần dựa trên kỷ luật hành vi được chứng minh.
- **Affordability & Worst-Month DTI (Debt-to-Income):** Đánh giá tỷ lệ nghĩa vụ trả nợ trên thu nhập; Alune áp dụng chuẩn bảo thủ theo **tháng thu nhập thấp nhất** thay vì trung bình.
- **Save-Now-Pay-Later (SNPL) & Responsible Lending:** Mô hình tích lũy trước khi chi tiêu và cho vay có trách nhiệm, ưu tiên an toàn dòng tiền cho người trẻ.
- **Champion–Challenger Framework:** Kiến trúc vận hành song song mô hình chuẩn minh bạch (Rule Scorecard) và mô hình học máy (LightGBM) để kiểm soát rủi ro chuyển miền (*domain shift*).

### 4.2. Explainable AI (XAI) & Machine Learning
- **TreeSHAP (SHapley Additive exPlanations):** Giải thích định lượng mức độ đóng góp cục bộ của từng đặc trưng hành vi lên kết quả chấm điểm.
- **Counterfactual Explanations (What-if Analysis):** Phân tích phản chứng — tìm thay đổi nhỏ nhất trên các biến người dùng tự kiểm soát được (*actionable features*) để nâng bậc tín dụng.
- **AUC-ROC, KS Statistic & Brier Score:** Bộ chỉ số đánh giá mô hình rủi ro tín dụng: khả năng phân tách nhóm tốt/xấu (AUC, Kolmogorov–Smirnov) và độ chính xác của xác suất dự báo (Brier).
- **Model Card:** Hồ sơ minh bạch mô hình (nguồn dữ liệu, phạm vi áp dụng, metric, giới hạn và thiên lệch).

### 4.3. AI Engineering & Guardrails (Kỹ thuật LLM & Kiểm soát)
- **Deterministic Tool Calling:** Tách bạch hoàn toàn phần tính toán tài chính sang code thuần; LLM chỉ đóng vai trò điều phối (*Orchestrator*) và diễn đạt ngôn ngữ tự nhiên.
- **Evidence Grounding & Hallucination Guardrails (Verifier):** Cơ chế hậu kiểm bắt buộc mọi con số và quyết định của LLM phải khớp với dữ liệu gốc (`evidence_id`), đo lường bằng **Grounding Rate**.
- **Human-in-the-Loop (HITL) / Action Gating:** Cổng kiểm soát (`interrupt`) buộc người dùng xác nhận tường minh trước mọi thao tác thay đổi trạng thái tiền tệ.
- **Circuit Breaker & Graceful Degradation:** Cơ chế ngắt mạch khi provider LLM gặp sự cố hoặc vượt ngân sách, tự động chuyển sang chuỗi dự phòng và kết thúc bằng *fallback template*.

### 4.4. Anti-Fraud & Privacy (Chống lừa đảo & Bảo mật)
- **Advance-Fee Fraud & Smishing:** Kịch bản lừa đảo thu phí trước giải ngân ("phí hồ sơ") và lừa đảo qua tin nhắn (SMS phishing).
- **Defense-in-Depth (Hybrid Rule + Classifier):** Phòng thủ đa tầng kết hợp luật tất định (từ khóa, danh sách đen, bất thường giao dịch) và bộ phân loại ngữ nghĩa (PhoBERT ONNX / LLM).
- **Inline Friction / Soft-Block:** Can thiệp trực tiếp trong luồng chuyển tiền bằng độ trễ có chủ đích (đếm ngược cảnh báo + trích dẫn nguyên văn dấu hiệu) để ngắt tâm lý vội vàng của nạn nhân.
- **Privacy by Design (PII Masking & Pseudonymization):** Che/ẩn danh thông tin định danh cá nhân trước khi ghi log hoặc gửi qua LLM bên ngoài.

### 4.5. Tác dụng thực tế của việc chuẩn hóa các thuật ngữ này
- **Về mặt kỹ thuật & sản phẩm:**
  - *Tách bạch trách nhiệm rõ ràng:* Các khái niệm `Deterministic Tool Calling`, `Evidence Grounding` và `Worst-Month DTI` giúp đội ngũ kỹ thuật chốt nguyên tắc **code tính toán, LLM chỉ diễn đạt**, triệt tiêu rủi ro AI bịa số liệu tài chính.
  - *Kiểm soát rủi ro vận hành:* `Champion–Challenger`, `Circuit Breaker` và `HITL Action Gating` đảm bảo hệ thống luôn có phương án dự phòng khi model hoặc LLM gặp sự cố, đồng thời không bao giờ tự ý thực hiện giao dịch tiền.
  - *Bảo vệ người dùng có chiều sâu:* `Graduated Credit Ladder`, `SNPL` và `Inline Friction` biến hệ thống từ công cụ "duyệt/từ chối" thụ động thành trợ lý đồng hành, vừa bảo vệ sinh viên khỏi nợ xấu, vừa ngắt kịp thời các giao dịch lừa đảo.
- **Về mặt thuyết trình & bảo vệ trước Hội đồng chuyên môn (CTO / Head of AI & Data):**
  - *Chứng minh năng lực chuyên môn sâu:* Sử dụng đúng ngôn ngữ ngành (PD Calibration, KS/Brier, TreeSHAP, Counterfactual, Domain Shift) giúp BGK thấy đây là một kiến trúc AI/Fintech bài bản chứ không phải một "AI wrapper" mỏng.
  - *Thể hiện sự trung thực khoa học:* Khi chủ động đề cập `Domain Shift` và `Model Card`, nhóm biến điểm yếu về dữ liệu mô phỏng thành điểm cộng về tư duy triển khai thực tế.

---

## 5. Lựa chọn cấu hình đề xuất

Cấu hình tối ưu nhằm đảm bảo độ ổn định, chi phí thấp và độ trễ tốt trong suốt thời gian chấm thi:

| Thành phần | Lựa chọn đề xuất | Lý do |
|---|---|---|
| **Backend & ML Runtime** | **FastAPI (Python 3.12)** + Pydantic v2 | Cùng ngôn ngữ với LightGBM, TreeSHAP, LangGraph; hỗ trợ `async` khi chờ LLM và tự xuất `openapi.json` → `types.gen.ts` cho Next.js. |
| **Database** | **SQLite** (dev/test) → **PostgreSQL** (deploy) | Chuyển đổi qua `DATABASE_URL` (`backend/alune/config.py`). Postgres tránh lỗi khóa file (*database locked*) khi nhiều giám khảo test song song. |
| **Frontend** | **Next.js 16 + React 19 + Tailwind CSS v4** | Triển khai trên **Vercel** cho tốc độ tải nhanh và giao diện mobile-first PWA. |
| **LLM Orchestrator** | **Chuỗi fallback + Template** (`LLM_CHAIN`) | Cấu hình chuỗi nhiều provider và **luôn kết thúc bằng `template`**, kèm giới hạn `DAILY_BUDGET_USD=5.0` để app không sập khi hết quota hoặc lỗi API. |
| **Credit Scoring** | **Rule Scorecard + LightGBM + TreeSHAP** | Chạy hoàn toàn trên CPU (< 100ms/user), không tốn chi phí LLM, giải thích được từng yếu tố tốt/xấu. |
| **Scam Guard** | **Rules (Tầng 1) + PhoBERT ONNX / LLM nhẹ (Tầng 2)** | Rules bắt nhanh từ khóa/STK đen (0đ). Tầng 2 ưu tiên **PhoBERT** fine-tune chạy ONNX trên CPU (tin nhắn không rời server), fallback sang LLM nhẹ khi cần. |
| **Hosting Backend** | **Railway (gói trả phí)** hoặc **AWS Lightsail/EC2** | Đảm bảo **luôn bật 24/7**, tránh tình trạng free-tier bị ngủ đông giữa lúc BGK chấm bài. |

---

## 6. Dataset tham khảo

Do không có bộ dữ liệu công khai nào là *"giao dịch ví điện tử của sinh viên Việt Nam có nhãn vỡ nợ"*, hệ thống sử dụng các bộ dữ liệu thật dưới đây để huấn luyện/đo lường mô hình và làm căn cứ neo phân phối cho dữ liệu demo (kèm khai báo minh bạch theo thể lệ cuộc thi):

### 6.1. Nhóm Alternative Credit Scoring & Hành vi giao dịch
1. **[Home Credit Default Risk](https://www.kaggle.com/competitions/home-credit-default-risk) (Kaggle):** ~307 nghìn hồ sơ, tập trung vào nhóm ít lịch sử tín dụng truyền thống (*unbanked/thin-file*), có bảng lịch sử trả góp và số dư thẻ — dùng để học quan hệ giữa hành vi trả đúng hạn / áp lực nợ và rủi ro vỡ nợ.
2. **[Give Me Some Credit](https://www.kaggle.com/competitions/GiveMeSomeCredit) (Kaggle):** ~150 nghìn hồ sơ tín dụng tiêu dùng — benchmark kinh điển về tỷ lệ sử dụng hạn mức, nợ trên thu nhập và tần suất trễ hạn.
3. **[PKDD'99 Czech Financial Dataset (Berka)](https://www.kaggle.com/search?q=PKDD+99+Berka+financial):** Chứa 682 khoản vay kèm **toàn bộ lịch sử giao dịch tài khoản thật đã ẩn danh** — dùng để tính các feature dòng tiền và neo phân phối nhịp giao dịch cho persona demo.
4. **[Default of Credit Card Clients](https://archive.ics.uci.edu/datasets?search=Default+of+Credit+Card+Clients) (UCI, Đài Loan):** 30 nghìn hồ sơ thẻ tín dụng — dùng để đối chứng hiệu năng Rule Scorecard và mô hình cây.
5. **[Financial Transactions Dataset: Analytics](https://www.kaggle.com/search?q=Financial+Transactions+Dataset+Analytics) & Sparkov Generated Data (Kaggle):** Dữ liệu giao dịch chi tiết theo từng danh mục merchant (MCC) — dùng để tham khảo cách thiết kế feature hành vi chi tiêu.
6. **Repo tham khảo pipeline & tập dữ liệu tổng hợp:**
   - [farhan-ml/alternative-credit-scoring-system](https://github.com/farhan-ml/alternative-credit-scoring-system) (GitHub): Kiến trúc tham khảo xây dựng hệ thống chấm điểm tín dụng thay thế cho người ít lịch sử ngân hàng.
   - [JLZml/Credit-Scoring-Data-Sets](https://github.com/JLZml/Credit-Scoring-Data-Sets) (GitHub): Kho tổng hợp các bộ dữ liệu credit scoring kèm script tiền xử lý.

### 6.2. Nhóm Scam Guard (Phát hiện lừa đảo & Gian lận giao dịch)
1. **[PaySim: Synthetic Financial Datasets For Fraud Detection](https://www.kaggle.com/datasets/ealaxi/paysim1) (Kaggle):** Tập dữ liệu mô phỏng giao dịch **Mobile Money** (ví điện tử/chuyển tiền di động) có gắn nhãn gian lận — rất sát với bài toán phát hiện chuyển tiền bất thường trong ví Alune.
2. **[Vietnamese Spam SMS (Pham & Le-Hong, 2017)](https://github.com/search?q=Vietnamese+Spam+SMS+Le-Hong):** 6.599 tin nhắn tiếng Việt thu thập từ Viettel và Vinaphone, gán nhãn thủ công — phù hợp làm nền phân loại văn bản tiếng Việt (cần lọc và gán lại nhãn `scam_type` cho các mẫu lừa đảo tài chính).
3. **[PhishVN](https://data.mendeley.com/research-data/?search=PhishVN) (Mendeley Data):** Tập URL lừa đảo tại Việt Nam tổng hợp từ nguồn Tín nhiệm mạng (NCSC) — dùng để nhận diện `phishing_link`.
4. **[UCI SMS Spam Collection](https://archive.ics.uci.edu/datasets?search=SMS+Spam+Collection) (UCI / Kaggle / Hugging Face):** 5.574 tin nhắn SMS tiếng Anh (`ham` ~87%, `spam` ~13%) — bộ benchmark chuẩn để kiểm thử pipeline phân loại văn bản trước khi áp dụng cho bộ tiếng Việt.
5. **[Credit Card Fraud Detection](https://www.kaggle.com/search?q=Credit+Card+Fraud+Detection+ULB) (Kaggle - ULB):** 284.807 giao dịch thẻ châu Âu — dùng tham khảo kỹ thuật xử lý mất cân bằng dữ liệu (*class imbalance*) khi đánh giá mô hình gian lận bằng Precision/Recall/PR-AUC.

