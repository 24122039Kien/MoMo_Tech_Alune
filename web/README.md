# web: Frontend Alune

Next.js (App Router) + TypeScript + Tailwind CSS. Owner: Tài.

## Chạy local

Cần Node.js 24 LTS.

```bash
npm ci
cp .env.example .env.local   # NEXT_PUBLIC_API_URL trỏ tới backend
npm run dev                  # http://localhost:3000
```

## Lệnh hay dùng

| Lệnh | Việc |
|---|---|
| `npm run lint` | ESLint |
| `npm run typecheck` | Kiểm tra type (tsc --noEmit) |
| `npm run build` | Build production |
| `npm run gen:types` | Sinh `lib/types.gen.ts` từ `lib/openapi.json` |

Khi backend đổi `schemas.py`, chạy theo thứ tự:
1. `python scripts/export_openapi.py` trong `backend/`
2. `npm run gen:types` trong `web/`
3. Commit cả `openapi.json` và `types.gen.ts`

Lưu ý: Next.js 16 có nhiều thay đổi so với bản cũ. Đọc `AGENTS.md` và tài liệu trong `node_modules/next/dist/docs/` trước khi viết code.
