# web: Alune Frontend

Next.js (App Router) + TypeScript + Tailwind CSS. Owner: Tài.

## Running Locally

Requires Node.js 24 LTS.

```bash
npm ci
cp .env.example .env.local   # NEXT_PUBLIC_API_URL trỏ tới backend
npm run dev                  # http://localhost:3000
```

## Common Commands

| Command | Purpose |
|---|---|
| `npm run lint` | ESLint |
| `npm run typecheck` | Type check (`tsc --noEmit`) |
| `npm run build` | Production build |
| `npm run gen:types` | Generate `lib/types.gen.ts` from `lib/openapi.json` |

When the backend changes `schemas.py`, run in order:
1. `python scripts/export_openapi.py` in `backend/`
2. `npm run gen:types` in `web/`
3. Commit both `openapi.json` and `types.gen.ts`

Note: Next.js 16 has several breaking changes compared to older versions. Read `AGENTS.md` and the docs in `node_modules/next/dist/docs/` before writing code.
