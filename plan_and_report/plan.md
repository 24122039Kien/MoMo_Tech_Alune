# PLAN — MoMo Tech Contest 2026 (team Alune)

> Bản nháp v0 — 23/11/2026. Viết sau khi đọc: đề thi + thể lệ trên techday.momo.vn, chat nhóm, và 6 tài liệu HLBVN trong [Docs/](../Docs/).
> Còn **10 ngày** tới hạn nộp (23:59:59 **03/12/2026**).

---

## 0. TL;DR

**Làm gì:** Một **trợ lý tài chính & thanh toán AI cho sinh viên** chạy trong một ví điện tử demo. Trợ lý trả lời câu "mình có nên mua/vay cái này không?" bằng một **quyết định có bằng chứng**:

1. **Chấm "Credit Readiness"** cho sinh viên chưa đi làm, chưa có hồ sơ tín dụng (ý tưởng của Tu), dựa trên hành vi ví: trả hóa đơn đúng hạn, nhịp tiết kiệm, thu nhập làm thêm, độ biến động chi tiêu.
2. **Đưa ra phương án thanh toán**: trả thẳng / tích lũy trước (Save-Now-Pay-Later) / trả góp hạn mức nhỏ / "đừng mua lúc này". Đi kèm phép tính chính xác và các phương án thay thế.
3. **Mọi khuyến nghị đều có "proof"** (ý của Kiên): mỗi con số, mỗi lý do đều trỏ tới giao dịch hoặc chỉ số cụ thể, người dùng bấm vào để kiểm tra. Có thêm "what-if": cần thay đổi gì để đủ điều kiện.
4. **Lá chắn lừa đảo trong luồng thanh toán** (mix với chủ đề Chống lừa đảo, ý của Tài): sinh viên thiếu tiền là mục tiêu số 1 của app vay "phí hồ sơ", "việc nhẹ lương cao", shop giả. Trợ lý chặn trước khi chuyển tiền và đưa lựa chọn an toàn thay thế.

**Thuộc chủ đề:** Trợ lý AI (thanh toán + tài chính) × Chống lừa đảo. Đề cho phép 1 sản phẩm thuộc nhiều chủ đề.

**Câu chuyện một dòng:** *"Sinh viên không có hồ sơ tín dụng thì bị ngân hàng từ chối và bị app lừa đảo săn đón. Chúng tôi làm một trợ lý biết nói 'có', 'chưa', hay 'đừng', và luôn chứng minh vì sao."*

---

## 1. Đề thi & luật chơi (tóm tắt những gì ràng buộc mình)

### 1.1 Đề bài
- Chủ đề lớn: **Imagine the Future Workspace (Human Centered. AI Powered)**. AI thay đổi cách đội fintech làm việc, qua đó thay đổi cách con người mua sắm, thanh toán, quản lý tài chính và tự bảo vệ mình.
- Phải thuộc ≥1 trong 3 chủ đề: **Trợ lý AI** (mua sắm / cá nhân / thanh toán / bán hàng / tài chính), **An ninh mạng**, **Chống lừa đảo**.
- Đối tượng người dùng: tự chọn, phải nêu rõ trong tài liệu.

### 1.2 Yêu cầu sản phẩm (bắt buộc)
- **Sản phẩm thật, dùng được trực tuyến**, không chỉ là bản trình diễn hay prototype.
- **BGK tự truy cập và dùng thử**, không phụ thuộc máy local của đội.
- **AI là thành phần cốt lõi** tạo ra giá trị, không phải tính năng phụ.

### 1.3 Bài nộp
| Thành phần | Yêu cầu |
|---|---|
| Sản phẩm | Hướng dẫn sử dụng **tối đa 1 trang A4, PDF**, có link sản phẩm + **tài khoản dùng thử** |
| Mã nguồn | **.zip** toàn bộ source. **README** ghi: cách chạy, công nghệ, **danh sách Tài sản có sẵn, thư viện OSS, công cụ AI đã dùng** |
| Tài liệu mô tả | **Slide ≤10 trang, PDF**, nêu vấn đề và giải pháp. **Dùng luôn cho chung kết, không được sửa sau khi nộp** |
| Video | **≤3 phút, MP4**, quay sản phẩm chạy thật. Phần quá 3 phút không được xem |

