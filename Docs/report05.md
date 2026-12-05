# Report 05: Full Web App End-to-End Test After Merge (30/11)

> Author: Kiên · Date: 30/11/2026 · Screenshots: [Docs/report05/](report05/)
>
> Purpose: Document **what features the web app currently has and how each feature works**, along with screenshots from the live app and bugs found before deployment.

## 1. Work Completed in This Pass

| Step | Result |
|---|---|
| Push `main` | 4 pre-deploy review commits (rate limiting behind proxy, hiding `/docs` in prod, properly formatted 404/405 errors, hashed demo passwords) have been pushed to `origin/main`. |
| Merge `feat/tai/frontend-ui` | Includes 3 new commits from Tài: `16b5a3d` (merge LangGraph into branch), `8f370f0` (multiple chat sessions), `23812d1` (balance notifications, chat session drawer, option ranking, credit tier criteria). |
| Conflict | 1 conflict in `backend/alune/llm/graph/build.py`. Both sides wrote the same condition with different line breaks. Kept the `ruff format` version; logic unchanged. |
| Verification | Backend: `ruff check` and `ruff format --check` clean, **488 tests passing**. Web: `lint`, `typecheck`, `build` passing. The `openapi.json` contract still matches `schemas.py`. |
| End-to-end test | Ran 12 automated scenarios on the live app and captured **40 screenshots**. Zero JavaScript errors on any page. |

## 2. Test Setup

