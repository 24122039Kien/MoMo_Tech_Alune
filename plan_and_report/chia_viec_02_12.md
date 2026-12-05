# Task Split 02/12 → 03/12 (3 people, parallel)

Hard deadline: **18:00 on 03/12 — no merges, no deploys** (competition rule 31.4); final submission at 23:59:59 on 03/12. Goal: all PRs merged into `main` between **the evening of 02/12 and the morning of 03/12**, leaving the afternoon of 03/12 solely for testing, deploying, recording the demo video, and submitting.
`feat/` branches are still used despite the freeze window in `git-conventions.md` (the whole team agreed to waive it, except for the 18:00 03/12 cutoff).
Full list of discussed items: [ghi_chu_tu_02_12.md](ghi_chu_tu_02_12.md). Older items: [backlog.md](backlog.md).

## 1. Ground Rules to Avoid Stepping on Each Other's Toes

1. **Split by file, not by feature.** Each file below has one owner; if someone else needs to edit it, message the owner first.

   | File | Owner |
   |---|---|
   | `web/app/(app)/chat/page.tsx` and web pages | Tài |
   | `llm/composer`, prompts, `llm/providers/gateway.py`, `receipts.py` | Kiên |
   | `policy.py`, `actions.py`, `sessions.py`, `records.py`, `pin.py` | Tú (edited in PR 16) |
   | `ml/**`, new `insights/` module, `voice_records.py` | Tú |
   | `wallet.py`, `models.py`, migrations | Nobody touches these unless doing C1 (see Section 5) |

2. **`schemas.py`, `web/lib/openapi.json`, and `web/lib/types.gen.ts` are merge hotspots.** Merge **one PR at a time**. Whoever merges next: run `git merge origin/main`, run `python scripts/export_openapi.py` then `npm run gen:types`, and commit the two generated files.
3. Keep each PR under 400 lines (generated files and data files excluded). Branch format `<type>/<member>/<feature>`, commit message `type(scope): description`, no AI co-author lines.
4. Before opening a PR: `ruff check . && ruff format --check . && pytest -q` (backend), `npm run lint && npm run typecheck && npm test` (web).
5. Notify the team chat when opening a PR and when merging. Do not merge someone else's PR without their approval.

## 2. Individual Tasks (in order)

### Tú (ML, data, money policy)
| # | Task | Notes |
|---|---|---|
| T1 | Push and open PR `feat/tu/category-model` | Already committed, tests passing. Needs Kiên or Tài to review |
| T2 | **Finalize the `insights` schema** (month-end forecast, anomalous spending, explanation text) and give Tài a **sample JSON file** | Within the first 30 minutes; Tài needs it to build the charts |
| T3 | **Multi-recipient voice transfers** (2–5 recipients): one action per recipient, **no policy changes**, identical to sending individually | **Backend done**, PR #22 (removed the "per-turn total" rule: it made a single-sentence transfer stricter than two separate transfers). UI still remaining (W3) |
| T4 | `insights/` module: month-end forecast, anomalous spending, plain-language explanations (tiers 2 and 3) | Statistical approach, with edge-case tests |
| T5 | Manually label 50 utterances for the category model (whole team, Section 4) | |
| T6 | Update `ARCHITECTURE.md` after Kiên's refactor PR lands in `main` | D21 is done; add session lock and `ml/category` |

### Kiên (backend, LLM, deploy)
| # | Task | Notes |
|---|---|---|
| K1 | **Fix the plan for the query `"mua laptop 50 triệu"` ("buy a 50M VND laptop")** in the response composer: one clear conclusion, a 3-step plan with timelines, alternative options tucked behind `"Xem phương án khác"` ("View other options"). Remove strings like `"1563% thu nhập min"` ("1563% of min income"). Do not return a `"ghi sổ giao dịch"` ("record transaction") block for an item not yet purchased | Align on response format with Tài (Section 3) |
| K2 | **Transfer from image or message** (Cake-style): LLM vision via gateway extracts bank, account number, amount, and note; creates a pending action awaiting confirmation; goes through Scam Guard and tiers A–D like every other action | Never auto-transfer |
| K3 | Split refactor PR `refactor/kien/tech-debt` into 3 parts (backend, web, deploy) | Currently 70 files, +3,872/-1,524 lines |
| K4 | Deploy and smoke test; verify a real chat turn after splitting `gateway.chat` | Prod config now rejects weak settings; check environment variables on Render |