### 1.4 Mốc thời gian
| Mốc | Thời điểm |
|---|---|
| Đóng đăng ký đội | 23:59:59 **27/11** (trưởng nhóm đăng ký qua Google Form) |
| Hạn gửi câu hỏi làm rõ đề | 23:59:59 **27/11** → techday@mservice.com.vn |
| **Hạn nộp bài** | 23:59:59 **03/12**. Nộp nhiều lần được, chấm bài cuối |
| Công bố top 5 | 08/12 |
| Chung kết (trực tiếp, TP.HCM, đủ thành viên) | 11/12, The Adora Premium |

### 1.5 Tiêu chí chấm (Điều 18)
1. **Sáng tạo**: ý tưởng mới, đột phá, khác các giải pháp hiện có.
2. **Chất lượng & mức độ hoàn thiện**: chạy ổn định, trải nghiệm trực tiếp được, hoàn thiện tính năng và UX.
3. **Tiềm năng tác động**: mở rộng quy mô lớn, nhiều người hưởng lợi.

Sơ loại: ≥3 giám khảo chấm độc lập. BGK gồm CTO, Head of AI & Data, Research Scientist và các lead AI Engineering của MoMo, tức là **người rất kỹ thuật**. Số liệu bịa hoặc "AI wrapper" mỏng sẽ bị nhìn ra ngay.

### 1.6 ⚠️ Các điều luật dễ dính
- **Điều 12.5 & 31.1: không được nộp sản phẩm đã phát triển trước cuộc thi cho chính bài toán này.**
  → Project đánh giá khả năng vay của Tu trước đây và bộ docs HLBVN **chỉ dùng làm ý tưởng/kiến thức nền**. Code phải viết mới trong thời gian thi. Thứ gì dùng lại (ý tưởng, framework, code cũ) thì **khai báo trong README mục "Tài sản có sẵn"**. Phần không khai báo bị suy đoán là làm trong thời gian thi, cố ý che giấu là vi phạm (31.7).
- **Điều 31.4: sau hạn chót không được sửa code, slide, hay cả sản phẩm đang chạy tại link đã nộp.** → Phải **đóng băng deploy** trước 03/12. Từ 04/12 đến 11/12 chỉ được giữ cho nó sống.
- **Điều 10.4: sản phẩm phải chạy tới hết 11/12.** → Không dùng hosting free tier bị ngủ hay hết hạn. Phải có ngân sách LLM đủ cho BGK dùng.
- **Điều 12.4: dữ liệu dùng trong sản phẩm phải ghi rõ nguồn, phạm vi, căn cứ được phép dùng.** Mình dùng **dữ liệu tổng hợp (synthetic)** và ghi rõ trong README.
- **Điều 28.4: khai báo công cụ AI đã dùng** (kể cả Claude/ChatGPT dùng để code/viết).
- Không mạo danh MoMo: UI ví là **ví demo của đội**, không dùng logo/brand MoMo như thể là app thật.
- Docs HLBVN là bài của bạn Kiên cho cuộc thi khác. **Không copy nguyên văn vào slide**, chỉ kế thừa ý tưởng.

---

## 2. Bài toán & người dùng

### 2.1 Người dùng mục tiêu
**Sinh viên 18–23 tuổi dùng ví điện tử hằng ngày** (đúng tệp "Young First-time 14.5%" trong docs HLBVN). Đặc điểm:
- Không lương cố định, không lịch sử CIC → bị hệ thống tín dụng truyền thống trả về "N/A" (không phải điểm thấp mà là *không chấm được*).
- Có nhu cầu mua lớn theo đợt: laptop, điện thoại, học phí, tai nghe, xe đạp điện.
- Là **mục tiêu chính** của app vay nặng lãi, lừa đảo "phí giải ngân", "việc nhẹ lương cao", shop giả.
- Lại có **dữ liệu hành vi rất dày trên ví**: nạp/rút, trả hóa đơn, chuyển tiền, tiết kiệm, mua sắm.

### 2.2 Vấn đề
1. **Không biết mình "đủ sức" mua/trả góp tới đâu.** Quyết định theo cảm tính, dễ vỡ nợ.
2. **Bị từ chối mà không hiểu vì sao, không biết cần làm gì để được duyệt.**
3. **Lời khuyên AI hiện nay không kiểm chứng được.** Chatbot tài chính nói chung chung, có khi bịa số. Người dùng không tin nên không dùng.
4. **Thiếu tiền cộng vội = dễ bị lừa.** Kịch bản phổ biến là app vay online đòi "phí hồ sơ" trước khi giải ngân.

