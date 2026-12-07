# Kiến trúc chịu tải & Lộ trình mở rộng — Alune Backend

> Tài liệu này giải thích **tại sao** chọn từng giải pháp, **tác dụng thực tế** và **hướng mở rộng** khi sản phẩm vượt qua giai đoạn thi.

---

## 1. Bức tranh tổng thể

```
                         ┌─────────────────────────────────────────┐
                         │  Render Free / Starter / Standard / Pro  │
                         │                                           │
  User / Giám khảo ──▶  │  [Cloudflare CDN + WAF]  (tầng ngoài)   │
                         │        │                                  │
                         │        ▼                                  │
                         │  ┌─────────────────────────────────┐     │
                         │  │        FastAPI Process(es)        │     │
                         │  │                                   │     │
                         │  │  RequestIDMiddleware              │     │
                         │  │  RateLimitMiddleware  ────────────┼──▶ 429 nếu spam
                         │  │  CORSMiddleware                   │     │
                         │  │        │                          │     │
                         │  │        ▼                          │     │
                         │  │  Router / Endpoint                │     │
                         │  │        │                          │     │
                         │  │  ┌─────┴──────┐                  │     │
                         │  │  │            │                   │     │
                         │  │  ▼            ▼                   │     │
                         │  │ [TTL Cache] [LLM Semaphore]       │     │
                         │  │  Hit: 50ms   Slot free:           │     │
                         │  │  ▼           ▼                    │     │
                         │  │ Response  [LLM Gateway]           │     │
                         │  │           (circuit breaker,       │     │
                         │  │            key rotation,          │     │
                         │  │            fallback → template)   │     │
                         │  │                                   │     │
                         │  │  [CPU Threadpool]                 │     │
                         │  │  LightGBM / TreeSHAP              │     │
                         │  │  (không chặn event loop)          │     │
                         │  └─────────────────────────────────┘     │
                         │                                           │
                         │  [Keepalive Task] ─── self-ping /health  │
                         │  (chỉ Render Free)                        │
                         └─────────────────────────────────────────┘
                                   │
                                   ▼
                         [PostgreSQL / SQLite]
```

---

## 2. Tại sao chọn từng thành phần?

### 2.1. FastAPI + Uvicorn (không phải Flask, không phải Django)

| Tiêu chí | Flask | Django | **FastAPI** |
|---|---|---|---|
| Async native | ❌ | Một phần | ✅ Đầy đủ |
| Pydantic → OpenAPI tự động | ❌ | ❌ | ✅ (sinh `types.gen.ts` cho FE) |
| Cùng ngôn ngữ với LightGBM/SHAP | ✅ | ✅ | ✅ |
| Performance I/O bound | Thấp | Trung bình | **Cao** |

**Lý do cốt lõi:** Bottleneck thực sự của Alune là **chờ LLM API trả về** (2–8 giây/request), không phải tính toán thuần. FastAPI + asyncio xử lý hàng chục request đang "chờ LLM" song song chỉ bằng 1 worker — điều Flask không làm được.

### 2.2. Single Worker trên Render Free (không dùng Gunicorn multi-process)

Render Free chỉ có **512MB RAM** chia sẻ. Mỗi Python worker cần ~100–200MB:
- 2 workers × 150MB RAM model = 300MB → ổn với Render Starter (512MB)
- Nhưng Free tier: 1 worker là an toàn nhất, kết hợp với LLM Semaphore để xếp hàng thay vì cần nhiều process.

Lên Render Starter/Standard: chỉ cần đổi biến môi trường `WORKERS=2`, **không sửa code**.

### 2.3. LLM Semaphore (alune/concurrency.py)

**Vấn đề:** Nếu 10 giám khảo bấm Chat cùng lúc → 10 request đồng thời gọi LLM API → dễ bị rate limit của provider hoặc hết `DAILY_BUDGET_USD`.

**Giải pháp:** `asyncio.Semaphore(N)` giới hạn N request LLM chạy cùng lúc. Request thứ N+1 xếp hàng (không bị reject) tối đa 30 giây rồi mới báo lỗi "đang bận".

**Tác dụng thực tế:**
- Render Free (slot=1): Chỉ 1 LLM call/lúc, nhưng server **không bao giờ bị OOM** hay rate-limit provider.
- Render Starter (slot=3): 3 chat đồng thời thoải mái, hầu hết giám khảo chờ < 2 giây.
- Budget bảo toàn: Giới hạn concurrency = giới hạn tốc độ đốt tiền API.