- **Backend**: `uvicorn` with `ML_IMPL=real` (Tu's real model and persona data), using a freshly created SQLite database, `APP_ENV=dev`.
- **Web**: `next start` from the production build.
- **Browser**: Microsoft Edge driven by Playwright, mobile viewport 430 × 900. Each scenario opens a clean browser session and logs in from scratch. The script lives outside the repo since it is only used for capturing report screenshots.
- **LLM**: The test machine **has no API key**, so chat responses took the fallback path:
  - rule-based router;
  - template-generated responses (labeled "Quick answer from data").

  All numbers and decisions are still computed by code, exactly as when an LLM is present. When deployed with a key, the phrasing will be more natural, while figures and action cards remain unchanged.

## 3. Feature Map

| Screen | Route | Key Features | Data Source | Status |
|---|---|---|---|---|
| Login | `/` | 3 demo accounts, forgot password | Browser (hashed passwords) | ✅ |
| Overview (Wallet) | `/wallet` | Balance, recommended daily spend, income/expense, upcoming bills | `/api/wallet`, `/api/transactions` | ✅ |
| AI Chat | `/chat` | Installment purchase advice, credit tier, scam message check, multiple chat sessions | `/api/chat` (LangGraph) | ✅ |
| Action Confirmation | in Chat, Transfer, Goal | Levels A–D, PIN, confirmation code, scam blocking | `/api/actions`, `/api/session/pin` | ✅ |
| Safe Transfer | `/transfer` | Type or speak a command to fill the form, server assigns risk level | `/api/voice/parse`, `/api/actions` | ✅ |
| Credit Readiness | `/credit` | Score, tiers T0–T2, contributing factors, upgrade roadmap | `/api/credit/readiness` | ⚠️ score threshold caption (Section 5) |
| Budget & Safety | `/plan` | Purchase plan, budget optimizer, Scam Guard | `/api/plan`, `/api/scam/check` | ⚠️ 2 bugs (Section 5) |
| Goals & Piggy Bank | `/goal` | Create piggy bank, deposit, undo, reminder schedule | `/api/actions` + browser overlay | ✅ |
| Transaction History | `/transactions` | Filter, search, voice-to-record, receipt scanning | `/api/transactions`, `/api/voice/record`, `/api/receipt/scan` | ✅ |
| Analytics | `/analytics` | Financial health score, charts, end-of-month forecast, unusual expenses, CSV/PDF export | Computed on frontend from transactions | ✅ |
| Subscriptions | `/subscriptions` | Detect recurring charges, manage subscriptions | Computed on frontend + overlay | ✅ |
| Profile | `/profile` | Financial profile, set/change PIN, reset data, log out | Browser + `/api/session/pin` | ✅ |
| More | `/more` | Menu to remaining screens | — | ✅ |
| Onboarding | `/onboarding` | Basic profile questions | Browser | ✅ |
| Piggy Bank, How Alune Works | `/piggy`, `/about` | "Under development" placeholder pages. No buttons link to them; the Piggy Bank button on Wallet already points to `/goal`. | — | ⏸️ |

Only 3 sample personas exist: **An** (tier T1), **Bình** (tier T0), and **Chi** (scam scenario). Creating new accounts is disabled (`ALLOW_SIGN_UP=false`), because the backend only has data for these 3 personas.

## 4. Feature-by-Feature Details

### 4.1 Login

<table><tr>
<td><img src="report05/01_login.png" width="240"></td>
<td><img src="report05/02_login_wrong_password.png" width="240"></td>
<td><img src="report05/03_forgot_password.png" width="240"></td>
</tr><tr><td>Login screen</td><td>Wrong password</td><td>Forgot password</td></tr></table>

- Tap An, Bình, or Chi to prefill the account. Default password is `123456`; if the password has been changed, the password field is left blank.
- Passwords are stored in the browser as salted PBKDF2 hashes, never in plaintext. A reminder notes "do not use a real password".
- After logging in, the web app calls `POST /api/session` to obtain a Bearer token (2-hour TTL). All subsequent API calls require this token.

### 4.2 Overview (Wallet)

<table><tr>
<td><img src="report05/04_wallet.png" width="240"></td>
<td><img src="report05/05_wallet_hidden.png" width="240"></td>
<td><img src="report05/90_wallet_chi.png" width="240"></td>
</tr><tr><td>An's wallet</td><td>Hidden balance</td><td>Chi's wallet: near-budget-limit warning</td></tr></table>

- **Recommended daily spend** = (balance − upcoming bills) ÷ days remaining until next income. The formula is displayed right below the figure.
- Monthly income and expenses include a mini chart. The budget bar changes color and displays a warning when usage exceeds 90%, as seen in Chi's wallet.
- Upcoming bills have a "Pay now" button; quick shortcuts lead to Transfer, Subscriptions, Piggy Bank, and Scam Scan.

### 4.3 AI Chat (LangGraph)

<table><tr>
<td><img src="report05/10_chat_empty.png" width="240"></td>
<td><img src="report05/11_chat_purchase.png" width="240"></td>
<td><img src="report05/12_chat_scam.png" width="240"></td>
</tr><tr><td>Suggested prompts</td><td>"Mua tai nghe 1,8 triệu trả góp được không?" ("Can I buy 1.8M headphones on installments?")</td><td>Pasting a scam message</td></tr>
<tr>
<td><img src="report05/13_chat_credit.png" width="240"></td>
<td><img src="report05/15_chat_need_price.png" width="240"></td>
<td><img src="report05/14_chat_forbidden.png" width="240"></td>
</tr><tr><td>"Sao mình chưa được lên bậc?" ("Why haven't I upgraded tiers yet?")</td><td>"mua laptop dc ko" ("can I buy a laptop", missing price)</td><td>Out-of-scope question (stocks)</td></tr></table>

Every message flows through the backend LangGraph graph:

1. **Router** identifies intent and decides which agents to invoke. Rules in code cannot be overridden by the LLM:
   - amounts are parsed in code from the message (understands `"1,8 triệu"` (1.8 million), `"1tr8"` (1.8M), and unaccented Vietnamese);
   - messages with scam indicators are always routed to the scam agent.
2. **Parallel sub-agents**:
   - *credit* computes score and tier;
   - *plan* compares purchase options;
   - *scam* scans the message.
3. **Composer** writes the response.
4. **Verifier** checks that every number matches evidence. **Judge** scores against a rubric and allows up to 2 revisions.
5. There are 6 exit paths: answer, revised, partial answer, clarification question, template, human handoff.

Results visible in the screenshots:

- **Purchase inquiry**: the bot replies eligible and recommends "3-installment plan: 600,000 VND/month, equal to 19% of lowest monthly income", accompanied by:
  - Tier T1 · 554 points card;
  - comparison of 4 options;
  - roadmap to T2;
  - "View 12 pieces of data evidence" button.
- **Scam message**: "Transaction blocked, Level D, HIGH risk (90%)" card, highlighting each suspicious phrase with explanations, and no button allowing the transfer to proceed.
- **Credit tier inquiry**: invokes only the credit agent, so no purchase option card is shown.
- **Missing price** (`"mua laptop dc ko"` — "can I buy a laptop"): the bot does not guess the price and instead asks back "About how much does that item cost?".
- **Out-of-scope** (investments, loan sources, passwords/OTPs): always returns the same safe refusal without calling any agent.
- Each response has Listen (read aloud), Copy, and suggested follow-up questions. The input bar includes a microphone button.

<table><tr>
<td><img src="report05/16_chat_sessions.png" width="240"></td>
</tr><tr><td>Chat session list</td></tr></table>

- **Multiple chat sessions** (newly added by Tài): the "New" button creates a new session. The "Sessions (n)" button opens a list to switch, rename, or delete sessions. The list is stored in the browser; each session sends a `conversation_id` so the backend retains context.

### 4.4 Level A–D Action Confirmation

The AI never executes money-related actions on its own. Every action button creates a pending request (`POST /api/actions`), and **the server assigns the risk level** according to `policy.yaml`:

| Level | When | What the User Must Do | Screenshot |
|---|---|---|---|
| A | Create piggy bank, deposit to piggy bank, record expense | Tap and done, with an undo button for a few seconds | 4.7 |
| B | Apply for installment plan | Review summary card, then enter 6-digit PIN | below |
| C | Transfer money to a first-time recipient | Enter reason, retype 6-digit code, wait 8 seconds, then enter PIN | 4.5 |
| D | Scam indicators detected | Blocked, no continue button | 4.3, 4.5 |

<table><tr>
<td><img src="report05/40_profile_pin_set.png" width="240"></td>
<td><img src="report05/17_action_b_card.png" width="240"></td>
<td><img src="report05/18_action_b_wrong_pin.png" width="240"></td>
<td><img src="report05/19_action_b_done.png" width="240"></td>
</tr><tr><td>Set PIN in Profile</td><td>Level B confirmation card</td><td>Wrong PIN: "4 attempts remaining"</td><td>Correct PIN: recorded</td></tr></table>

- PINs are set per session and stored on the server as scrypt hashes. 5 failed attempts trigger a lockout.
- Each request has a 5-minute TTL and can only be confirmed once (idempotent).
- Backend logs from the test run recorded the exact expected sequence: wrong PIN returned `422`, correct PIN returned `200`.

### 4.5 Safe Transfer

<table><tr>
<td><img src="report05/51_transfer_command.png" width="240"></td>
<td><img src="report05/52_transfer_review.png" width="240"></td>
<td><img src="report05/53_transfer_done.png" width="240"></td>
<td><img src="report05/54_transfer_level_d.png" width="240"></td>
</tr><tr><td>Type a command to fill the form</td><td>Level C: new recipient</td><td>Transferred (simulated)</td><td>Level D: Chi's scam scenario</td></tr></table>

- Typing or speaking `"Chuyển cho Khoa 150 nghìn tiền sách"` ("Transfer 150k to Khoa for books") automatically looks up Khoa in the demo contacts and populates the form. Voice **only fills the form** and never transfers money automatically.
- "Check & Transfer" submits the request to the server for risk-level assignment:
  - Transferring to Khoa is **Level C**, reason: "first time transferring to this recipient".
  - The `"Cty Vay Nhanh 247 / phí hồ sơ giải ngân"` ("Fast Loan 247 Co. / disbursement processing fee") scenario is **Level D**: blocked, listing the reasons (account number previously appeared in scam reports, content has clear scam indicators) and the suspicious phrases.
- After the transfer: balance decreases by 150,000 VND, displaying the notification "Balance change −150,000 VND".

### 4.6 Credit Readiness

<table><tr>
<td><img src="report05/20_credit.png" width="240"></td>
<td><img src="report05/21_credit_factor.png" width="240"></td>
<td><img src="report05/22_credit_binh.png" width="240"></td>
</tr><tr><td>An: T1, 554 points</td><td>Expanded factor details</td><td>Bình: T0, 538 points, 3 factors to improve</td></tr></table>

- Score and on-time repayment probability come from Tu's model (trained on Taiwan bill-repayment data, plus a scorecard).
- **Tier is decided by code**: the user must pass all eligibility gates (steady income, no late payments, spending within income) and have late-payment probability below the threshold (`ml/scoring/credit.py`).
- Each contributing factor clearly indicates "Strength" or "Needs improvement" and links to transaction history as evidence.
- The upgrade roadmap lists concrete actions. For example, for Bình: "Keep spending below income for the next 1 month", estimated ~4 weeks.

### 4.7 Budget & Safety, Goals & Piggy Bank

<table><tr>
<td><img src="report05/30_plan_purchase.png" width="240"></td>
<td><img src="report05/31_plan_budget.png" width="240"></td>
<td><img src="report05/32_plan_scamguard.png" width="240"></td>
<td><img src="report05/60_goal.png" width="240"></td>
</tr><tr><td>Purchase plan</td><td>Budget optimizer</td><td>Scam Guard</td><td>Piggy bank: deposit 50,000 VND (Level A)</td></tr></table>

- **Purchase Plan**: enter item and price, then call `/api/plan`. The screen displays tier, credit limit, and compares paying upfront, installments, and saving ahead. The "Create savings piggy bank now" button triggers a Level A action.
- **Budget Optimizer**:
  - category budgets (add, edit, delete);
  - savings capacity assessment;
  - 50/30/20 income split recommendation;
  - adjustment suggestions and spending-cut tips, computed on the frontend (see bug in Section 5).
- **Scam Guard**: paste a message and call `/api/scam/check`. Results include risk level, individual indicators, and detection source ("Rules").
- **Goals & Piggy Bank**:
  - creating a piggy bank and depositing are Level A, with an "Undo (7s)" button and "Piggy bank deposit −50,000 VND" notification;
  - reminder schedule supports one-time, daily, weekly, and monthly options.

### 4.8 Transaction History

<table><tr>
<td><img src="report05/70_transactions.png" width="240"></td>
<td><img src="report05/71_tx_add_form.png" width="240"></td>
<td><img src="report05/72_tx_saved.png" width="240"></td>
</tr><tr><td>List and filters</td><td>Manual entry form</td><td>Typed "trà sữa 35k" ("milk tea 35k"), tapped Parse then Save</td></tr></table>

- Includes filters by type (income, bills, expenses, transfers, piggy bank), a search box, and edit/delete buttons per transaction.
- **Voice-to-record**: `"trà sữa 35k"` ("milk tea 35k") is parsed as a 35,000 VND expense, Food & Drink category, cash (does not deduct from wallet balance). Requires tapping Save to record, and only logs the entry without transferring money.
- **Receipt Scan** (`📷 Scan`): uploads an image to `/api/receipt/scan`, requires a session. Not captured in this run due to not having a sample receipt photo.

### 4.9 Analytics, Subscriptions, Profile, and Other Screens

<table><tr>
<td><img src="report05/80_analytics.png" width="200"></td>
<td><img src="report05/81_subscriptions.png" width="200"></td>
<td><img src="report05/84_profile.png" width="200"></td>
<td><img src="report05/82_more.png" width="200"></td>
<td><img src="report05/85_onboarding.png" width="200"></td>
</tr><tr><td>Analytics</td><td>Subscriptions</td><td>Profile</td><td>More</td><td>Onboarding</td></tr></table>

- **Analytics**:
  - financial health score 85/100 across 4 components;
  - spending chart by day, month, or year;
  - end-of-month spending forecast;
  - last 4 months comparison;
  - spending by category;
  - unusual expense detection (e.g., BBQ restaurant 411,000 VND, 4.1× the average);
  - CSV export and PDF print.
- **Subscriptions**:
  - total recurring spend per month and per year;
  - upcoming renewal alerts;
  - auto-detected 9 recurring charges from transaction history;
  - plan management: pay, pause, cancel.
- **Profile**: financial profile, set or change PIN, reset simulated data (`/api/session/reset`), log out.

## 5. Bugs and Items to Fix

> Update 30/11: Bugs 1, 2, 3 fixed (see Section 7). Bugs 4, 5, 6 still open.

| # | Severity | Location | Issue | Suggestion | Owner |
|---|---|---|---|---|---|
| 1 | **High** ✅ | `web/lib/insights.ts` (`computeCategoryBreakdown`), Budget Optimizer tab | "Save ~…/month" and "Suggested adjustments" sum **the entire history (~6 months)** but display it as "/month". For example, "Food & Drink save ~2,760,000 VND/month" when An's entire monthly spend is only 3.3M. Judges would immediately spot the unrealistic number. | Filter transactions to the current month, or average across the number of months, before computing. | Tài |
| 2 | **High** ✅ | `web/app/(app)/plan/page.tsx:354-369` | The Purchase Plan page **re-ranks options on the frontend** ("Pay upfront" is always first if balance is sufficient). Chat recommends "3-installment plan" for the same item, using `recommend()` on the backend. The two screens contradict each other and violate the rule "conclusions are decided by backend code". | Use the recommended option returned by `/api/plan` (or share `recommend()`), with the frontend only rendering it. | Tài (Kiên assists with API) |
| 3 | Medium ✅ | `web/app/(app)/credit/page.tsx:173-199` | The caption "T0 (<600) · T1 (600–699) · T2 (≥700)" does not match how tiers are calculated. Tiers are decided by eligibility gates and late-payment probability, not by score. An has 554 points and is T1, so the UI contradicts itself. | Remove score thresholds, or display the eligibility gates returned by the backend. | Tài |
| 4 | Low ✅ | `web/app/(app)/chat/page.tsx` | When the conversation is short, the input bar sits in the middle of the screen with empty space below (screenshots 10 and 14). | Make the chat container fill the full height (`flex-1` or `min-h`) so the input bar sticks to the bottom. | Tài |
| 5 | Low ✅ | `backend/alune/ml/toolbox.py:127` | Duplicated word: `"Có thu nhập làm thêm **thêm** 1 tháng liên tiếp"` (extra `"thêm"` in "Has part-time income for 1 consecutive month", screenshot 22). | Fix the sentence. | Tu |
| 6 | Low ✅ | `/piggy`, `/about` | Still "Under development" placeholder pages. No buttons link to them right now so it doesn't affect the demo. | Remove the pages, or write content for `/about` (model card, data sources) since judges may ask. | Tài |

No bugs were found in the money flow: Levels A–D, PIN, 5-minute TTL, scam blocking, balances, and notifications all work correctly. There were also zero JavaScript errors on any page.

## 6. Next Steps

1. ~~Fix bugs 1–6~~ (done, Sections 7 and 8).
2. Deploy with environment variables: `APP_ENV=prod`, `DATABASE_URL=postgresql+psycopg://...` (required, Section 8), `ML_IMPL=real`, `ALLOWED_ORIGINS=https://<Vercel domain>`, `FORWARDED_ALLOW_IPS`, `LANGSMITH_TRACING=false`, and LLM API key.
3. Re-capture this screenshot set on the live URL once the LLM key is configured, to get natural-sounding responses for the slides.

## 7. Fixes for Bugs 1–3 (Branch `fix/kien/plan-budget-credit`)

| Bug | How It Was Fixed | Files |
|---|---|---|
| 1. "/month" figure was a 6-month sum | Suggested adjustments, spending-cut tips, and "non-essential spending" now only count transactions **from the current month**, matching the monthly income period they are compared against. | `web/lib/insights.ts` |
| 2. Purchase Plan and Chat disagreed | Extracted Chat's option-selection logic into `recommended_option()`. `/api/plan` now returns an **optional** `recommended_option_id` field computed by the same function. The Purchase Plan page puts this option first and labels it "Best recommendation", removing frontend re-ranking. Added a test verifying that `/api/plan` and Chat choose the same option for the same item. | `composer.py`, `routers/assistant.py`, `schemas.py`, `openapi.json`, `types.gen.ts`, `lib/api.ts`, `plan/page.tsx`, `test_api_session_actions.py` |
| 3. Incorrect score thresholds | Removed "600–699 / ≥700". The gauge now shows the 3 tiers with their credit limits. Upgrade and downgrade criteria were rewritten to match backend rules: T1 requires income ≥ 5/6 months, ≤ 1 overspending month, ≤ 1 late bill, on-time probability ≥ ~78%; T2 requires paying the first 3 installments on time. Explicitly noted that the score is for reference only. | `web/app/(app)/credit/page.tsx` |

`schemas.py` added 1 optional field, so older clients continue to work normally. `openapi.json` and `types.gen.ts` were regenerated.

Post-fix verification: backend 490 tests passing (+2), `ruff` clean; web `lint`, `typecheck`, `build` passing. Re-captured on the live app:

<table><tr>
<td><img src="report05/30b_plan_purchase_fixed.png" width="200"></td>
<td><img src="report05/31b_plan_budget_fixed.png" width="200"></td>
<td><img src="report05/33_plan_budget_chi_fixed.png" width="200"></td>
<td><img src="report05/20b_credit_fixed.png" width="200"></td>
<td><img src="report05/22b_credit_binh_fixed.png" width="200"></td>
</tr><tr>
<td>An, 1.8M headphones: "3-installment plan" is the best recommendation, matching Chat</td>
<td>An saves 22%: budget "Optimized", no more phantom numbers</td>
<td>Chi: Food & Drink 1,136,000 VND → 950,000 VND, saving ~170,000 VND/month</td>
<td>An: tier-based gauge, criteria matching backend</td>
<td>Bình: T0, criteria to reach T1</td>
</tr></table>

## 8. Bug-Hunt Pass 01/12 (Branch `fix/kien/piggy-withdraw`)

After merging Tài's branch, I re-audited the entire app: re-ran all previous scenarios, opened all 14 pages for all 3 personas, and monitored for JavaScript errors, API errors, and server 500s. There were no technical errors. The bugs below are logic and content issues found by reading the code and inspecting screenshots.

| # | Severity | Bug | How It Was Fixed |
|---|---|---|---|
| 7 | **High** | Piggy banks **could be withdrawn back to the wallet before reaching the goal** (the "Withdraw" button appeared on any piggy bank with funds). Withdrawal ran only in the browser, bypassing the server and Levels A–D. The server recorded the withdrawal as **"Other" income**, inflating income in Analytics. The piggy bank balance on the server also never decreased. | Removed mid-goal withdrawal: only piggy banks at **100% of goal** show the "Smash piggy bank" button. Added server action `piggy_withdraw`, classified as **Level B (requires PIN)**, rejecting withdrawals exceeding the current balance (`insufficient_piggy`). The server deducts from the piggy bank, credits the wallet, and logs a `piggy_out` ("Piggy bank withdrawal") transaction that is not counted as income. Frontend income analytics also ignores `piggy_out`. Nudges saying "withdraw your piggy bank" only appear when a piggy bank has reached its goal. |
| 8 | Medium | After smashing a piggy bank, the "Undo" bar from the previous deposit remained visible. Tapping it deducted from the piggy bank a second time. | Clear the Undo bar upon smashing a piggy bank. |
| 9 | Medium | The "Alune's note" card on Overview displayed a **hardcoded sentence** "saved 12% better" for everyone, including Bình and Chi who had spent over 92% of their budget. | Compute the message from actual monthly income and spending: savings rate, or overspending amount. |
| 10 | Medium | `.env.example` set `ML_IMPL=stub`. Running with the example file produced **fake numbers**, and Bình's upgrade roadmap advised depositing into a piggy bank instead of addressing the 2 gates Bình was failing. | Default to `ML_IMPL=real` (example file and Docker image). Prod refuses to start with the stub implementation. |
| 11 | Low | "Recommended daily spend" calculated 80% using floating-point (`* 0.8`), violating the integer-money rule. | Calculate with integer arithmetic (`* 4 // 5`). |
| 12 | Low | A deleted piggy bank that later received a deposit (e.g., from AI Chat) remained hidden along with its funds. Same for smashed piggy banks. | Unhide deleted or smashed piggy banks if they receive funds again. |
| 5, 6 | Low | Duplicated `"làm thêm thêm"` ("part-time" with repeated word `"thêm"`); `/about` was a placeholder page. | Fixed the sentence. Wrote the "How Alune Works" page (data, who computes numbers, credit tiers, model limitations, Levels A–D, privacy) and added a link on the "More" screen. |

Bug 4 (chat input bar not sticking to the bottom) was fixed by Tài in the "sticky chat bars" commit, and verified in screenshots.

**Contract update:** `ActionType` in `schemas.py` added `piggy_withdraw`. Older clients do not send this value so they are unaffected. `openapi.json` and `types.gen.ts` were regenerated.

### Postgres

- The full test suite (496 tests) runs against Postgres 16 via `TEST_DATABASE_URL`: the `database_url` fixture creates an empty schema per test. Result: **496/496 passing**, including the migration-vs-model schema check. No Postgres-specific DB bugs.
- `APP_ENV=prod` **refuses to start** if `DATABASE_URL` is not Postgres or `ML_IMPL` is not `real` (`Settings.production_problems`).
- `postgres://` or `postgresql://` URLs from Render/Railway are automatically normalized to the `postgresql+psycopg://` driver.
- CI: the `backend` job runs tests against a Postgres 16 service. The `docker` job boots the image in prod mode with Postgres. This machine does not have Docker, so those two jobs will only report results when CI runs on GitHub.
- `.env.example` defaults to Postgres. SQLite remains only for quick local dev on machines without Postgres.
- Ran the live app in prod mode (Postgres 16, real model): migrations created all 6 tables, all scenarios passed, zero 500 errors.

Verification: backend 496 tests passing on both SQLite and Postgres, `ruff` clean; web `lint`, `typecheck`, `build` passing.

<table><tr>
<td><img src="report05/50_goal_half_no_withdraw.png" width="200"></td>
<td><img src="report05/51_goal_reached.png" width="200"></td>
<td><img src="report05/52_smash_pin.png" width="200"></td>
<td><img src="report05/53_smash_done.png" width="200"></td>
</tr><tr>
<td>Piggy bank at 50% and 90%: no withdraw button</td>
<td>At 100%: "Smash piggy bank" button appears</td>
<td>Smashing is Level B: requires PIN</td>
<td>Done: 100,000 VND returned to wallet, Undo bar gone</td>
</tr><tr>
<td><img src="report05/54_wallet_nudge_binh.png" width="200"></td>
<td><img src="report05/55_credit_binh_real_model.png" width="200"></td>
<td><img src="report05/56_about.png" width="200"></td>
<td></td>
</tr><tr>
<td>Bình: "saved only 7% of income", matching 3.5M income and 3.3M spend</td>
<td>Bình with real model: roadmap targets the exact 2 failing gates</td>
<td>"How Alune Works" page</td>
<td></td>
</tr></table>

## 9. Bug-Hunt Pass 01/12 Afternoon: English Mode (Branch `fix/kien/bug-hunt`)

This branch merges Tài's `feat/tai/frontend-ui` branch (settings, dark mode, English) with the latest `main` (Tu's security and eval PRs), then runs the entire app in English mode. A script enables English via the Settings screen, opens every page, exercises chat, piggy bank, transfer, transaction recording, purchase plan, and notifications, then lists every remaining Vietnamese string.