### 2.3 Điểm khác biệt (để ăn điểm "Sáng tạo")
| Thường thấy | Mình làm |
|---|---|
| Chatbot tài chính trả lời chung chung | **Evidence-first**: mỗi khẳng định gắn bằng chứng, có bộ kiểm chứng tự động chặn con số không có nguồn |
| Chấm điểm tín dụng = duyệt/từ chối | **"Don't reject, negotiate"**: phương án thay thế + **what-if có lộ trình** ("tiết kiệm 300k/tuần × 3 tuần → mở hạn mức 2tr") |
| BNPL đẩy người trẻ vay | **Trợ lý dám nói "đừng vay"**: ưu tiên tích lũy trước (SNPL), kiểm tra khả năng chi trả theo tháng thu nhập **thấp nhất**, không phải trung bình |
| Cảnh báo lừa đảo tách rời | **Chặn lừa đảo nằm ngay trong luồng thanh toán của trợ lý**, và chặn xong thì đưa lối thoát hợp pháp |
| Chấm điểm là "hộp đen" | Mô hình cây + SHAP, giải thích bằng tiếng Việt tự nhiên, kèm "proof" |

Liên hệ chủ đề "Future Workspace" (phần stretch, mục 5): một **Ops cockpit** cho đội fintech. Ca vùng xám được AI tóm tắt sẵn kèm bằng chứng, người duyệt trong 1 phút. Đây là "AI thay đổi cách đội fintech làm việc".

---

## 3. Giải pháp: sản phẩm gồm gì

Tên tạm: **Alune**. Một web app mobile-first (PWA) mô phỏng ví điện tử, có trợ lý AI.

### 3.1 Màn hình chính (MVP)
1. **Đăng nhập bằng persona demo**: chọn 1 trong 3–4 sinh viên mẫu, mỗi người có 6 tháng lịch sử giao dịch tổng hợp. BGK dùng thử ngay, không cần đăng ký.
2. **Ví**: số dư, lịch sử giao dịch, hóa đơn, "heo đất" tích lũy.
3. **Chat với trợ lý**: hỏi tự nhiên, ví dụ "Mình muốn mua laptop 15tr, trả góp được không?" hay "Tháng này mình tiêu lố chưa?". Câu trả lời có **thẻ bằng chứng** bấm được.
4. **Credit Readiness card**: điểm/bậc (T0 tích lũy → T1 micro 1–3tr → T2…), top 3 yếu tố tốt/xấu (SHAP), **lộ trình lên bậc**.
5. **Kế hoạch thanh toán**: so sánh các phương án (trả thẳng / SNPL / trả góp kỳ hạn X / hoãn), dòng tiền dự kiến từng tháng, cảnh báo nếu vượt ngưỡng an toàn.
6. **Màn chuyển tiền có Scam Guard**: khi chuyển cho người lạ hoặc dán tin nhắn đáng ngờ, trợ lý phân tích, chấm mức rủi ro, giải thích dấu hiệu, gợi ý hành động.

### 3.2 Ba kịch bản demo (xương sống của video & chung kết)
| Persona | Tình huống | Trợ lý làm gì |
|---|---|---|
| **An**, SV năm 3, làm thêm 3–4tr/tháng đều, trả hóa đơn đúng hạn | Mua tai nghe 1.8tr | Đủ điều kiện T1. Gợi ý trả góp 3 kỳ **hoặc** trả thẳng nếu đủ. Proof: 6/6 tháng có thu nhập, 0 hóa đơn trễ… |
| **Bình**, chi tiêu biến động mạnh, thu nhập thất thường | Mua laptop 15tr | **Chưa nên vay.** Phương án thay thế: tích lũy 30% trong 6 tuần → mở hạn mức phần còn lại. What-if cụ thể. Proof: 2/6 tháng âm dòng tiền… |
| **Chi**, đang cần 5tr gấp, nhận tin "vay online duyệt 5 phút, phí hồ sơ 500k" | Định chuyển 500k "phí hồ sơ" | **Scam Guard chặn**: rủi ro cao, nêu các dấu hiệu (phí trước giải ngân, giục gấp, tài khoản cá nhân). Đưa lựa chọn hợp pháp (hạn mức T1 nếu đủ / kế hoạch tích lũy) |

---

## 4. Kiến trúc & pipeline kỹ thuật

