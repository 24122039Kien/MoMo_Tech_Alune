# Scam Guard: ba tầng trong app (29/11/2026)

Code: `backend/alune/scam/` (`guard.py` gộp kết quả). Thay cho kết luận ở `EDA.md` mục 4.

| Tầng | Khi nào chạy | Được làm gì |
|---|---|---|
| 1. Luật (`rules.py`, `rules.yaml`) | Mọi tin | Quyết định mức ban đầu. Báo **cao** thì dừng, không gọi LLM |
| 2. LLM (`llm.py`, vai `scam`) | Tin luật chưa báo cao | Chỉ **nâng** mức: `high` thì cao; không chắc chắn thì trung bình; quảng cáo không chắc chắn thì giữ nguyên |
| 3. Model nhỏ (`classifier.py`) | LLM không trả lời | Chỉ nâng từ thấp lên **trung bình** |

- Số điện thoại và dãy từ 8 chữ số được che trước khi **tầng 2** gửi tin cho LLM. Router, sub-agent và composer của graph vẫn nhận tin gốc.
- Câu trích của LLM chỉ hiện khi đúng nguyên văn trong tin.

## Số đo (`backend/eval/reports/scam_guard.md`)

Test SMS đã bỏ tin gần trùng, 504 tin, 85 lừa đảo hoặc rác:

| Tình huống | Cảnh báo cao: precision / recall / báo nhầm | Trung bình trở lên: precision / recall / báo nhầm |
|---|---|---|
| Chỉ luật | 0,96 / 0,31 / 0,2% | 0,79 / 0,53 / 2,9% |
| Luật + LLM | 0,77 / 0,84 / 5,0% | 0,58 / 0,84 / 12,4% |
| Luật + model nhỏ (LLM sập) | 0,96 / 0,31 / 0,2% | 0,70 / 0,95 / 8,1% |

22 kịch bản Alune (13 lừa đảo), luật + LLM: cảnh báo cao bắt 13/13, không báo nhầm.

## Cách chọn quy tắc của LLM

Đo 5 cách trên 150 tin lấy ngẫu nhiên từ **train** (`scam_policy.md`). Cảnh báo cao khi LLM nói
`is_scam` và `risk = high`: precision 0,87, recall 0,92, báo nhầm 4,5%.

## Giới hạn

- Tập test đã được xem khi đo riêng luật và LLM trước đó, nên số trên không hoàn toàn mù.
- Nhãn 1 của dataset gồm cả tin rác, không chỉ lừa đảo.
- 22 kịch bản ít và do nhóm tự viết.
- Mức "trung bình trở lên" báo nhầm 12%: trung bình chỉ nhắc kiểm tra, không chặn chuyển tiền.
- Chưa đo trên tin chat thật của sinh viên.
