# RULE — Quy trình làm việc của nhóm Alune

> Áp dụng từ 26/11/2026 cho cả 3 thành viên: **Kiên** (Backend & LLM), **Tu** (ML & Data), **Tài** (Frontend & Product).
> File này **bổ sung** cho [branch_git.md](branch_git.md) (quy ước nhánh và commit). Phần nào hai file nói khác nhau thì làm theo file này, và sửa branch_git.md cho khớp.
> Phân tích vì sao chọn cách làm này nằm ở [Phụ lục A](#phụ-lục-a--phân-tích-vì-sao-chọn-cách-này).

---

## 0. Bảy quy tắc cần nhớ

1. **Không ai push thẳng lên `main`.** Mọi thay đổi vào `main` đều qua Pull Request (PR), kể cả sửa 1 dòng tài liệu.
2. **Mỗi PR có 1 reviewer theo lịch xoay vòng** (mục 4). Ngày xuôi: Kiên → Tu → Tài → Kiên. Ngày ngược: Kiên → Tài → Tu → Kiên.
3. **Reviewer phải chạy thử và giải thích lại được** phần code mình duyệt. Không duyệt suông.
4. **Tác giả tự merge** khi có approve và CI xanh, bằng **"Create a merge commit"**. Không squash.
5. **Commit đúng `type(scope): mô tả`**, không có dòng `Co-authored-by` hay "Generated with" của công cụ AI.
6. **PR nhỏ**: tối đa khoảng 400 dòng thay đổi (không tính file sinh tự động). Ít nhất 1 PR mỗi ngày mỗi người, không để dồn.
7. **Cài git hook một lần** sau khi clone: `git config core.hooksPath .githooks`. Hook sẽ chặn những lỗi ở quy tắc 1 và 5 trước khi lỗi lên GitHub.

---

## 1. Vòng đời của một task

Làm đúng theo 6 bước trong [branch_git.md](branch_git.md), cộng thêm phần **in đậm**.

| Bước | Việc | Lệnh |
|---|---|---|
| 0 | **Nhận task có ID** (KI-xx, TU-xx, TA-xx trong [implementation_plan.md](implementation_plan.md) mục 5). Chưa có ID thì nhắn nhóm trước khi làm | |
| 1 | Đồng bộ `main` | `git checkout main` rồi `git pull origin main` |
| 2 | Tạo nhánh từ `main` mới nhất | `git checkout -b feat/tu/feature-store` |
| 3 | Code, commit nhỏ, mỗi commit một việc | `git add <file cụ thể>` rồi `git commit -m "feat(ml): add income stability features"` |
| 4 | Cập nhật theo `main` trước khi mở PR | `git fetch origin` rồi `git merge origin/main` |
| **4b** | **Chạy kiểm tra ở máy** (mục 3.2). Phải pass hết | |
| 5 | Push nhánh | `git push -u origin feat/tu/feature-store` |
| 6 | **Mở PR, điền template, gắn reviewer theo lịch hôm nay** (mục 4) | GitHub → New pull request |
| **7** | **Sửa theo review**: commit thêm trên cùng nhánh, không force push | |
| **8** | **Tác giả merge** khi đủ điều kiện (mục 3.4). Sau đó có thể xóa nhánh trên GitHub | |

---

## 2. Nhánh và commit

### 2.1 Tên nhánh: `<type>/<member>/<feature>`
- **type:** `feat`, `fix`, `docs`, `perf`, `test` (theo branch_git.md), cộng thêm **`refactor`** và **`chore`**. Hai loại này đã có trong danh sách type của commit, và baseline đã dùng `chore/`.
- **member:** `kien`, `tu`, `tai` (viết thường, không dấu).
- **feature:** chữ thường, số, gạch ngang. Ví dụ: `feat/tai/transfer-scam-card`, `fix/kien/verifier-rounding`, `test/tu/scam-eval-set`.

### 2.2 Commit message: `type(scope): mô tả`
- **type:** `feat`, `fix`, `refactor`, `perf`, `docs`, `test`, `chore`, cộng thêm `style` và `ci`.
- **scope** nên có: `chat`, `scam`, `ml`, `credit`, `plan`, `api`, `db`, `web`, `ui`, `ci`, `deploy`...
- **mô tả:** tiếng Anh, thể mệnh lệnh, tiêu đề dưới 72 ký tự. Ví dụ: `fix(scam): quote exact message span in signals`.
- **Không hợp lệ:** `add 1 sentence`, `update`, `fix bug`, `Feat: Add thing`.
- **Không có dòng ghi công cho công cụ AI** (`Co-authored-by: Claude/Copilot/...`, `Generated with ...`). Đây là quy tắc của nhóm. Hook `commit-msg` sẽ chặn.

### 2.3 Danh tính commit (ảnh hưởng điểm của từng người)
Ban tổ chức chấm cả cách commit của **từng thành viên**. Commit chỉ được tính cho bạn khi **email commit đã được thêm vào tài khoản GitHub** của bạn.
- Kiểm tra: `git config user.name` và `git config user.email` trong repo.
- Trên GitHub, mở một commit của bạn: phải thấy avatar và tên tài khoản. Nếu chỉ thấy tên chữ xám thì vào **Settings → Emails** thêm email đó, hoặc đổi sang email noreply mà GitHub cấp.

---

## 3. Pull Request

### 3.1 Kích thước và nhịp
- Khoảng 400 dòng thay đổi là tối đa. Không tính `web/lib/types.gen.ts`, `web/lib/openapi.json`, lockfile, output của notebook.
- Lớn hơn thì tách: ví dụ PR 1 là hợp đồng và stub, PR 2 là logic, PR 3 là UI.
- Mỗi người **ít nhất 1 PR merge mỗi ngày**. Việc chưa xong thì merge phần đã chạy được, phần còn lại để sau feature flag hoặc stub.

### 3.2 Bắt buộc pass ở máy trước khi mở PR
| Phần | Lệnh |
|---|---|
| Backend (trong `backend/`, dùng `.venv`) | `ruff check .` · `ruff format --check .` · `pytest -q` |
| Web (trong `web/`) | `npm run lint` · `npm run typecheck` · `npm run build` |
| Nếu sửa `schemas.py` | `python scripts/export_openapi.py` (trong `backend/`), rồi `npm run gen:types` (trong `web/`), commit cả 2 file sinh ra |

### 3.3 Mô tả PR
GitHub tự điền template từ [.github/pull_request_template.md](../.github/pull_request_template.md). Điền đủ: PR làm gì, task ID, cách kiểm tra, ảnh chụp màn hình nếu là UI, có đụng hợp đồng không, reviewer theo lịch.

### 3.4 Điều kiện để merge
- [ ] Có **approve** của reviewer theo lịch (PR sửa hợp đồng cần **2 approve**, xem mục 5).
- [ ] **CI xanh** trên GitHub.
- [ ] Nhánh đã merge `origin/main` mới nhất, không còn conflict.
- [ ] Mọi comment của reviewer đã được trả lời: sửa, hoặc giải thích vì sao không sửa.

**Ai merge:** tác giả, bằng nút **"Create a merge commit"**. Không dùng "Squash and merge". Lịch sử commit chi tiết là bằng chứng sản phẩm được làm trong thời gian thi (Điều 12.5 và 31.1).

---

## 4. Review xoay vòng

### 4.1 Hai chiều xoay
Gọi **A = Kiên, B = Tu, C = Tài**.

| Chiều | PR của Kiên | PR của Tu | PR của Tài |
|---|---|---|---|
| **Xuôi** (A → B → C → A) | Tu review | Tài review | Kiên review |
| **Ngược** (A → C → B → A) | Tài review | Kiên review | Tu review |

Sau 2 ngày, mỗi người đã review code của **cả 2 người còn lại**, và mỗi người nhận review từ cả 2 người.

### 4.2 Lịch (tính theo ngày mở PR, giờ Việt Nam)
| Ngày | 26/11 T4 | 27/11 T5 | 28/11 T6 | 29/11 T7 | 30/11 CN | 01/12 T2 | 02/12 T3 | 03/12 T4 |
|---|---|---|---|---|---|---|---|---|
| Chiều | Xuôi | Ngược | Xuôi | Ngược | Xuôi | Ngược | Xuôi | Ngược |

Quy tắc dễ nhớ: **ngày chẵn xuôi, ngày lẻ ngược.** Ngày 01/12 là ngày lẻ nên chạy ngược. PR **giữ nguyên reviewer đã gắn lúc mở**, kể cả khi sang ngày mới.

### 4.3 Thời gian phản hồi
| Giai đoạn | PR thường | PR đang chặn người khác |
|---|---|---|
| 26–29/11 | Trong ngày (PR mở trước 21:00) | 2 giờ |
| 30/11 – 03/12 (sát freeze và nộp bài) | 2 giờ | 1 giờ |

Reviewer bận thì **nói ngay** trong nhóm. Quá hạn mà chưa có phản hồi thì tác giả chuyển PR sang người thứ ba và ghi lý do trong PR.

### 4.4 Reviewer phải làm gì
Mục tiêu của review ở đây có 2 phần: bắt lỗi, và **mỗi người hiểu được code của người khác**. Vì vậy approve chỉ khi làm đủ 4 việc:

1. **Chạy thử:** checkout nhánh về máy (`git fetch` rồi `git checkout <nhánh>`), chạy test, mở app nếu là UI.
2. **Đọc theo checklist:**
   - *Quy trình:* tên nhánh, commit message, không có secret hay `.env`, CI xanh.
   - *Hợp đồng:* response đúng `schemas.py`; tiền là số nguyên VND; thời gian ISO 8601.
   - *Nguyên tắc sản phẩm:* LLM không tự tính số; mọi khẳng định có `evidence_id`; AI không tự thực hiện hành động liên quan tới tiền; không gửi PII lên LLM.
   - *Chất lượng:* có test cho phần mới; xử lý lỗi; không còn code chết hay `print` gỡ lỗi.
3. **Hỏi những gì mình chưa hiểu.** Câu hỏi "đoạn này để làm gì" là câu hỏi hợp lệ. Tác giả nên trả lời bằng comment trong code nếu câu trả lời có ích cho người đọc sau.
4. **Viết tóm tắt review** (bắt buộc, kể cả khi không có góp ý):
   ```
   Tóm tắt: PR này <làm gì, 1–2 câu bằng lời của reviewer>.
   Đã kiểm tra: <chạy test gì, thử tay gì>.
   Còn lo: <rủi ro hoặc câu hỏi còn mở, hoặc "không">.
   ```

**Không yêu cầu reviewer phải là chuyên gia mảng đó.** Tài review code ML của Tu không cần đánh giá thuật toán. Tài cần hiểu input, output, cách chạy, có test không, và có giải thích lại được không. Nếu cần ý kiến chuyên môn sâu, reviewer gắn thêm chủ mảng làm **reviewer phụ** (không bắt buộc approve).

### 4.5 Trình bày lại (teach-back) ở buổi sync 21:00
Mỗi người dành **2 phút** trình bày **1 PR của người khác** mà mình đã review hôm đó. Chủ PR chỉ bổ sung khi có chỗ sai. Tổng cộng 6 phút.

Lý do: ở chung kết (11/12), giám khảo kỹ thuật có thể hỏi **bất kỳ ai** về **bất kỳ phần nào**. Sau khoảng 8 ngày, mỗi người sẽ đã tự giải thích code của cả hai người kia nhiều lần.

### 4.6 Ngoại lệ
| Trường hợp | Cách làm |
|---|---|
| PR sửa **hợp đồng** (mục 5) | Cần approve của **cả 2 người còn lại** |
| PR chỉ sửa tài liệu trong `plan_and_report/` | 1 người bất kỳ approve. Nếu thay đổi phạm vi hay quyết định thì báo ở buổi sync |
| Sự cố gấp (CI của `main` đỏ, URL sập) | PR `fix/...`, ai đang online review trong 30 phút. Reviewer theo lịch xem lại sau và để lại tóm tắt |
| Reviewer vắng quá thời hạn | Chuyển sang người thứ ba, ghi lý do trong PR |

---

## 5. Vùng dùng chung và hợp đồng

Mỗi người sở hữu thư mục của mình (implementation_plan.md mục 1). **Các file sau là hợp đồng**, đụng tới là ảnh hưởng cả nhóm:

| File | Vì sao |
|---|---|
| `backend/alune/schemas.py` | Hình dạng JSON giữa backend và web |
| `backend/alune/ml/service.py` | Interface giữa backend và ML |
| Model DB và migration | Cấu trúc dữ liệu chung |
| `web/lib/openapi.json`, `web/lib/types.gen.ts` | Sinh tự động từ `schemas.py`, **không sửa tay** |
| `.github/workflows/`, `.githooks/` | Quy trình chung |
| `plan_and_report/implementation_plan.md` mục 3 | Bản mô tả hợp đồng |

**Quy trình sửa hợp đồng:**
1. Nhắn nhóm trước: sửa gì, vì sao.
2. Làm PR riêng (`refactor/<member>/contract-...`) chỉ chứa thay đổi hợp đồng, cộng fixture và stub tương ứng.
3. Cần **2 approve**.
4. Merge xong thì báo nhóm để mọi người `git merge origin/main`.

**Không sửa file thuộc thư mục của người khác** khi chưa hỏi. Cần sửa gấp thì nhắn chủ thư mục trước và gắn họ làm reviewer.

---

## 6. Dùng công cụ AI (Claude, ChatGPT, Copilot...)

- **Được dùng.** Ghi tên công cụ vào danh sách để đưa vào README mục "Công cụ AI đã dùng" (Điều 28.4 của thể lệ).
- **Không có dòng ghi công cho AI** trong commit hay mô tả PR. Một số công cụ tự thêm dòng này, nên phải kiểm tra trước khi commit. Hook sẽ chặn nếu còn.
- **Người commit chịu trách nhiệm** cho code AI sinh ra. Reviewer review như code bình thường.
- **Không dán** API key, file `.env`, `kaggle.json`, dữ liệu thô có điều khoản hạn chế, hay dữ liệu cá nhân thật vào công cụ AI.
- Ai dùng Claude Code có thể tự tạo `CLAUDE.md` ở máy mình (đã có trong `.gitignore`) và trỏ tới file này.

---

## 7. Công cụ ép quy tắc

| Lớp | Chặn được gì | Trạng thái |
|---|---|---|
| **Hook `commit-msg`** ([.githooks/commit-msg](../.githooks/commit-msg)) | Tiêu đề sai định dạng hoặc dài quá 72 ký tự; dòng ghi công AI | Có sẵn, **mỗi người cài 1 lần** |
| **Hook `pre-push`** ([.githooks/pre-push](../.githooks/pre-push)) | Push lên `main`; tên nhánh sai; nhánh chứa commit sai quy ước | Có sẵn, cài cùng lệnh trên |
| **PR template** | Thiếu mô tả, thiếu cách kiểm tra, quên reviewer | Có sẵn, GitHub tự điền |
| **CI** ([.github/workflows/ci.yml](../.github/workflows/ci.yml)) | Lint, test, build, lệch hợp đồng | Đang chạy |
| **Branch protection cho `main`** | Merge khi chưa có approve hoặc CI đỏ; push thẳng lên `main` từ máy chưa cài hook | **Chưa bật**, xem Phụ lục A3 |

**Cài hook** (chạy một lần trong thư mục repo, Windows dùng Git Bash hoặc PowerShell đều được):
```bash
git config core.hooksPath .githooks
```
Thử: `git commit --allow-empty -m "test"` phải bị chặn. Hook có thể bị bỏ qua bằng `--no-verify`. **Không dùng `--no-verify`** trừ khi cả nhóm đồng ý.

---

## 8. Mốc thời gian và quy tắc theo giai đoạn

| Giai đoạn | Được merge gì |
|---|---|
| Tới 22:00 30/11 | Mọi loại PR |
| 22:00 30/11 → 18:00 03/12 (**feature freeze**) | Chỉ `fix/`, `docs/`, `test/`, `perf/`. PR `feat/` cần cả nhóm đồng ý |
| Từ 18:00 03/12 (**đã nộp**) | **Không merge, không deploy** (Điều 31.4). Gắn tag `submission`, tắt auto-deploy |
| 04/12 → 11/12 | Chỉ theo dõi uptime và ngân sách LLM. Không sửa code |

---

## 9. Khi có sự cố

| Sự cố | Làm gì |
|---|---|
| Conflict khi `git merge origin/main` | Tự sửa ở máy. Conflict trong file của người khác thì gọi họ cùng sửa |
| CI đỏ trên PR | Tác giả sửa trước khi nhờ review. Không merge khi CI đỏ |
| Lỡ push lên `main` | **Không force push.** Báo nhóm ngay. Nếu cần gỡ thì làm PR `git revert` |
| Lỡ commit secret (API key, `.env`) | **Thu hồi key ngay** ở trang của nhà cung cấp, rồi báo Kiên. Xóa commit không đủ, vì key đã nằm trong lịch sử |
| Kẹt quá 1 giờ | Hỏi trong nhóm, không ngồi một mình |

---

## Phụ lục A — Phân tích: vì sao chọn cách này

### A1. Hiện trạng repo (27/11)
- **`main` chưa được bảo vệ.** Đã có 4 lần `main` thay đổi không qua PR: 3 lần merge thẳng (2 nhánh dựng nền của Kiên và nhánh LLM gateway của Tu, nhóm quyết định để kịp tiến độ) và 1 commit đẩy thẳng lên `main`. Lúc đó chưa có công cụ nào chặn.
- **3/24 commit trên `main` chưa đúng định dạng** (`add 1 sentence`, `more clarity about this app`, `add plan_and_report/project_overview.md`). Nguyên nhân là chưa có hook nhắc, không phải do cố ý.
- **Cặp review cũ dồn việc cho Kiên.** Theo implementation_plan.md mục 1, Kiên review PR của cả Tu và Tài, còn Tài không review ai. Kết quả: Tài không đọc code backend và ML, còn Kiên thành điểm nghẽn.
- **branch_git.md còn vài chỗ hở:**
  - Danh sách type của nhánh thiếu `chore` và `refactor`, dù có trong type của commit và baseline đã dùng `chore/`.
  - Mẫu tên nhánh có khoảng trắng thừa (`<tên-thành-viên> / <tên-tính-năng>`).
  - Nhắc "mẫu PR (Phần 5 bên dưới)" nhưng không có Phần 5.
  - Ví dụ lấy từ dự án khác (`bfs-solver`, `pygame-ui`).
  - Chưa nói ai merge, merge kiểu gì, cần CI hay không.

  File này và PR template lấp các chỗ đó. Nên sửa luôn branch_git.md cho khớp.

### A2. So sánh các cách review
| Cách | Ưu | Nhược |
|---|---|---|
| Cặp cố định (cách cũ) | Reviewer đúng chuyên môn, nhanh | Dồn tải, kiến thức không lan ra cả nhóm, có người không bao giờ review |
| **Xoay vòng xuôi/ngược theo ngày (chọn)** | Mỗi người đọc code của cả 2 người kia; tải đều; nhóm không phụ thuộc 1 người | Reviewer có thể không đủ chuyên môn để bắt lỗi sâu; đổi ngày làm đứt mạch ngữ cảnh |
| Mọi PR cần 2 reviewer | Phủ kiến thức nhiều nhất | Gấp đôi thời gian review, chậm đúng lúc gấp nhất |
| Cả nhóm cùng review (mob) | Hiểu chung tốt nhất | Khó sắp lịch chung với lịch học |

**Bù cho nhược điểm của xoay vòng:**
- Không đủ chuyên môn → checklist yêu cầu "hiểu và chạy được" chứ không yêu cầu "đánh giá thuật toán", và có reviewer phụ chuyên môn khi cần (4.4).
- PR hợp đồng là nơi lỗi đắt nhất → bắt buộc 2 approve (4.6).
- Đứt mạch ngữ cảnh → PR giữ reviewer lúc mở (4.2); buổi teach-back 21:00 nối lại (4.5).

**Vì sao đổi chiều theo ngày mà không theo mốc:** chỉ còn 8 ngày. Đổi theo mốc (M2, M3...) thì mỗi chiều chỉ chạy 1–2 lần, và một người có thể không đọc code của người kia trong 3–4 ngày liền.

### A3. Khoảng trống lớn nhất: `main` chưa được khóa
- Hook chỉ chạy ở máy đã cài, và có thể bỏ qua bằng `--no-verify`. Lớp chặn thật phải nằm trên GitHub.
- Theo tài liệu của GitHub, **branch protection và ruleset cho repo private cần gói GitHub Pro trở lên**. Repo này đang private, nên gói Free không bật được.
- Cách gỡ: chủ repo (Kiên) đăng ký **GitHub Student Developer Pack** (miễn phí cho sinh viên, có kèm GitHub Pro). Sau đó bật cho `main`:
  - Bắt buộc PR, 1 approve (PR hợp đồng thì nhắc nhau 2).
  - CI phải xanh.
  - Cấm force push, cấm xóa nhánh.
  - Không cho admin bỏ qua.
- Nếu chưa có Pro: dựa vào hook cộng kỷ luật nhóm. Có thể thêm 1 bước CI kiểm tra commit message của mọi PR để lỗi hiện đỏ trên GitHub (chưa làm, cần nhóm đồng ý).
- Kiểm tra lại trong **Settings → Branches** của repo, vì gói và tính năng của GitHub có thể thay đổi.

### A4. Chi phí thời gian
Nếu mỗi người mở 2–3 PR/ngày, mỗi người cũng review khoảng 2–3 PR/ngày. Với PR dưới 400 dòng, mỗi PR mất 20–30 phút, tức khoảng **1–1,5 giờ/ngày/người**, cộng 6 phút teach-back. Khoảng 15% thời gian làm việc. Đổi lại:
- Lỗi tích hợp bị bắt sớm (đây là rủi ro lớn nhất của 3 người làm song song trên hợp đồng chung).
- Không ai là điểm nghẽn duy nhất: một người ốm 1 ngày thì 2 người kia vẫn hiểu phần đó.
- Cả nhóm trả lời được câu hỏi chung kết về mọi phần của sản phẩm.
- Lịch sử commit sạch và đều cho cả 3 người, đúng tiêu chí ban tổ chức nói sẽ xét.

**Cách giữ chi phí thấp:** PR nhỏ là đòn bẩy lớn nhất. Review 3 PR × 150 dòng nhanh và kỹ hơn review 1 PR 450 dòng.

### A5. Rủi ro còn lại
| Rủi ro | Dấu hiệu | Xử lý |
|---|---|---|
| Review cho có (approve không đọc) | Tóm tắt review chung chung, approve sau 2 phút | Teach-back lộ ra ngay; nhắc ở buổi sync |
| Review thành nút thắt sát hạn | PR chờ quá thời hạn ở mục 4.3 | Chuyển người thứ ba; tách PR nhỏ hơn |
| Hook không được cài | Commit sai định dạng xuất hiện trên PR | Reviewer nhắc; bật branch protection (A3) |
| Đổi quy trình giữa chừng gây rối | Hỏi "hôm nay ai review" | Lịch cố định ở mục 4.2, ghi luôn vào PR template |