### Tài (web)
| # | Task | Notes |
|---|---|---|
| W1 | **Clean up chat UI**: remove `"(Mức A)"` ("Tier A") and `"Bậc T1 · 642 điểm"` ("Tier T1 · 642 points") from the default view (move into an expandable `"Chi tiết kỹ thuật"` / "Technical details" section), hide the transaction-recording card when the user is only asking about a purchase, and add a `"Xem phương án khác"` ("View other options") button | Pure UI work, start immediately |
| W2 | **Analytics charts page**: spending by category, cumulative spending curve vs. forecast, anomalous transactions | Build against Tú's sample JSON (T2) |
| W3 | UI for **transfer image upload** (K2) and **two-recipient confirmation screen** with simulated fingerprint (T3) | Waiting on API contracts from Kiên and Tú |
| W4 | Add web tests for new features (`npm test` is already in CI) | |

## 3. Contracts to Align On First (first 15–30 minutes)

- **Plan (K1 ↔ W1):** Kiên returns `plan` containing: `summary_vi` (one-sentence conclusion), `steps[]` (each step: `text_vi`, `when`), `alternatives[]` (each option: name, one-sentence description, `affordable`). Tài only renders it and does not compute numbers on the client.
- **Insights (T2 ↔ W2):** Tú finalizes and places a sample JSON file in `web/tests/fixtures/` or shares it in the team chat; every estimate includes a `"7 trên 10 khả năng"` ("7 out of 10 chance") range.
- **Multi-recipient transfer (T3 ↔ W3), finalized, in PR #22:**
  1. `POST /api/voice/parse-many` `{text}` returns `VoiceBatchDraft`: `transfers[]` (each item is a `VoiceDraft` just like `/voice/parse`: `amount`, `recipient_name`, `recipient_account`, `note`, `known_contact`, `missing`, etc.), `total` (null if any item is missing an amount), `issue_vi` (present when nothing is filled: user declined, more than 5 recipients, or not understood), `readback_vi`, `spoken_vi`. For a single recipient, `transfers` has exactly one item.
  2. After the user reviews, the web app calls `POST /api/actions/batch` `{transfers: [ActionRequest, ...]}` (2–5 items, all `transfer`). Returns `PendingAction[]`, each with `params.batch_id`. All-or-nothing: if one item fails validation, none are created. Common errors: `insufficient_balance` (sum exceeds balance), `missing_recipient`, `not_a_transfer` (all 422).
  3. Each recipient is confirmed individually via `POST /api/actions/{id}/confirm`, just like a single transfer: each tier requires its own verification (B: PIN; C: PIN, reason, countdown, code). **Each recipient is a separate transaction**: if the second fails, the first still succeeds and the second deducts nothing; the web UI displays per-recipient results.
  4. "Fingerprint" is a simulated UI step; the server cannot verify it and still requires a PIN on every confirm call. Proposal: prompt for the PIN once for the whole batch, keep it in page memory during confirmation, clear it immediately afterward, and never store it in `localStorage`.
  5. No time-window aggregation rule yet: splitting across two sentences or combining into one evaluates each transfer identically.
- **Transfer from image (K2 ↔ W3):** a single endpoint accepting an image or text, returning a pending `ActionResponse` awaiting confirmation, along with the AI-extracted fields and per-field confidence scores so the web UI can let the user edit them.

## 4. Team-Wide Tasks

- **Manual labeling for the category model**: each person writes 50 expense notes in their own natural style (without looking at `backend/data/category/`), labels them across the 9 categories, and sends them to Tú. ~15 minutes per person.
- Review each other's PRs before merging (unless out of time).
- **Afternoon of 03/12 before 18:00:** deploy, smoke test, record demo video, submit. The README still says "baseline" and `submission/` is still empty: these need owners — proposed split: Tú writes the README, Tài records the video, Kiên handles deployment and the submission archive.

## 5. Tasks to Cut If Short on Time

| Task | Decision |
|---|---|
| Move persona transactions into the database (C1) | Only if **Kiên** has spare time, done separately and last; while in progress nobody touches `wallet.py`. If not finished in time, document as future work |
| Location-based laundromat finder, MoMo API integration, self-created accounts in database | Cut from the competition (reasons in notes) |
| Weekly summary, Cleo-style tone, goal-backed piggy bank | Do last, after K1 and T4 are complete |

## 6. Suggested Merge Order

1. T1 (model, low conflict) and this docs PR.
2. W1 (chat cleanup, web only).
3. K3 (split refactor PRs), one part at a time.
4. K1, then T3 and K2 (all touch `schemas.py`: merge one by one).
5. T4 and W2.
6. From 12:00 on 03/12: bug fixes only; after 18:00 do not touch `main`.