```python
# Cách dùng trong router (khi thêm /api/chat):
from alune.concurrency import with_llm_slot, demo_cache

async def chat_endpoint(req: ChatRequest) -> ChatResponse:
    # 1. Kiểm tra cache trước (tránh tốn slot)
    cache_key = f"{session.persona_id}:{req.message}"
    if cached := demo_cache().get(cache_key):
        return cached

    # 2. Lấy slot LLM, xếp hàng nếu đang bận
    result = await with_llm_slot(
        _run_llm_pipeline(session, req),
        limit=get_settings().llm_concurrency,
    )
    demo_cache().set(cache_key, result)
    return result
```

### 2.4. CPU Threadpool (run_in_thread)

**Vấn đề:** Python asyncio là single-threaded. Nếu gọi `model.predict()` (LightGBM) trực tiếp trong async function → **event loop bị chặn** → toàn bộ server đứng hình trong 50–200ms mỗi lần chấm điểm.

**Giải pháp:** `asyncio.to_thread` / `loop.run_in_executor` đẩy tính toán nặng sang ThreadPoolExecutor riêng, event loop tiếp tục phục vụ request khác.

```python
# router/credit.py (khi thêm endpoint chấm điểm):
from alune.concurrency import run_in_thread

@router.get("/api/credit")
async def get_credit(session: Session = Depends(get_session)) -> CreditResult:
    # Không viết: return ml_service.score(session.user_id)  ← chặn event loop!
    return await run_in_thread(ml_service.score, session.user_id)
```

### 2.5. TTL In-Memory Cache

**Vấn đề:** 90% giám khảo sẽ dùng 3 persona có sẵn với các câu hỏi gợi ý giống nhau. Mỗi lần đều gọi LLM = tốn tiền và thời gian.

**Giải pháp:** TTLCache lưu kết quả 10 phút. Cache hit trả về trong **50ms**, không tốn 1 xu API LLM.

**Vì sao không dùng Redis ngay?**
- Redis cần external service (tốn tiền trên Render).
- Render Free: không có Redis add-on.
- TTLCache với `max_size=100` chỉ tốn ~2MB RAM — an toàn hoàn toàn.

**Lộ trình swap sang Redis:** Interface `get/set/delete/clear` giống hệt. Khi scale sang Render Standard + nhiều instances, chỉ cần thay `TTLCache` bằng class `RedisCache` cùng interface.

### 2.6. Keepalive (alune/keepalive.py)

**Vấn đề:** Render Free tự động sleep instance sau **15 phút không có traffic**. Khi Giám khảo truy cập → cold start **50–90 giây** → ấn tượng xấu hoặc bị chấm là "web sập".

**Giải pháp:** Background task trong chính FastAPI process tự ping `/api/health` mỗi 10 phút. Chi phí: vài KB/request, ~6 request/giờ.

**Giới hạn thực tế:** Render Free có thể vẫn sleep nếu không có traffic thật từ bên ngoài trong 30+ phút (phụ thuộc policy Render). Khuyến nghị kết hợp với **UptimeRobot** (miễn phí, ping 5 phút/lần từ bên ngoài).

**Render Starter+:** Bật "Always On" của Render → tắt keepalive (`KEEPALIVE_ENABLED=0`).

### 2.7. Rate Limit Middleware (sliding window per IP)

**Vấn đề:** Bot hoặc người dùng bấm F5 liên tục → hết `DAILY_BUDGET_USD` trong vài phút.

**Giải pháp:** Sliding window: đếm request của mỗi IP trong 60 giây vừa qua.
- `/api/chat`: 10 request/phút (đủ cho BGK thử nghiệm bình thường)
- Mọi endpoint: 60 request/phút

**Render Free (in-process):** Dict trong RAM, không cần Redis. Tự động xóa IP cũ để tránh memory leak.

**Scale-out (nhiều pod):** Thay `_IPStore` bằng Redis store — interface `count/record` giữ nguyên, không sửa middleware.

---

## 3. Cấu hình theo Render tier — Chỉ đổi env, không sửa code