```
[Synthetic data generator] ─▶ [Feature store (per user)] ─▶ [Scoring: Rule scorecard + LightGBM + SHAP]
                                        │                                │
                                        ▼                                ▼
                              [Affordability / Plan calculator]   [Decision matrix: tier, limit, tenor,
                               (code thuần, không để LLM tính)      down-payment, counter-offers, what-if]
                                        │                                │
[Scam Guard: rules + LLM classifier] ───┴──────────┬─────────────────────┘
                                                   ▼
                              [LLM Orchestrator (tool calling)]
                                                   ▼
                              [Evidence Verifier] ── fail → regenerate / bỏ claim
                                                   ▼
                              [UI: câu trả lời + thẻ bằng chứng + biểu đồ]
```

### 4.1 Dữ liệu (synthetic, khai báo minh bạch)
- **Generator** sinh N≈5.000 sinh viên ảo × 6–12 tháng giao dịch. Mỗi người có các **biến ẩn** (kỷ luật tài chính, độ ổn định thu nhập, xu hướng bốc đồng) → sinh giao dịch: thu nhập làm thêm/trợ cấp gia đình, hóa đơn điện thoại/điện nước/học phí, ăn uống, mua sắm, chuyển khoản P2P, nạp heo đất.
- **Nhãn "vỡ nợ"** sinh từ biến ẩn + nhiễu, để mô hình học được tín hiệu thật trong dữ liệu chứ không học thuộc rule.
- 3–4 persona demo là các bản ghi **cố định, được chọn tay** để kịch bản lặp lại ổn định.
- Bộ dữ liệu lừa đảo: tự viết ~150–300 tin nhắn/kịch bản (lừa đảo vs bình thường) theo các mẫu phổ biến ở VN. Ghi rõ nguồn tham khảo là các mẫu cảnh báo công khai.
- **Nói thẳng trong slide/README:** dữ liệu tổng hợp; triển khai thật cần nhãn thật (Champion–Challenger + ngân sách thăm dò nhỏ, kế thừa ý từ docs HLBVN). BGK AI & Data sẽ đánh giá cao sự trung thực này.

### 4.2 Feature engineering (~25–35 features)
Nhóm: **Thu nhập** (số tháng có thu nhập, trung bình, *tháng thấp nhất*, hệ số biến thiên) · **Chi tiêu** (tỷ lệ chi thiết yếu, độ biến động, chi tiêu bốc đồng cuối tuần/đêm khuya) · **Kỷ luật** (hóa đơn đúng hạn, số ngày số dư < ngưỡng, nhịp nạp heo đất, có rút heo giữa chừng) · **Mạng lưới** (tỷ lệ P2P vay mượn bạn bè) · **Tuổi tài khoản / SIM**.
Mỗi feature lưu kèm **danh sách transaction_id đóng góp** → đây là nguồn "proof".

### 4.3 Scoring
- **Champion**: scorecard luật minh bạch (để fallback và so sánh).
- **Challenger**: LightGBM/XGBoost, calibrate xác suất (isotonic/Platt). Metric: AUC, KS, Brier trên holdout (synthetic).
- **SHAP (TreeSHAP)** → top yếu tố → câu tiếng Việt bằng template, *không* để LLM tự diễn giải con số SHAP.
- **What-if / counterfactual**: tìm thay đổi nhỏ nhất trên các feature *người dùng điều khiển được* (tiết kiệm thêm, trả hóa đơn đúng hạn thêm N tháng…) để lên bậc. Làm bằng grid search đơn giản trên 2–3 feature, không cần thư viện nặng.

### 4.4 Decision matrix (code thuần)
- Bậc: **T0** (chỉ tích lũy) → **T1** micro 1–3tr, 3 kỳ → **T2** 3–8tr. Kế thừa ý "graduated credit ladder" của docs HLBVN, scale lại cho sinh viên.
- **Affordability**: số tiền trả hằng tháng ≤ X% *thu nhập tháng thấp nhất* trong 6 tháng (responsible lending).
- **Vùng xám** → sinh 3–4 phương án thay thế: hạ hạn mức / tăng trả trước / rút kỳ hạn / tích lũy SNPL.
- Mọi phép tính lãi, kỳ trả, dòng tiền đều do **code** làm. LLM chỉ diễn đạt.

