# Hướng dẫn Deploy Alune (Render hoặc Oracle Cloud)

Dự án đã cấu hình sẵn đầy đủ file cho cả **2 phương án deploy**:
- **Phương án A — Render (Nhanh nhất, ~5 phút):** dùng file `render.yaml` có sẵn (PostgreSQL + Backend Docker + Frontend Next.js).
- **Phương án B — Oracle Cloud Always Free VM (Khuyến nghị cho Hackathon / Demo BGK):** 24GB RAM miễn phí vĩnh viễn, **không ngủ đông**, có HTTPS tự động qua Caddy, chạy 1 lệnh `docker compose`.

---

## Phương án A: Deploy lên Render (1-Click Blueprint)

1. Vào [dashboard.render.com](https://dashboard.render.com) → chọn **New +** → **Blueprint**.
2. Chọn repo GitHub `MoMo_Tech_Alune`, nhánh **`main`**. Render sẽ tự đọc file [`render.yaml`](./render.yaml) và tạo 3 service:
   - `alune-db` (PostgreSQL miễn phí)
   - `alune-api` (FastAPI chạy Docker + LightGBM thật)
   - `alune-web` (Next.js 16)
3. Trong màn hình điền biến môi trường của Blueprint:
   - Trên **`alune-api`**:
     - `GEMINI_API_KEY_1` (hoặc `OPENAI_API_KEY_1` / `GROQ_API_KEY_1`): dán API key LLM của bạn.
     - `ALLOWED_ORIGINS`: điền URL frontend Render (sau khi tạo sẽ có dạng `https://alune-web.onrender.com`, hoặc URL Vercel nếu bạn host web trên Vercel).
   - Trên **`alune-web`**:
     - `NEXT_PUBLIC_API_URL`: điền URL backend Render (dạng `https://alune-api.onrender.com`).
4. Bấm **Apply** → chờ build xong (~5–8 phút lần đầu).
5. Kiểm tra:
   - Mở `https://alune-api.onrender.com/api/health` → trả `{"status":"ok", ...}`.
   - Mở `https://alune-web.onrender.com` → đăng nhập tài khoản demo (`an@alune.vn` / `123456`) và trải nghiệm.

> **Lưu ý Render Free:** `render.yaml` đã bật sẵn `KEEPALIVE_ENABLED=1` để hạn chế ngủ đông, nhưng lần đầu sau thời gian dài không dùng vẫn có thể mất 30–50 giây khởi động lại.

---

## Phương án B: Deploy lên Oracle Cloud VM (Docker Compose + Caddy HTTPS)

### Bước 1: Tạo VM & mở cổng trên Oracle Cloud
1. Tạo **Compute Instance** (Ubuntu 22.04/24.04 — gói Always Free Ampere A1 4 OCPU / 24GB RAM hoặc AMD Micro).
2. Trong **VCN → Subnet → Security List → Ingress Rules**, mở thêm 2 cổng TCP:
   - Port **`80`** (HTTP) từ `0.0.0.0/0`
   - Port **`443`** (HTTPS) từ `0.0.0.0/0`

### Bước 2: Cài Docker trên VM Ubuntu
SSH vào máy chủ rồi chạy:
```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
newgrp docker
# Mở firewall nội bộ Ubuntu (nếu iptables chặn cổng 80/443)
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
```

### Bước 3: Clone repo & cấu hình `.env`
```bash
git clone https://github.com/24122039Kien/MoMo_Tech_Alune.git
cd MoMo_Tech_Alune

# 1. Tạo backend/.env từ mẫu và điền API key LLM (GEMINI_API_KEY_1, ...) + ADMIN_KEY
cp backend/.env.example backend/.env
nano backend/.env

# 2. Tạo file .env ở thư mục gốc cho Docker Compose + Caddy
cat << 'EOF' > .env
POSTGRES_DB=alune
POSTGRES_USER=alune
POSTGRES_PASSWORD=thay_mat_khau_db_manh_tai_day

# Nếu đã trỏ tên miền về IP Oracle -> điền tên miền để Caddy tự cấp HTTPS miễn phí:
# APP_DOMAIN=alune.yourdomain.com
# ALLOWED_ORIGINS=https://alune.yourdomain.com
# NEXT_PUBLIC_API_URL=https://alune.yourdomain.com

# Nếu chưa có tên miền (truy cập trực tiếp qua IP public):
APP_DOMAIN=:80
ALLOWED_ORIGINS=http://<PUBLIC_IP_CUA_BAN>
NEXT_PUBLIC_API_URL=http://<PUBLIC_IP_CUA_BAN>
EOF
```

### Bước 4: Khởi chạy toàn bộ hệ thống
```bash
docker compose -f docker-compose.prod.yml up -d --build
```

Kiểm tra trạng thái các container:
```bash
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs -f api
```

Truy cập `http://<PUBLIC_IP_CUA_BAN>` (hoặc `https://alune.yourdomain.com` nếu đã trỏ domain) để dùng ngay!

---

## Danh sách kiểm tra trước khi demo Ban Giám Khảo
- [ ] `GET /api/health` trả `200 OK`
- [ ] `APP_ENV=prod` và `ML_IMPL=real` đã bật (ẩn `/docs` và chạy model LightGBM thật)
- [ ] Đã nạp ít nhất 1 khóa LLM (`GEMINI_API_KEY_1` hoặc `OPENAI_API_KEY_1` / `GROQ_API_KEY_1`)
- [ ] `ALLOWED_ORIGINS` khớp chính xác với URL frontend (không có dấu `/` ở cuối)
- [ ] Không commit file `.env` hay `.env.local` lên Git
