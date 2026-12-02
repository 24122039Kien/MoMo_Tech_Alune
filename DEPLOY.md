# Deploy Alune

Hướng dẫn đưa Alune lên mạng cho Ban Giám Khảo dùng thử. Có hai cách, cả hai đều chạy đủ ba phần: Postgres, API (FastAPI, `backend/`), Web (Next.js, `web/`).

| | A. Render (Blueprint) | B. Máy ảo + Docker Compose |
|---|---|---|
| Thời gian | ~15 phút | ~40 phút |
| Chi phí | Miễn phí | Miễn phí (Oracle Cloud Always Free) |
| Ngủ khi không có khách | Có, sau 15 phút (keepalive giảm bớt, xem A.4) | Không |
| RAM cho API | 512 MB | Theo máy (Oracle A1: tới 24 GB) |
| HTTPS | Tự có | Caddy tự lấy chứng chỉ khi có tên miền |
| Dùng khi | Cần chạy nhanh | Bản chính thức cho BGK (11/12 vẫn phải chạy ổn) |

> **Luật thi (Điều 31.4)**: sau 18:00 03/12/2026 không được sửa code hay deploy lại. Deploy và kiểm tra xong trước giờ đó. Từ 04/12 đến 11/12 chỉ được chạy smoke test (chỉ đọc) để theo dõi.

---

## 1. Biến môi trường

Mọi cấu hình nằm trong biến môi trường; **không có key, mật khẩu hay URL deploy nào viết cứng trong code**. Ba file mẫu:

| File mẫu | Copy thành | Dùng cho |
|---|---|---|
| `backend/.env.example` | `backend/.env` | API: key LLM, database, CORS, giới hạn tải |
| `web/.env.example` | `web/.env.local` (local) hoặc biến của nền tảng | Web: địa chỉ API, ngày demo (đọc **lúc build**) |
| `.env.example` (gốc repo) | `.env` | Chỉ cho phương án B: mật khẩu Postgres, tên miền |

Các file `.env*` (trừ `.env.example`) đã nằm trong `.gitignore`. Đừng dán key vào code, commit, issue, chat nhóm hay ảnh chụp màn hình.

### 1.1 API (backend)

| Biến | Bắt buộc khi prod | Giá trị cho deploy | Ghi chú |
|---|---|---|---|
| `APP_ENV` | Có | `prod` | Ẩn `/docs`, ẩn trường kỹ thuật trong câu trả lời, log JSON |
| `DATABASE_URL` | Có | URL Postgres | `postgres://...` của Render cũng nhận. Prod không chạy với SQLite |
| `ML_IMPL` | Có | `real` | Model tín dụng thật. `stub` bị chặn khi prod |
| `ALLOWED_ORIGINS` | Có | URL của web, vd. `https://alune-web.onrender.com` | Không có `/` ở cuối; nhiều URL cách nhau bằng dấu phẩy; **không** dùng `*` |
| `GEMINI_API_KEY_1` | Nên có | Key Google AI Studio | Không có key nào thì chat và quét hóa đơn chạy bằng template (vẫn dùng được, kém tự nhiên hơn). Thêm `_2`, `_3`... để có thêm quota |
| `ADMIN_KEY` | Không | `openssl rand -hex 24` | Gửi trong header `X-Admin-Key` để xem thông tin kỹ thuật trên prod. Nếu đặt thì phải dài ≥ 24 ký tự |
| `FORWARDED_ALLOW_IPS` | Nên có | Render: `*`; Compose: `*` | Để rate limit thấy IP thật của người dùng sau proxy |
| `DAILY_BUDGET_USD` | Không | `5` | Vượt thì LLM dừng, app trả template |
| `RATE_LIMIT_GLOBAL`, `RATE_LIMIT_CHAT` | Không | `120`, `20` | Số request/phút mỗi IP. Giám khảo dùng chung wifi hội trường là chung một IP: đừng đặt thấp hơn. `RATE_LIMIT_CHAT` tính chung chat, quét hóa đơn và quét chuyển khoản |
| `MAX_CONCURRENT_CHATS` | Không | Render Free: `1` | Số lượt chat chạy cùng lúc |
| `KEEPALIVE_ENABLED` | Không | Render Free: `1`; máy ảo: `0` | |
| `KEEPALIVE_URLS` | Không | URL của web trên Render | API tự ping chính nó qua `RENDER_EXTERNAL_URL` (Render đặt sẵn) |
| `DEMO_TODAY` | Không | `2026-11-30` | "Hôm nay" của dữ liệu demo; phải trùng `NEXT_PUBLIC_DEMO_TODAY` của web |
| `LANGSMITH_TRACING` | Không | `false` | Giữ tắt: dữ liệu người dùng không rời server |
| `WORKERS` | Không | `1` | Rate limit và ngân sách nằm trong bộ nhớ mỗi process: nhiều worker là nhân giới hạn lên |