### 4.5 Scam Guard
- **Tầng 1, rule (rẻ, nhanh)**: người nhận lần đầu + số tiền lớn bất thường so với lịch sử, từ khóa ("phí hồ sơ", "phí giải ngân", "nạp để mở khóa", "việc nhẹ lương cao", "công an/tòa án"), tài khoản trong danh sách bị báo cáo (synthetic), giục gấp.
- **Tầng 2, LLM classifier**: phân loại kịch bản lừa đảo, output JSON `{risk: low|med|high, scam_type, signals[], advice}`. Các `signals` phải trích nguyên văn đoạn tin nhắn làm bằng chứng.
- **Hành động**: high → chặn mềm (yêu cầu xác nhận, đếm ngược 10s, gợi ý gọi người thân/hotline). Rồi **chuyển sang lựa chọn an toàn** (kế hoạch của trợ lý).
- Eval: precision/recall trên bộ test tự dựng, báo cáo trong slide.

### 4.6 LLM Orchestrator + Evidence Verifier (trái tim của "proof")
- LLM gọi tools: `get_profile`, `get_transactions(filter)`, `get_features`, `score_user`, `plan_purchase(amount, options)`, `what_if(target_tier)`, `scam_check(text|recipient)`.
- Mỗi tool trả về dữ liệu **kèm `evidence_id`**.
- LLM bắt buộc trả về JSON có cấu trúc: `{answer_blocks: [{text, evidence_ids[]}], recommendation, alternatives[]}`.
- **Verifier** (code): mọi con số tiền/%/ngày trong `text` phải khớp giá trị nằm trong evidence được trỏ tới. Có claim không có evidence thì regenerate 1 lần, vẫn sai thì bỏ claim đó. Ghi log **grounding rate** để đưa lên slide.
- UI render `evidence_ids` thành chip "📎 6/6 tháng có thu nhập". Bấm vào mở danh sách giao dịch gốc.
- Guardrails: không tư vấn đầu tư/chứng khoán, không hứa duyệt vay thật, luôn ghi chú "mô phỏng".

### 4.7 Stack đề xuất (chốt nhanh, đừng bàn lâu)
| Lớp | Lựa chọn | Lý do |
|---|---|---|
| Frontend | Next.js + Tailwind + shadcn/ui, mobile-first PWA | Nhanh, đẹp, deploy Vercel 1 click |
| Backend | FastAPI (Python) | ML (LightGBM, SHAP) cùng ngôn ngữ |
| DB | SQLite (đóng gói sẵn dữ liệu demo) hoặc Postgres (Neon/Supabase) | Dữ liệu chủ yếu đọc |
| LLM | Claude API (`claude-sonnet-5-5` cho orchestrator, `claude-haiku-5-5` cho scam classifier) hoặc provider nhóm có credit | Tool calling tốt. **Bọc sau 1 interface** để đổi được |
| Deploy | Vercel (FE) + 1 instance **luôn bật** (AWS Lightsail/EC2 vì AWS là nhà tài trợ, hoặc Railway/Fly trả phí) | Không bị ngủ khi BGK vào |
| Bảo vệ | Rate limit theo IP/persona, cache câu hỏi mẫu, **giới hạn ngân sách LLM** | Sống tới 11/12 |

---

## 5. Phạm vi: MUST / SHOULD / STRETCH