| # | Bug | How It Was Fixed |
|---|---|---|
| 13 | **English chat did not understand any English queries** when no LLM was available (or when the LLM failed): installment inquiries, tier questions, and scam checks all returned "I'm not quite sure". Routing rules and amount parsing only understood Vietnamese. | Extended the router to understand English; parses "1.8 million", "500 thousand", "5M"; extracts item names from "buy headphones", "a 5M VND laptop". Added tests. |
| 14 | Spending queries ("How much can I still spend this week?") were **completely disabled** in English mode. | Spending handler now understands English queries and responds in the app's language, with numbers still backed by evidence. The "recommended daily spend" line now accurately states 80% of balance (the formula had changed, but the text had not). Added tests. |
| 15 | **English scam messages were not detected** ("No clear scam signs"). | Added English patterns for 5 rules (disbursement fee, transfer to account number, instant-approval loan, prize winning, easy high-paying job), each with positive and negative test cases. Vietnamese rules remain untouched. SMS dataset metrics were not re-run since this machine does not have the dataset; the new patterns are English-only so impact on the Vietnamese set is minimal. |
| 16 | The low-risk scam card still displayed "⚠️ Risk warning · Caution (0%)" (in Vietnamese too). | Low risk now displays "✅ No clear scam signs · Low risk". |
| 17 | The English T2 upgrade roadmap was generic and did not match actual criteria; hotline 113 was always appended in Vietnamese. | Translated each step accurately; localized the hotline text. |
| 18 | **Hydration error** on every page in English mode (server rendered Vietnamese, browser rendered English). | `LanguageProvider`: initial render always matches the server in Vietnamese, then switches after mount. |
| 19 | Roughly 900 untranslated strings across ~30 screens and components; server-returned strings (decision reasons, credit factors, option names, scam reasons, API errors) were always Vietnamese. | Translated all strings with `t(vi, en)`; server strings and demo data are localized via `serverText()` (static strings or parameterized templates), and API errors by error code. |
| 20 | Improvement tips on the Credit page: bill-repayment factors from the model (repayment ratio, late months, etc.) received advice about "irregular income". A few lines claimed depositing to a piggy bank helps upgrade tiers. | Categorized bill factors properly; removed inaccurate claims about tier qualification. |
| 21 | Opening evidence on the Credit page before chatting returned 404. | `/credit/readiness` now persists evidence for the session. Added tests. |

After the fixes, English mode only contains Vietnamese in proper names (An, Bình, phở, bánh mì), example voice phrases for Vietnamese speech recognition, and user-typed text. Zero JavaScript, hydration, or API errors remain. Re-ran the full Vietnamese test suite: all passed.

Verification: backend 598 tests passing, `ruff` clean; web `lint`, `typecheck`, `build` passing.

API contract: `ChatRequest` added the `language` field (from Tài) and `ActionType` added `piggy_withdraw` (Section 8); `openapi.json` and `types.gen.ts` are in sync.