| Tier | Giá/tháng | RAM | vCPU | `WORKERS` | `LLM_CONCURRENCY` | `RATE_LIMIT_CHAT` | Keepalive |
|---|---|---|---|---|---|---|---|
| **Free** | \$0 | 512MB shared | 0.1 shared | 1 | 1 | 20 | Bật (`=1`) |
| **Starter** | \$7 | 512MB | 0.5 | 1 | 3 | 20 | Tắt (`=0`) + UptimeRobot |
| **Standard** | \$25 | 2GB | 1 | 2 | 5 | 40 | Tắt |
| **Pro** | \$85 | 4GB | 2 | 4 | 8 | 30 | Tắt |
| **Scale-out** | Theo pod | - | - | 1/pod | 5/pod | Redis global | Tắt |

> **Khuyến nghị cho MoMo Tech Contest 2026:** Render **Starter ($7)** + UptimeRobot (miễn phí). Đủ chịu 10–20 giám khảo dùng đồng thời, không lo cold start, chi phí thấp nhất.

---

## 4. Lộ trình mở rộng sau cuộc thi

### Giai đoạn 1: MVP thật sự (1–3 tháng sau cuộc thi)
- Chuyển từ dữ liệu synthetic → dữ liệu giao dịch người dùng thật (opt-in).
- Thêm auth thật (OAuth2 / MoMo OAuth nếu được đối tác).
- **Redis cache** thay TTLCache khi số user > 1.000.
- **Postgres Read Replica** cho các query nặng (lịch sử giao dịch).

### Giai đoạn 2: Tích hợp đối tác (3–6 tháng)
- **API Gateway (Kong / AWS API Gateway):** Quản lý auth, rate limit, versioning tập trung cho nhiều client (web, mobile, đối tác B2B).
- **Webhook / Event Bus (Kafka hoặc AWS EventBridge):** Nhận sự kiện giao dịch real-time từ ví đối tác → trigger re-score tự động thay vì re-score khi user mở app.
- **ML Pipeline (MLflow / Metaflow):** Tự động retrain model khi có nhãn thật mới, so sánh Champion–Challenger với continuous delivery.

### Giai đoạn 3: Scale toàn hệ thống (6–12 tháng)
- **Kubernetes (EKS/GKE) + HPA:** Tự động scale từ 2 lên 50 pod theo CPU/request queue.
- **Dedicated Inference Service (Triton / BentoML):** Tách LightGBM và PhoBERT sang microservice riêng, giải phóng web server khỏi tính toán ML.
- **LLM Gateway tập trung (LiteLLM Proxy):** Một điểm quản lý tất cả LLM provider, load balance, logging tập trung, không để API key phân tán.
- **Vector DB (Weaviate / Qdrant):** Nếu mở rộng sang tư vấn sản phẩm tài chính, cần semantic search trên knowledge base sản phẩm ngân hàng.

### Hướng tích hợp trực tiếp vào hệ sinh thái MoMo / Fintech
```
MoMo Super App
    └── Alune Mini App (WebView / React Native)
            │
            ├── /api/chat        ← Trợ lý AI (đã có)
            ├── /api/credit      ← Credit Readiness (đã có)
            ├── /api/scam/check  ← Scam Guard (đã có)
            │
            └── Webhook nhận ← MoMo Transaction Events (cần MoMo partnership)
                              ← Re-score tự động khi có giao dịch mới
```

**Lợi thế thiết kế hiện tại:** Vì đã dùng `schemas.py` làm hợp đồng Pydantic + OpenAPI, bất kỳ MoMo service nào có thể tích hợp bằng cách consume `web/lib/openapi.json` — không cần viết lại API spec.

---

## 5. Tóm tắt quyết định thiết kế

| Quyết định | Thay thế bị loại | Lý do chọn |
|---|---|---|
| In-process rate limit (`_IPStore` dict) | Redis từ đầu | Render Free không có Redis; interface giống nhau → swap dễ |
| TTL cache in-memory | Redis Cache | 0 dependency, 2MB RAM, đủ cho demo 3 persona |
| `asyncio.Semaphore` cho LLM | Message Queue (Celery) | Celery cần Redis broker; Semaphore đủ dùng và 0 overhead |
| `run_in_executor` cho ML | Tách ML sang microservice | Microservice tăng độ phức tạp deploy; executor đủ trong 10 ngày thi |
| Self-ping keepalive | UptimeRobot only | UptimeRobot là external; self-ping chạy ngay không cần setup thêm |
| Single Uvicorn worker (Free) | Gunicorn multi-worker | 512MB RAM Free tier không đủ cho 2 workers + models |
| FastAPI (async) | Flask (sync) | Flask chặn thread khi chờ LLM; FastAPI xếp hàng không tốn thread |
