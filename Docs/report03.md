# REPORT 03 — Merging All Branches into `main` (30/11/2026)

> Author: Kiên (with Claude Code).
> Audience: Tu, Tài, and Mentor.
> Continuation of [report02.md](report02.md). As requested, this batch was **merged directly into `main`, without PRs**.

---

## Summary

| | |
|---|---|
| `main` before merge | `586187f` |
| `main` after merge | **`aaca695`**, pushed |
| Branches merged | 5 (+ 2 additional commits pushed by Tài during the merge) |
| New commits on `main` | 30 non-merge commits: Kiên 14, Tu 10, Tài 6 |
| Changes | 80 files, +13,136 / −1,618 lines (roughly half are 2 auto-generated contract files) |
| Conflicts | 10 hunks across 2 code files (`assistant.py`, `transfer/page.tsx`) + 2 auto-generated contract files; all resolved |
| Verification | Backend **460/460 tests passed**, ruff clean, contracts in sync; web ESLint, `tsc`, `next build` passed; no leaked secrets |
| Remaining unmerged branches | **None** |

---

## 1. What Was Merged

Merge order followed branch dependencies: Tu's 3 branches were stacked sequentially on top of Kiên's branch, so Kiên's branch had to go in first.

```
main ── session-chat-actions (Kiên) ── action-pin (Tu) ── voice-transfer (Tu) ── voice-records (Tu)
   └── frontend-ui (Tài)
```

| Order | Branch | Owner | Main Features |
|---|---|---|---|
| 1 | `feat/kien/session-chat-actions` | Kiên | Per-persona sessions (Bearer token), DB (SQLAlchemy + Alembic), session-scoped wallet overlay, `/api/chat` with 6 exits and 2 self-correction retries, tiers A–D + `/api/actions`, parsing abbreviated and spelled-out currency amounts. Details: [report02.md](report02.md) |
| 2 | `feat/tu/action-pin` | Tu | **Demo PIN** for confirming tiers B and C; transfer page confirms on the server via a PIN keypad |
| 3 | `feat/tu/voice-transfer` | Tu | **Voice-based transfers**: parses voice commands into a draft, prompts again if the amount is incomplete, reads back for confirmation (VieNeu-TTS, with browser speech fallback) |
| 4 | `feat/tu/voice-records` | Tu | **Voice expense logging**, answers financial questions, persists records on the server; separates the chat rate-limit counter and includes CORS headers on 429 responses |
| 5 | `feat/tai/frontend-ui` | Tài | Connected installment payments, piggy bank deposits, and profile PIN to `/api/actions`; Subscription Tracker; fixed plan and budget display; hid `tools_called` and latency lines in chat |

Prior to this batch, `main` already contained commits Tài merged directly on 29/11: receipt scanning with Gemini Vision, reminders, budgets, CSV/PDF export, and the notification bell.

---

## 2. Conflicts and Resolution

| Branch | File | Issue | Resolution |
|---|---|---|---|
| session-chat-actions | `backend/alune/routers/assistant.py` | On `main`, Tài had updated the old router (`X-User-Id` header) and added **receipt scanning** (`/api/receipt/scan`) to the same file | Kept the entire receipt scanning feature. Switched chat, plan, credit, credit/readiness, and scam endpoints to **session** auth. Kept Tài's fix: Scam Guard **only scans the message content**, not the recipient name (which previously caused false positives) |
| | | `/api/receipt/scan` did not require login, yet every call incurs Gemini API cost | Added session requirement. The web app calls it via `apiPost`, so it automatically sends the token |
| | `web/lib/types.gen.ts` | Regenerated on both sides | Regenerated from the backend after merging |
| action-pin | `assistant.py` | Different line breaks | Took Tu's version (properly formatted line wraps) while keeping all imports for receipt scanning |
| | `web/app/(app)/transfer/page.tsx` | **Tài** computed tiers A–D in the browser; **Tu** delegated tier classification to the server via `/api/actions`, but scanned the string `"chuyển vào STK …"` ("transfer to account number …"), which matched a scam rule and triggered a false positive on every transfer | Adopted Tu's **server-side tiering** flow (per `decisions_2811` section 2.2: the backend determines tiers, never trust the frontend) + Tài's **message-content-only** scam scanning |
| voice-transfer | `assistant.py`, `transfer/page.tsx` | Tu had also fixed the same false-positive bug; the two sides differed only in comments and docstrings | Took Tu's docstrings, kept existing comments |
| voice-records | `transfer/page.tsx` | Tu passed `user_id` into the scam check | Took Tu's version |
| frontend-ui | (none) | | Clean merge, including 2 extra commits Tài pushed at 17:57 and 18:07 |

**General principle:** when both sides touched the same behavior, choose the version aligned with the finalized specs (`decisions_2811.md`, `flows.md`). Keep whoever's bug fix is valid, even if the surrounding code comes from the other side. `openapi.json` and `types.gen.ts` are always regenerated from the backend, never edited by hand.

---

## 3. Post-Merge Verification

| Check | Result |
|---|---|
| Install backend dependencies from `requirements-lock.txt` | Complete, no conflicts |
| `ruff check`, `ruff format --check` | Clean (123 files) |
| Full backend `pytest` suite | **460 passed** |
| Regenerate `openapi.json` / `types.gen.ts` | Matches committed files with no diff |
| Web: ESLint, `tsc --noEmit`, `next build` | All passed |
| Secret scan on diff | No `.env`, `kaggle.json`, `.db`, or API-key-like strings |

**Additional fix:** prior to this batch, `assistant.py` on `main` had **4 ruff errors** (lines too long), leaving the CI lint job red on `main`. The merged result is clean.

---

## 4. What the Team Needs to Know

1. **PRs and reviews were skipped for this batch.** `main` was updated without review approvals, and the `pre-push` hook was bypassed for this push as requested. We should spend 30 minutes at tonight's sync so everyone can skim the conflict resolutions in section 2 relevant to their work.
2. **All web API calls now go through sessions.** `web/lib/api.ts` automatically fetches a token per persona, attaches `Authorization: Bearer`, and refreshes the token on 401. When writing new API calls, use `apiGet`/`apiPost` rather than calling `fetch` directly.
3. **`/api/receipt/scan` now requires a session.** Any screen calling it with a raw `fetch` will receive a 401.
4. **Transfer page: tiers A–D are decided by the server.** The frontend only displays the tier returned in `pending_action` and does not recalculate it.
5. The persona seed data has no prior transfers to friends, so the first transfer is always tier C (see `report02` section 6).

---

## 5. Next Steps (per `decisions_2811.md`)

| Deadline | Task | Owner |
|---|---|---|
| **22:00 30/11** | **Feature freeze** | Whole team |
| **Evening 30/11** | **Live URL** (AWS Free plan, falling back to Render Starter if short on time); **not deployed yet** | Kiên, need 1 person to register AWS |
| 01/12 | Run E2E 14.12 from `flows.md` on the live URL; test real API keys for each provider (GW-10) | Kiên, Tu |
| 01/12 | Run live evals, calibrate judge | Tu |
| 02/12 | Technical README, AI tool disclosure; slides, video, guide | Kiên, Tài |

## Appendix: AI Tools Used
- **Claude Code** (Anthropic): assisted with branch merging, conflict resolution, running verification checks, and writing this report. Kiên is responsible for the merge outcome.