Đầy đủ và giải thích từng biến: [backend/.env.example](backend/.env.example).

**API tự từ chối khởi động** (log ghi rõ lý do) khi `APP_ENV=prod` mà: database là SQLite, `ML_IMPL=stub`, `ALLOWED_ORIGINS` trống hoặc có `*`, `ADMIN_KEY` ngắn hơn 24 ký tự, hoặc `DATABASE_URL` còn mật khẩu mẫu `alune`. Sửa biến theo thông báo rồi khởi động lại.

### 1.2 Web

`NEXT_PUBLIC_*` được **gắn vào code lúc build**: đổi giá trị thì phải build lại web (Render: *Manual Deploy*; Compose: `up -d --build web`).

| Biến | Giá trị | Ghi chú |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | Render: URL của API. Compose: **để trống** | Trống = gọi `/api/*` cùng domain, Caddy chuyển sang API |
| `NEXT_PUBLIC_DEMO_TODAY` | `2026-11-30` | Lệch với API thì console trình duyệt có cảnh báo |

### 1.3 Tạo chuỗi bí mật

```bash
openssl rand -hex 24        # ADMIN_KEY
openssl rand -base64 32     # POSTGRES_PASSWORD (phương án B)
```

Không có `openssl` trên Windows: `python -c "import secrets; print(secrets.token_hex(24))"`.

---

## 2. Phương án A: Render

### A.1 Tạo dịch vụ

