Từ nhánh main sẽ chứa các khuôn mẫu có sẵn, nhiệm vụ của từng thành viên là pull về và điền theo khuôn mẫu (có thể thêm, chỉnh sửa các file, folder cần thiết, liên quan)

Quy tắc đặt tên nhánh phải tuân theo nguyên tắc sau:


<loại-nhánh>/<tên-thành-viên> / <tên-tính-năng>
Các tiền tố loại nhánh:
feat/: Phát triển thuật toán hoặc tính năng mới (ví dụ: feat/nam/bfs-solver, feat/hiep/core-state, feat/hung/pygame-ui).
fix/: Sửa lỗi logic hoặc thuật toán (ví dụ: fix/tuan/visited-cycle-dfs).
docs/: Viết báo cáo, cập nhật README (ví dụ: docs/an/heuristic-proof).
perf/: Tối ưu thời gian chạy hoặc bộ nhớ (ví dụ: perf/tuan/priority-queue-ucs).
test/: Viết bộ dữ liệu test case hoặc script benchmark (ví dụ: test/an/benchmark-script).

Quy tắc commit message phải tuân theo nguyên tắc sau:
<type>(<scope>): <mô tả ngắn gọn hành động đã làm> 

Các thành phần:
type (Bắt buộc):
feat: Thêm tính năng/thuật toán mới.
fix: Sửa lỗi.
refactor: Viết lại code cho sạch/tối ưu hơn mà không đổi logic hay thêm tính năng.
perf: Tối ưu hiệu năng (giảm RAM, tăng tốc độ chạy).
docs: Cập nhật tài liệu, docstring, file Markdown.
test: Thêm map mới, test case mới.
chore: Cấu hình môi trường, thư viện trong requirements.txt.
scope (Không bắt buộc nhưng nên có): Tên module hoặc thuật toán chịu tác động (ví dụ: core, bfs, astar, gui, state, metrics).
mô tả: Ngắn gọn dưới 72 ký tự, dùng thể mệnh lệnh hoặc mô tả trực tiếp hành động.

Atomic Commits: Chia nhỏ công việc. Mỗi commit chỉ giải quyết đúng 1 vấn đề nhỏ (ví dụ: commit 1 cài đặt queue, commit 2 xử lý backtrack đường đi).
Không commit code lỗi: Trước khi bấm commit, hãy đảm bảo file đó không chứa lỗi cú pháp làm crash chương trình.


Note: nguyên tắc đánh giá sẽ dựa thêm vào cách thức commit của từng thành viên


Quy trình làm mẫu (tham khảo):
Mỗi khi bắt đầu làm một nhiệm vụ mới, các thành viên thực hiện chuẩn chỉnh chuỗi lệnh sau:
Bước 1: Đồng bộ mã nguồn từ main mới nhất
Bash
git checkout main
git pull origin main

Bước 2: Tạo nhánh mới cho tính năng được giao
Bash
git checkout -b feat/ten-thuat-toan

Bước 3: Code và Commit cục bộ trên máy
Sau khi hoàn thiện một hàm hoặc một chức năng nhỏ:
Bash
git status
git add src/solvers/bfs.py
git commit -m "feat(bfs): implement queue exploration logic"

Bước 4: Cập nhật nhánh của mình theo main mới nhất trước khi nộp
(Nhằm phát hiện và giải quyết xung đột mã nguồn - Conflict ngay trên máy mình trước khi tạo PR)
Bash
git fetch origin
git merge origin/main
# Nếu có conflict, mở file bị xung đột lên resolve, sau đó git commit

Bước 5: Đẩy nhánh lên GitHub
Bash
git push -u origin feat/ten-thuat-toan

Bước 6: Tạo Pull Request (PR) và tag Mentor
Vào giao diện GitHub của repository, ấn New Pull Request:
Base branch: main
Compare branch: feat/ten-thuat-toan
Điền mô tả theo mẫu PR (Phần 5 bên dưới).
Mục Reviewers: Chọn đúng thành viên là Mentor chỉ định rà soát của mình.

Không có dòng co-authored by Claude