**MUST (không có thì không nộp)**
- [ ] 3 persona + ví + lịch sử giao dịch
- [ ] Chat trợ lý với tool calling + thẻ bằng chứng + verifier
- [ ] Credit Readiness (model + SHAP + bậc + what-if)
- [ ] Kế hoạch thanh toán (so sánh phương án, affordability)
- [ ] Scam Guard trong luồng chuyển tiền
- [ ] Deploy online, link + tài khoản demo, chạy ổn định
- [ ] 4 tài liệu nộp (guide 1 trang, README, slide ≤10, video ≤3')

**SHOULD**
- [ ] Heo đất SNPL tương tác (nạp, tiến độ, mở khóa hạn mức)
- [ ] Trang "Model card / Cách hoạt động" công khai: metric, giới hạn, dữ liệu synthetic
- [ ] Dán tin nhắn/ảnh chụp màn hình tin nhắn để kiểm tra lừa đảo (ảnh qua LLM vision)

**STRETCH (chỉ làm nếu dư thời gian)**
- [ ] **Ops cockpit** cho đội fintech: hàng đợi ca vùng xám + tóm tắt AI kèm bằng chứng + nút duyệt (ăn theme "Future Workspace")
- [ ] Giọng nói (hỏi bằng voice)
- [ ] Đa ngôn ngữ

---

## 6. Lịch 10 ngày

| Ngày | Việc | Đầu ra |
|---|---|---|
| **CN 23/11** | Chốt ý tưởng + phân vai. **Kiểm tra đã đăng ký đội chưa** (hạn 27/11). Tạo repo, skeleton FE/BE | Ý tưởng chốt, repo chạy hello-world |
| **T2 24/11** | Data generator + schema DB; FE layout ví; deploy thử FE+BE lên môi trường thật **ngay từ ngày 2** | Dữ liệu synthetic v1, URL sống |
| **T3 25/11** | Features + scorecard + LightGBM + SHAP; scam rules + bộ data scam; FE màn ví/giao dịch | `/score` API, AUC/KS v1 |
| **T4 26/11** | Decision matrix + plan calculator + what-if; LLM orchestrator + tools v1 | Chat trả lời được 3 câu mẫu |
| **T5 27/11** | Evidence verifier + thẻ bằng chứng; Scam Guard LLM. **Gửi câu hỏi làm rõ đề cho BTC** (vd: được mô phỏng UI ví không, có tài nguyên/API nào không) | E2E kịch bản An chạy được |
| **T6 28/11** | Màn Credit Readiness + Plan + chuyển tiền; kịch bản Bình & Chi | 3 kịch bản E2E |
| **T7 29/11** | Heo đất SNPL; eval (AUC, scam P/R, grounding rate); rate limit + cache + budget cap | Bảng metric |
| **CN 30/11** | **Feature freeze 22:00.** Fix bug, polish UI, test trên điện thoại thật, nhờ 3–5 bạn ngoài nhóm test | Danh sách bug → 0 critical |
| **T2 01/12** | Slide 10 trang + guide 1 trang + README (tài sản có sẵn, OSS, công cụ AI, nguồn dữ liệu) | 3 file PDF/MD nháp |
| **T3 02/12** | Quay + dựng video 3'; review chéo toàn bộ; kiểm tra lại link/tài khoản từ máy & mạng khác | Video MP4 |
| **T4 03/12** | **Nộp trước 18:00** (không đợi tới khuya). Tag git `submission`. **Ngừng mọi deploy** | ✅ Đã nộp |
| 04–11/12 | Giám sát uptime + ngân sách LLM (không sửa code!). Từ 08/12 nếu vào top 5: luyện pitch, chuẩn bị Q&A | Sẵn sàng chung kết |

---

## 7. Phân vai (đề xuất, cả nhóm chỉnh)

| Vai | Phụ trách | Gợi ý |
|---|---|---|
| **ML & Data** | Generator, features, scoring, SHAP, what-if, scam dataset, eval | Tu (đã làm bài toán đánh giá khả năng vay) |
| **Backend & LLM** | FastAPI, orchestrator, tools, verifier, Scam Guard LLM, deploy, rate limit | |
| **Frontend & Product** | UI ví/chat/thẻ bằng chứng, UX copy tiếng Việt, slide, video, guide | |

Cả ba cùng review slide + video. Daily sync 15 phút mỗi tối: hôm nay xong gì, mai làm gì, kẹt gì.

---

## 8. Bài nộp: dàn ý

### 8.1 Slide (≤10 trang, PDF, **không sửa được sau khi nộp**, dùng luôn cho chung kết)
1. Hook: Sinh viên × tín dụng × lừa đảo (1 con số + 1 câu chuyện)
2. Vấn đề & người dùng (vì sao hệ thống hiện tại trả "N/A")
3. Giải pháp: trợ lý dám nói "có / chưa / đừng" + proof
4. Demo flow (3 persona, ảnh chụp màn hình)
5. Kiến trúc & pipeline (sơ đồ mục 4)
6. "Proof" hoạt động thế nào: evidence + verifier + SHAP + what-if
7. Scam Guard
8. Kết quả đo được: AUC/KS (synthetic), scam P/R, grounding rate, latency
9. Tác động & mở rộng: tích hợp vào ví thật, nhãn thật, Ops cockpit, mở sang người lao động tự do
10. Giới hạn trung thực + lộ trình + team

### 8.2 Hướng dẫn sử dụng (1 trang A4)
Link · tài khoản/persona demo · 3 câu hỏi gợi ý cho từng persona · cách thử Scam Guard (tin nhắn mẫu để copy) · lưu ý "dữ liệu mô phỏng".

### 8.3 README
Cách chạy local + env vars · stack · kiến trúc · **Tài sản có sẵn** (ý tưởng/khung từ project cũ của Tu và tài liệu HLBVN, nêu rõ là ý tưởng, không phải code) · thư viện OSS + license · **công cụ AI đã dùng** (LLM trong sản phẩm + AI hỗ trợ code/viết) · nguồn & căn cứ dữ liệu.

### 8.4 Video (≤3 phút)
0:00–0:20 vấn đề → 0:20–2:30 demo thật 3 persona (quay màn hình điện thoại, có phụ đề) → 2:30–3:00 kiến trúc + metric + kết. **Cắt còn 2:50 cho an toàn.**

---

## 9. Kế thừa gì từ tài liệu HLBVN (chỉ ý tưởng)

| Ý tưởng trong docs | Dùng thế nào ở đây |
|---|---|
| Thin-file = hệ thống cũ trả "N/A", không phải điểm thấp | Luận điểm chính của slide 2 |
| Alternative credit scoring (XGBoost/LightGBM + SHAP) | Engine scoring, dùng dữ liệu ví thay vì CASA ngân hàng |
| Graduated Credit Ladder (T1 micro-test → T2 → T3) | Bậc T0–T2 cho sinh viên |
| "Don't reject, negotiate" + counter-offer | Phương án thay thế + what-if |
| SNPL "heo đất" cho Young First-time | Heo đất tích lũy, vừa là sản phẩm vừa là tín hiệu hành vi |
| DTI tính theo tháng thu nhập **thấp nhất** | Affordability check |
| Champion–Challenger, cold-start, model card, PSI drift | Phần "giới hạn & lộ trình" và trang model card |
| Engine B chống gian lận | Scam Guard, đổi góc nhìn sang **bảo vệ người dùng** thay vì bảo vệ ngân hàng |

**Không dùng:** phần tài chính P&L, Knox Guard khóa máy (đi ngược "human-centered" với sinh viên), eKYC/C06 (ngoài phạm vi 10 ngày). Có một lưu ý: một số con số trong docs do AI sinh ra (chính docs có ghi chú "cái này AI bịa thì phải"), và một số trích dẫn luật như Luật 91/2025, NĐ 356/2025 cần **tự kiểm chứng** trước khi đưa vào slide.

---

## 10. Rủi ro & cách xử lý

| Rủi ro | Xử lý |
|---|---|
| Quá nhiều tính năng, không kịp | Bám MUST. Feature freeze 30/11. Stretch chỉ làm khi MUST xong |
| BGK chê "dữ liệu giả" | Nói trước, minh bạch: synthetic có cấu trúc, có model card, có lộ trình lấy nhãn thật. Giá trị nằm ở pipeline + UX proof |
| LLM bịa số | Code tính hết + verifier + structured output. Grounding rate là một metric |
| Sập / hết quota LLM trong lúc BGK chấm | Instance luôn bật, budget cap + cảnh báo, cache 3 kịch bản demo, fallback template khi LLM lỗi |
| Vi phạm điều 12.5 (dùng lại sản phẩm cũ) | Viết code mới, commit history từ 23/11, khai báo đầy đủ tài sản có sẵn |
| Lỡ sửa sau hạn | Tag `submission`, tắt auto-deploy sau khi nộp |
| Lời khuyên tài chính gây hại | Disclaimer, mặc định bảo thủ (ưu tiên tích lũy), không hứa duyệt vay thật |

---

## 11. Câu hỏi mở cần chốt ngay hôm nay

1. **Đội đã đăng ký chưa?** (hạn 23:59 27/11, trưởng nhóm điền form; cả 3 người phải 18–23 tuổi, đang là sinh viên, không làm cho MoMo dưới bất kỳ hình thức nào)
2. Chốt hướng sản phẩm như mục 0, hay muốn nghiêng hẳn về 1 nhánh (chỉ credit, hoặc chỉ scam)?
3. Phân vai ai làm gì?
4. LLM provider nào, ai có credit/ngân sách? Ước tính chi phí cho BGK test tới 11/12.
5. Có ai dùng được AWS credits (nhà tài trợ) không?
6. Tên sản phẩm chính thức (tạm: **Alune**).
