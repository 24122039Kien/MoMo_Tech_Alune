# Tú's Notes, 02/12/2026: Discussed and Pending Items

This is a checklist so nothing gets forgotten. Items already in [backlog.md](backlog.md) (B1–B9) are referenced by ID only. Each item notes **why** and **who it touches**.
Deadline: submission at 23:59:59 on 03/12; no merges or deploys from 18:00 on 03/12 (competition rule 31.4).

## A. In Progress, Need to Finalize Immediately

| # | Task | Status |
|---|---|---|
| A1 | Push and open PR for branch `feat/tu/category-model` (2 commits, tests pass) | Committed, not yet pushed |
| A2 | Fix "mua laptop 50 triệu" ("buy a 50M VND laptop") chat flow: remove the "Ghi nhanh vào sổ giao dịch −50 triệu" ("Quick-log to transaction ledger −50M") card (the user hasn't bought it yet, so logging it is wrong), remove "Mức A" ("Tier A") and "Bậc T1 · 642 điểm" ("Rank T1 · 642 points") from the regular UI (keep them under "Chi tiết kỹ thuật" / "Technical details"), replace the 4-option table with **one timeline-based plan**, move other options behind a "Xem phương án khác" ("View other options") button; remove confusing strings like "1563% thu nhập min" ("1563% of min income") | Not started. Web is Tài's, response composer is Kiên's: notify both |
| A3 | Update `ARCHITECTURE.md`: debt D21 is done, add session locking (`lock_session`), describe the `ml/category` module, update the `main @` marker | Not started; best done after Kiên's refactor PR merges into `main` |
| A4 | Notify Kiên: PR 16 modified `actions.py`, `sessions.py`, `records.py`, `pin.py`; `reset_session` does **not** have a lock yet | Not notified yet |
| A5 | Notify Kiên: branch `refactor/kien/tech-debt` is too large (70 files, +3,872/-1,524) and mixes in Tài's deploy commits; should be split into separate PRs. Need to test a real chat turn after deploy since `gateway.chat` was extracted | Not notified yet |

## B. AI Queue Across 4 Tiers (Classify, Explain, Forecast, Act)

| # | Task | Notes |
|---|---|---|
| B-1 | **End-of-month forecast**: current spending pace, with a range like "7 out of 10 chance of landing between X and Y". Use statistics, not a heavy model | Persona data is synthetic, so a learned model wouldn't prove anything |
| B-2 | **Anomalous spending**: median and MAD per category, phrased like "2.3× what you usually spend" | Easy to explain to students |
| B-3 | **Analytics charts**: backend returns pre-built data (spend by category, cumulative spend curve vs. forecast, anomalies); rendering is Tài's part | Related to B4 in backlog.md |
| B-4 | **Plain-language probability explanations** for students (no statistical jargon) | Draft phrasing templates and test wording |
| B-5 | **Piggy banks and planned funds**: "save 3M before 30/1" → how much to set aside per week, probability of reaching it; creating a piggy bank uses A–D confirmation | Backlog B5. Haven't checked whether "Quỹ nhóm" ("Group fund") code exists yet |
| B-6 | **Transfer from an image or message** (Cake-style: auto-fill 4 fields, user confirms) using LLM vision via gateway, wired into Scam Guard | Strongest highlight, can connect with voice |
| B-7 | **Proactive weekly summary** (Monarch-style), subscription price-hike alerts (Rocket Money-style) | No new model needed |
| B-8 | **Tone modes** (Cleo-style, Hype/Roast) are prompt-only; must re-run eval to ensure the verifier isn't affected | Cheapest to build |
| B-9 | **Location-based advice** (e.g., cheaper laundromat nearby) | **No price data source**: OpenStreetMap only provides shop locations. Only build "nearest shop" with user-entered prices or a sample price table clearly labeled as sample. Location requires user permission and must not be stored |
| B-10 | **Voice transfer to 2 people at once**, confirming each recipient separately via fingerprint (simulated) | Each recipient is a separate action. **Must check limits against the total** of the spoken turn; otherwise splitting into 1.9M + 1.9M bypasses the 2M limit. New recipients (tier C) still require a reason and countdown. Web fingerprint is simulated only; the server still requires a PIN entered once per session |

## C. Data and Architecture

| # | Task | Notes |
|---|---|---|
| C1 | **Move persona transactions into the database** (migration `0004`: persona-linked tables for transactions, bills, piggy banks, populated from the seeded generator; `WalletView` reads from DB; session overlay unchanged) | Currently persona history is **generated in memory** from seeded code; `personas.json` is just an export. User actions are already in the DB (`session_events`, `actions`, `sessions`, `conversations`). Touches Kiên's `wallet.py` |
| C2 | Custom accounts created on the web live only in `localStorage`; piggy banks, installments, and subscriptions stay in the browser so chat doesn't know about them (debt D7) | Large effort, only do if time permits |
| C3 | **Prepare for MoMo API integration**: see section D | Post-competition |
| C4 | Record ML artifact hashes and notebook commits in `KAGGLE_RUNS.md`, add hash-verification test (debt D12). Category model already follows this pattern | Credit model does not yet |

## D. Future MoMo API Integration: Not Ready Yet

- Current code is **hard-wired to synthetic personas**: `wallet.py` calls `personas.by_user_id`, routers and `sessions.py` call `by_persona_id`; money actions write to `session_events` and do not call any payment service.
- Already decoupled from the data source: category classification model (takes text, returns category), tier A–D policy, verifier, Scam Guard.
- Needed once the API is available: define an interface (`WalletSource`: transactions, balance, bills, piggy banks, send transfer order) with two implementations (synthetic persona and real MoMo) selected via config; map MoMo categories to Alune's 9 categories; retrain and re-evaluate the category model on real transaction notes; the credit model is currently trained on Taiwan data so it will need features from MoMo data; real confirmation must use MoMo's mechanism instead of the demo PIN.
- Estimate: ~200 lines for the interface and mapping. Only worth doing after the competition; for judges, it is enough to state that the architecture is layered.

## E. Category Classification Model: Next Steps

- **Manual labeling by real humans**: each team member writes ~50 spending notes **without looking at the training data** and labels them independently. Currently both training and eval data are AI-generated, so 89% is only an upper bound; on sentences quite different from the training data it drops to 72%.
- Inter-annotator agreement across two labeling passes is currently 300/300 (kappa 1.0): suspicious, not yet verified.
- Known weaknesses: brand-name-only entries (75%: Katinat, Mixue, Circle K, EVN); "hùn tiền" ("chip in / split money") and "tiền tip" ("tip") are ambiguous between transfers and shopping.
- Re-run `python scripts/train_category.py` then `python scripts/eval_category.py --report ...` after every data change; tests will fail if you forget to retrain.
- Currently wired only into **voice expense logging**. Not yet connected elsewhere (transaction search, manual web entry).

## F. Older Unanswered Items, Don't Forget

- Update Tài's `render.yaml` for the Render Starter plan ($7/month). Kiên added a Render Blueprint in the refactor branch: needs review.
- README still says "baseline"; `submission/` is still empty (guide, slides, video, zip archive).
- Deploy and run the smoke test (`scripts/smoke_test.py`).
- Re-validate the judge rubric (backlog B8).
- Notify Tài: PR 14 was merged without review. Notify Kiên: one direct merge into `main`.
- Receipt scanning returns hardcoded numbers (backlog B7): Kiên's refactor branch routed it through the gateway (D5); need to re-verify that unreadable images return a real error.
- Personal files **do not commit**: the `learning/` line in `.gitignore`, `plan_and_report/chi_phi_deploy.xlsx`, `plan_and_report/hoc_tu_do_an_khac.md`, and eval reports in `backend/eval/reports/`.
