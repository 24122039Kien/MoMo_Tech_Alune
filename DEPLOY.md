# Deploy Alune

Guide for deploying Alune online so the Judging Panel can try it out. There are two options, both running all three components: Postgres, API (FastAPI, `backend/`), and Web (Next.js, `web/`).

| | A. Render (Blueprint) | B. Virtual Machine + Docker Compose |
|---|---|---|
| Setup time | ~15 minutes | ~40 minutes |
| Cost | Free | Free (Oracle Cloud Always Free) |
| Sleeps when idle | Yes, after 15 minutes (keepalive mitigates this, see A.4) | No |
| RAM for API | 512 MB | Depends on VM (Oracle A1: up to 24 GB) |
| HTTPS | Built-in | Caddy automatically provisions certificates with a domain |
| Best for | Quick deployment | Official build for the Judging Panel (must still run reliably on 11/12) |

> **Competition Rule (Article 31.4)**: No code changes or redeployments are allowed after 18:00 on 03/12/2026. Finish deploying and verifying before that deadline. From 04/12 to 11/12, only read-only smoke tests are permitted for monitoring.

---

## 1. Environment Variables

All configuration lives in environment variables; **no keys, passwords, or deployment URLs are hardcoded in the codebase**. Three template files:

| Template file | Copy to | Used for |
|---|---|---|
| `backend/.env.example` | `backend/.env` | API: LLM keys, database, CORS, rate/concurrency limits |
| `web/.env.example` | `web/.env.local` (local) or platform env vars | Web: API URL, demo date (read **at build time**) |
| `.env.example` (repo root) | `.env` | Option B only: Postgres password, domain name |

All `.env*` files (except `.env.example`) are listed in `.gitignore`. Never paste keys into code, commits, issues, group chats, or screenshots.

### 1.1 API (backend)

| Variable | Required in prod | Value for deploy | Notes |
|---|---|---|---|
| `APP_ENV` | Yes | `prod` | Hides `/docs`, hides technical fields in responses, enables JSON logging |
| `DATABASE_URL` | Yes | Postgres URL | Render's `postgres://...` is also accepted. Prod does not run on SQLite |
| `ML_IMPL` | Yes | `real` | Real credit model. `stub` is blocked in prod |
| `ALLOWED_ORIGINS` | Yes | Web URL, e.g. `https://alune-web.onrender.com` | No trailing `/`; separate multiple URLs with commas; do **not** use `*` |
| `GEMINI_API_KEY_1` | Recommended | Google AI Studio key | Without any key, chat and receipt scanning fall back to templates (still usable, less natural). Add `_2`, `_3`... for extra quota |
| `ADMIN_KEY` | No | `openssl rand -hex 24` | Send in the `X-Admin-Key` header to inspect technical info in prod. If set, must be ≥ 24 characters |
| `FORWARDED_ALLOW_IPS` | Recommended | Render: `*`; Compose: `*` | Allows rate limiting to see the real client IP behind a proxy |
| `DAILY_BUDGET_USD` | No | `5` | Once exceeded, LLM calls stop and the app falls back to templates |
| `RATE_LIMIT_GLOBAL`, `RATE_LIMIT_CHAT` | No | `120`, `20` | Requests/minute per IP. Judges on the same venue Wi-Fi share one IP: do not set lower. `RATE_LIMIT_CHAT` covers chat, receipt scanning, and transfer scanning combined |
| `MAX_CONCURRENT_CHATS` | No | Render Free: `1` | Maximum concurrent chat turns |
| `KEEPALIVE_ENABLED` | No | Render Free: `1`; VM: `0` | |
| `KEEPALIVE_URLS` | No | Render Web URL | The API pings itself via `RENDER_EXTERNAL_URL` (set automatically by Render) |
| `DEMO_TODAY` | No | `2026-11-30` | "Today" for demo data; must match `NEXT_PUBLIC_DEMO_TODAY` on Web |
| `LANGSMITH_TRACING` | No | `false` | Keep disabled so user data never leaves the server |
| `WORKERS` | No | `1` | Rate limits and daily budget are stored in per-process memory: multiple workers multiply the limits |