1. [dashboard.render.com](https://dashboard.render.com) → **New +** → **Blueprint** → chọn repo `MoMo_Tech_Alune`, nhánh `main`. Render đọc [render.yaml](render.yaml) và tạo:
   - `alune-db`: Postgres
   - `alune-api`: API, build từ `backend/Dockerfile`
   - `alune-web`: Web Next.js
2. Màn hình hỏi các biến `sync: false`. Lúc này chưa biết URL nên điền tạm:
   - `alune-api` → `GEMINI_API_KEY_1`: key của bạn. `ALLOWED_ORIGINS`: `https://alune-web.onrender.com` (đổi ở bước A.2 nếu Render đặt tên khác). Các key provider không dùng thì để trống.
   - `alune-web` → `NEXT_PUBLIC_API_URL`: `https://alune-api.onrender.com`.
   - `KEEPALIVE_URLS` (của `alune-api`): `https://alune-web.onrender.com`.
3. **Apply**. Lần build đầu mất 5–10 phút.

`ADMIN_KEY` do Render tự sinh; xem trong tab *Environment* của `alune-api`.

### A.2 Khớp URL thật

Khi hai service đã chạy, mở từng service lấy URL thật (góc trên trang service):

1. Nếu URL web khác `https://alune-web.onrender.com`: sửa `ALLOWED_ORIGINS` và `KEEPALIVE_URLS` của `alune-api` → *Save* (API tự khởi động lại).
2. Nếu URL API khác `https://alune-api.onrender.com`: sửa `NEXT_PUBLIC_API_URL` của `alune-web` → **Manual Deploy → Deploy latest commit** (biến này cần build lại).

### A.3 Kiểm tra

Làm mục 4 (Kiểm tra sau deploy).

### A.4 Giới hạn của gói miễn phí

- **Ngủ sau 15 phút không có khách**, lần mở sau phải chờ 30–50 giây. Keepalive ping qua địa chỉ công khai mỗi 10 phút để giữ cả API lẫn web thức. Nếu vẫn ngủ, thêm một dịch vụ ping ngoài (UptimeRobot, 5 phút/lần) vào `https://<api>/api/health` và URL web.
- **750 giờ chạy/tháng cho cả workspace.** Hai service chạy liên tục dùng ~48 giờ/ngày: đủ từ 02/12 tới 11/12 (~480 giờ), nhưng không đủ cả tháng.
- **Postgres miễn phí hết hạn 30 ngày** sau khi tạo: tạo từ 02/12 thì vẫn còn qua 11/12.
- **512 MB RAM**: đủ cho LightGBM; đừng bật `TTS_ENGINE=vieneu`.
- Deploy lại: push lên `main` (`autoDeploy: true`), hoặc *Manual Deploy*. Quay về bản trước: tab *Events* → bản deploy cũ → **Rollback**.

---

## 3. Phương án B: Máy ảo + Docker Compose + Caddy

Bốn container: `postgres`, `api`, `web`, `caddy`. Chỉ Caddy mở cổng ra ngoài (80, 443): nó chuyển `/api/*` sang API và phần còn lại sang web, trên **cùng một domain** (không cần CORS chéo, không lo trang https gọi API http).

### B.1 Tạo máy và mở cổng

1. Oracle Cloud → **Compute → Instance**: Ubuntu 22.04/24.04, Ampere A1 (Always Free). Lưu khóa SSH.
2. **VCN → Subnet → Security List → Ingress Rules**: thêm TCP `80` và `443` từ `0.0.0.0/0`. Không mở cổng `5432`, `8000`, `3000`.
3. (Nên có) Trỏ một tên miền (bản ghi A) về IP public của máy: Caddy sẽ tự lấy chứng chỉ HTTPS.

### B.2 Cài Docker

```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER && newgrp docker
# Ubuntu trên Oracle chặn cổng bằng iptables:
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo netfilter-persistent save
```

### B.3 Lấy code và điền cấu hình

```bash
git clone https://github.com/24122039Kien/MoMo_Tech_Alune.git
cd MoMo_Tech_Alune

cp backend/.env.example backend/.env
nano backend/.env       # GEMINI_API_KEY_1, ADMIN_KEY (openssl rand -hex 24)

cp .env.example .env
nano .env               # POSTGRES_PASSWORD (openssl rand -base64 32), APP_DOMAIN, ALLOWED_ORIGINS
chmod 600 .env backend/.env
```

Trong `.env` ở gốc:

```bash
POSTGRES_PASSWORD=<chuỗi ngẫu nhiên>
# Có tên miền:
APP_DOMAIN=alune.example.com
ALLOWED_ORIGINS=https://alune.example.com
# Chưa có tên miền (chỉ http):
# APP_DOMAIN=:80
# ALLOWED_ORIGINS=http://<IP public>
NEXT_PUBLIC_API_URL=
```

Compose tự đặt `APP_ENV=prod`, `ML_IMPL=real`, `DATABASE_URL` (trỏ vào container `postgres`), `WORKERS=1` và tắt keepalive. Các giá trị này ghi đè `backend/.env`. Thiếu `POSTGRES_PASSWORD` hoặc `ALLOWED_ORIGINS` thì compose dừng ngay và báo tên biến.

### B.4 Chạy

```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml ps           # 4 container "running", api "healthy"
docker compose -f docker-compose.prod.yml logs -f api  # Ctrl+C để thoát
```

### B.5 Cập nhật, sao lưu, quay lại

```bash
# Cập nhật lên main mới nhất
git pull && docker compose -f docker-compose.prod.yml up -d --build

# Quay về một commit cũ
git checkout <commit> && docker compose -f docker-compose.prod.yml up -d --build

# Sao lưu database (dữ liệu phiên demo)
docker compose -f docker-compose.prod.yml exec postgres pg_dump -U alune alune > backup.sql
```

---

## 4. Kiểm tra sau deploy

Thay `API` bằng URL API (phương án B: chính domain của web).

```bash
# 1. Sống, đúng chế độ, đúng ngày demo
curl -s $API/api/health
# {"ok":true,"version":"...","ml_impl":"real","demo_today":"2026-11-30"}

# 2. Không lộ tài liệu API khi prod (phải là 404)
curl -s -o /dev/null -w "%{http_code}\n" $API/docs

# 3. Header bảo mật có mặt
curl -s -D - -o /dev/null $API/api/health | grep -iE "x-content-type-options|x-frame-options|strict-transport"

# 4. Toàn bộ luồng demo (phiên, ví, chat có kế hoạch mua, Scam Guard, chuyển tiền từ tin nhắn),
#    chạy từ máy bạn
cd backend && python scripts/smoke_test.py --url $API
```

`smoke_test.py` báo lỗi cả khi chat "thành công" nhưng trả lời bằng template: nghĩa là key LLM sai, hết quota hoặc hết `DAILY_BUDGET_USD`. Trên GitHub có workflow chạy tay **Smoke test (deployed API)** làm việc tương tự.

Sau đó mở web trên **cả điện thoại và máy tính**:

- [ ] Đăng nhập tài khoản demo An (mật khẩu demo hiện trên màn hình đăng nhập)
- [ ] Tổng quan có số dư, hóa đơn sắp đến hạn
- [ ] Chat: "Mua tai nghe 1,8 triệu trả góp được không?" có câu trả lời kèm chip bằng chứng
- [ ] Chat: "Mua laptop 50 triệu được không?" mở đầu bằng một câu kết luận, có các bước kèm ngày
- [ ] Chuyển tiền từ ảnh: tải ảnh chụp thông tin chuyển khoản, các trường được điền, lệnh chờ xác nhận (key LLM phải còn quota, role `vision`)
- [ ] Đặt PIN ở Cá nhân, rồi xác nhận một hành động bằng PIN
- [ ] Chuyển tiền theo kịch bản Chi bị chặn ở mức D
- [ ] Đổi sang tiếng Anh, giao diện đổi theo
- [ ] Tab *Console* của trình duyệt không có lỗi đỏ, không có cảnh báo "Ngày demo lệch"

### File nén mã nguồn để nộp

Sau lần merge cuối (trước 18:00 03/12), trên đúng commit đang deploy:

```bash
cd backend && python scripts/make_source_zip.py --ref origin/main
```

Script đóng gói bằng `git archive` (chỉ file git theo dõi, nên `.env`, `kaggle.json`, dữ liệu thô, `*.db`, video không lọt vào), rồi mở file zip ra kiểm tra lần nữa: thấy đường dẫn cấm hoặc chuỗi giống API key thì xóa file và báo lỗi. Kết quả ở `submission/alune_source_<sha>.zip` (không commit).

---

## 5. Danh sách bảo mật trước khi giao link cho BGK

- [ ] `APP_ENV=prod`, `/docs` trả 404
- [ ] `ALLOWED_ORIGINS` đúng URL web, không có `*`
- [ ] `ADMIN_KEY` ngẫu nhiên ≥ 24 ký tự (hoặc để trống), không gửi cho ai ngoài nhóm
- [ ] Mật khẩu Postgres ngẫu nhiên (phương án B); cổng 5432, 8000, 3000 không mở ra ngoài
- [ ] Key LLM chỉ nằm trong biến môi trường của nền tảng hoặc `backend/.env` trên máy chủ (`chmod 600`)
- [ ] `DAILY_BUDGET_USD` đặt mức chấp nhận được nếu đã bật thanh toán cho key
- [ ] `LANGSMITH_TRACING=false`
- [ ] `git status` trên máy deploy không có `.env` nào được theo dõi
- [ ] Nếu key từng lộ (dán nhầm, commit nhầm): thu hồi key đó trên trang của provider rồi tạo key mới; xóa khỏi lịch sử git là chưa đủ

---

## 6. Sự cố thường gặp

| Hiện tượng | Nguyên nhân | Cách sửa |
|---|---|---|
| API không khởi động, log có `APP_ENV=prod cần ...` | Cấu hình thiếu hoặc không an toàn (mục 1.1) | Sửa đúng biến được nêu |
| Web báo "Failed to fetch", console có lỗi CORS | `ALLOWED_ORIGINS` không khớp URL web (thừa `/`, sai `http`/`https`) | Sửa `ALLOWED_ORIGINS` của API |
| Web vẫn gọi API cũ hoặc `localhost:8000` | `NEXT_PUBLIC_API_URL` chỉ có hiệu lực lúc build | Build lại web |
| Chat trả lời kiểu mẫu, không tự nhiên | Không có key LLM, key sai, hết quota hoặc hết ngân sách ngày | Xem log `llm_template ... skipped=` của API; thêm key hoặc tăng `DAILY_BUDGET_USD` |
| Quét hóa đơn báo "Chưa đọc được ảnh" | Như trên (role `vision` dùng cùng key) hoặc ảnh không rõ tổng tiền | Như trên; hoặc nhập tay |
| Lỗi 429 "Quá nhiều yêu cầu" | Rate limit theo IP; sau proxy mà thiếu `FORWARDED_ALLOW_IPS` thì mọi người chung một IP | Đặt `FORWARDED_ALLOW_IPS`; tăng `RATE_LIMIT_*` nếu cần |
| Lần mở đầu chậm 30–50 giây (Render) | Service đang ngủ | Bình thường với gói Free; xem A.4 |
| "Tháng này" trống hoặc số liệu lệch giữa các màn | `DEMO_TODAY` và `NEXT_PUBLIC_DEMO_TODAY` khác nhau | Đặt cùng một ngày cho cả hai, build lại web |

Mỗi lỗi hiện cho người dùng kèm mã `#a1b2c3d4`: tìm mã đó trong log API là thấy toàn bộ request.