Full list and explanation of every variable: [backend/.env.example](backend/.env.example).

**The API refuses to start** (logging the exact reason) when `APP_ENV=prod` and any of the following is true: database is SQLite, `ML_IMPL=stub`, `ALLOWED_ORIGINS` is empty or contains `*`, `ADMIN_KEY` is shorter than 24 characters, or `DATABASE_URL` still uses the sample password `alune`. Fix the variable reported in the log and restart.

### 1.2 Web

`NEXT_PUBLIC_*` variables are **baked into the bundle at build time**: changing a value requires rebuilding Web (Render: *Manual Deploy*; Compose: `up -d --build web`).

| Variable | Value | Notes |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | Render: API URL. Compose: **leave empty** | Empty = calls `/api/*` on the same domain, routed to the API by Caddy |
| `NEXT_PUBLIC_DEMO_TODAY` | `2026-11-30` | If mismatched with the API, the browser console logs a warning |

### 1.3 Generating Secret Strings

```bash
openssl rand -hex 24        # ADMIN_KEY
openssl rand -base64 32     # POSTGRES_PASSWORD (Option B)
```

If `openssl` is not installed on Windows: `python -c "import secrets; print(secrets.token_hex(24))"`.

---

## 2. Option A: Render

### A.1 Create Services

1. Go to [dashboard.render.com](https://dashboard.render.com) → **New +** → **Blueprint** → select the `MoMo_Tech_Alune` repo, branch `main`. Render reads [render.yaml](render.yaml) and creates:
   - `alune-db`: Postgres
   - `alune-api`: API, built from `backend/Dockerfile`
   - `alune-web`: Next.js Web app
2. The screen prompts for `sync: false` variables. Since final URLs are not yet known, enter temporary placeholders:
   - `alune-api` → `GEMINI_API_KEY_1`: your key. `ALLOWED_ORIGINS`: `https://alune-web.onrender.com` (update in step A.2 if Render assigns a different name). Leave unused provider keys blank.
   - `alune-web` → `NEXT_PUBLIC_API_URL`: `https://alune-api.onrender.com`.
   - `KEEPALIVE_URLS` (on `alune-api`): `https://alune-web.onrender.com`.
3. Click **Apply**. The initial build takes 5–10 minutes.

`ADMIN_KEY` is auto-generated by Render; view it under the *Environment* tab of `alune-api`.

### A.2 Match Actual URLs

Once both services are running, open each service to copy its actual URL (top corner of the service page):

1. If the Web URL differs from `https://alune-web.onrender.com`: update `ALLOWED_ORIGINS` and `KEEPALIVE_URLS` on `alune-api` → *Save* (the API restarts automatically).
2. If the API URL differs from `https://alune-api.onrender.com`: update `NEXT_PUBLIC_API_URL` on `alune-web` → **Manual Deploy → Deploy latest commit** (this variable requires a rebuild).

### A.3 Verification

Follow Section 4 (Post-Deployment Verification).

### A.4 Free Tier Limitations

- **Sleeps after 15 minutes of inactivity**, causing the next request to wait 30–50 seconds. Keepalive pings the public URLs every 10 minutes to keep both API and Web awake. If it still sleeps, add an external pinger (e.g., UptimeRobot, every 5 minutes) targeting `https://<api>/api/health` and the Web URL.
- **750 instance hours/month across the workspace.** Two continuously running services consume ~48 hours/day: enough from 02/12 through 11/12 (~480 hours), but not for a full month.
- **Free Postgres expires 30 days** after creation: creating it on 02/12 keeps it active well past 11/12.
- **512 MB RAM**: enough for LightGBM; do not enable `TTS_ENGINE=vieneu`.
- Redeploying: push to `main` (`autoDeploy: true`), or use *Manual Deploy*. Rolling back: *Events* tab → previous deploy → **Rollback**.

---

## 3. Option B: Virtual Machine + Docker Compose + Caddy

Four containers: `postgres`, `api`, `web`, `caddy`. Only Caddy exposes external ports (80, 443): it routes `/api/*` to the API and everything else to Web on **the same domain** (no cross-origin CORS needed, no mixed-content issues with an HTTPS page calling an HTTP API).

### B.1 Provision VM and Open Ports

1. Oracle Cloud → **Compute → Instance**: Ubuntu 22.04/24.04, Ampere A1 (Always Free). Save your SSH key.
2. **VCN → Subnet → Security List → Ingress Rules**: allow TCP `80` and `443` from `0.0.0.0/0`. Do not expose ports `5432`, `8000`, or `3000`.
3. (Recommended) Point a domain (A record) to the VM's public IP: Caddy will automatically obtain an HTTPS certificate.

### B.2 Install Docker

```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER && newgrp docker
# Ubuntu on Oracle blocks ports via iptables:
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo netfilter-persistent save
```

### B.3 Clone Code and Configure

```bash
git clone https://github.com/24122039Kien/MoMo_Tech_Alune.git
cd MoMo_Tech_Alune

cp backend/.env.example backend/.env
nano backend/.env       # GEMINI_API_KEY_1, ADMIN_KEY (openssl rand -hex 24)

cp .env.example .env
nano .env               # POSTGRES_PASSWORD (openssl rand -base64 32), APP_DOMAIN, ALLOWED_ORIGINS
chmod 600 .env backend/.env
```

In the root `.env`:

```bash
POSTGRES_PASSWORD=<random string>
# With a domain name:
APP_DOMAIN=alune.example.com
ALLOWED_ORIGINS=https://alune.example.com
# Without a domain name (HTTP only):
# APP_DOMAIN=:80
# ALLOWED_ORIGINS=http://<public IP>
NEXT_PUBLIC_API_URL=
```

Compose automatically sets `APP_ENV=prod`, `ML_IMPL=real`, `DATABASE_URL` (pointing to the `postgres` container), `WORKERS=1`, and disables keepalive. These values override `backend/.env`. If `POSTGRES_PASSWORD` or `ALLOWED_ORIGINS` is missing, Compose fails fast and reports the missing variable name.

### B.4 Run

```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml ps           # 4 containers "running", api "healthy"
docker compose -f docker-compose.prod.yml logs -f api  # Ctrl+C to exit
```

### B.5 Update, Backup, and Rollback

```bash
# Update to latest main
git pull && docker compose -f docker-compose.prod.yml up -d --build

# Roll back to a previous commit
git checkout <commit> && docker compose -f docker-compose.prod.yml up -d --build

# Back up the database (demo session data)
docker compose -f docker-compose.prod.yml exec postgres pg_dump -U alune alune > backup.sql
```

---

## 4. Post-Deployment Verification

Replace `API` with your API URL (for Option B, this is the Web domain itself).

```bash
# 1. Alive, correct mode, correct demo date
curl -s $API/api/health
# {"ok":true,"version":"...","ml_impl":"real","demo_today":"2026-11-30"}

# 2. API docs hidden in prod (must return 404)
curl -s -o /dev/null -w "%{http_code}\n" $API/docs

# 3. Security headers present
curl -s -D - -o /dev/null $API/api/health | grep -iE "x-content-type-options|x-frame-options|strict-transport"

# 4. Full demo flow (session, wallet, chat with purchase plan, Scam Guard, transfer from message),
#    run from your local machine
cd backend && python scripts/smoke_test.py --url $API
```

`smoke_test.py` also fails if chat "succeeds" but replies with a template fallback: that means the LLM key is invalid, out of quota, or `DAILY_BUDGET_USD` has been exhausted. GitHub also has a manually triggered **Smoke test (deployed API)** workflow that performs the same check.

Then open the web app on **both mobile and desktop**:

- [ ] Log in as demo persona An (the demo password is displayed on the login screen)
- [ ] Overview displays balance and upcoming due bills
- [ ] Chat: `"Mua tai nghe 1,8 triệu trả góp được không?"` ("Can I buy 1.8M VND headphones on installments?") returns an answer with evidence chips
- [ ] Chat: `"Mua laptop 50 triệu được không?"` ("Can I buy a 50M VND laptop?") opens with a one-sentence conclusion and includes dated action steps
- [ ] Transfer from image: upload a screenshot with transfer details; fields are pre-filled and the transfer awaits confirmation (LLM key must have remaining quota for the `vision` role)
- [ ] Set a PIN in Profile, then confirm an action using the PIN
- [ ] Transfer following Chi's scam scenario is blocked at risk tier D
- [ ] Switch language to English and verify the UI updates accordingly
- [ ] Browser *Console* tab has no red errors and no `"Ngày demo lệch"` (demo date mismatch) warning

### Source Code Archive for Submission

After the final merge (before 18:00 on 03/12), on the exact deployed commit:

```bash
cd backend && python scripts/make_source_zip.py --ref origin/main
```

The script packages files via `git archive` (git-tracked files only, so `.env`, `kaggle.json`, raw data, `*.db`, and videos are excluded), then inspects the resulting zip archive: if it detects any forbidden path or API-key-like string, it deletes the archive and exits with an error. Output is saved to `submission/alune_source_<sha>.zip` (do not commit).

---

## 5. Pre-Submission Security Checklist

- [ ] `APP_ENV=prod`, `/docs` returns 404
- [ ] `ALLOWED_ORIGINS` matches the exact Web URL, no `*`
- [ ] `ADMIN_KEY` is a random string ≥ 24 characters (or left empty), never shared outside the team
- [ ] Random Postgres password (Option B); ports 5432, 8000, and 3000 are not exposed externally
- [ ] LLM keys exist only in platform environment variables or `backend/.env` on the server (`chmod 600`)
- [ ] `DAILY_BUDGET_USD` is set to a safe limit if billing is enabled on the API key
- [ ] `LANGSMITH_TRACING=false`
- [ ] `git status` on the deployment host shows no tracked `.env` files
- [ ] If a key was ever exposed (accidentally pasted or committed): revoke it on the provider's dashboard and generate a new one; removing it from git history is not enough

---

## 6. Common Issues

| Symptom | Cause | Fix |
|---|---|---|
| API fails to start, log shows `APP_ENV=prod cần ...` | Missing or unsafe configuration (Section 1.1) | Fix the specific variable reported in the log |
| Web shows "Failed to fetch", console logs CORS error | `ALLOWED_ORIGINS` does not match Web URL (trailing `/`, wrong `http`/`https`) | Update `ALLOWED_ORIGINS` on the API |
| Web still calls old API or `localhost:8000` | `NEXT_PUBLIC_API_URL` only takes effect at build time | Rebuild Web |
| Chat returns generic, template-like responses | Missing/invalid LLM key, exhausted quota, or daily budget reached | Check API logs for `llm_template ... skipped=`; add a key or raise `DAILY_BUDGET_USD` |
| Receipt scanner shows `"Chưa đọc được ảnh"` ("Could not read the image") | Same as above (`vision` role shares the same key) or total amount is unclear in the image | Same as above, or enter details manually |
| HTTP 429 `"Quá nhiều yêu cầu"` ("Too many requests") | Per-IP rate limit; behind a proxy without `FORWARDED_ALLOW_IPS`, all users share one IP | Set `FORWARDED_ALLOW_IPS`; increase `RATE_LIMIT_*` if needed |
| First load takes 30–50 seconds (Render) | Service is waking from sleep | Normal on the Free tier; see A.4 |
| `"Tháng này"` ("This month") is empty or numbers differ across screens | `DEMO_TODAY` and `NEXT_PUBLIC_DEMO_TODAY` do not match | Set the same date for both, then rebuild Web |

Every error shown to the user includes a code like `#a1b2c3d4`: search for that code in the API logs to inspect the full request.
