# PLAN — MoMo Tech Contest 2026 (team Alune)

> Draft v0 — 23/11/2026. Written after reading: the contest prompt + rules on techday.momo.vn, team chat, and 6 HLBVN documents in [Docs/](../Docs/).
> **10 days** remaining until the submission deadline (23:59:59 **03/12/2026**).

---

## 0. TL;DR

**What we are building:** An **AI financial & payment assistant for students** running inside a demo e-wallet. The assistant answers "should I buy/borrow for this?" with an **evidence-backed decision**:

1. **"Credit Readiness" scoring** for students who do not have a full-time job or credit history yet (Tu's idea), based on wallet behavior: on-time bill payments, saving cadence, part-time income, and spending volatility.
2. **Payment plan recommendations**: pay in full / save up first (Save-Now-Pay-Later) / small-limit installments / "don't buy right now." Accompanied by exact calculations and alternative options.
3. **Every recommendation comes with "proof"** (Kiên's idea): every figure and every reason points to specific transactions or metrics that users can click to inspect. Includes "what-if" guidance: what needs to change to qualify.
4. **Scam shield inside the payment flow** (blended with the Anti-Scam track, Tài's idea): cash-strapped students are the #1 target for "application fee" loan apps, "easy job, high pay" scams, and fake shops. The assistant intercepts before money is transferred and offers a safe alternative.

**Track:** AI Assistant (payments + finance) × Anti-Scam. The prompt allows one product to span multiple tracks.

**One-line pitch:** *"Students without credit history get rejected by banks and hunted by scam apps. We build an assistant that knows when to say 'yes', 'not yet', or 'don't', and always proves why."*

---

## 1. Prompt & Rules (summary of our constraints)

### 1.1 Contest Prompt
- Overarching theme: **Imagine the Future Workspace (Human Centered. AI Powered)**. AI transforms how fintech teams work, thereby transforming how people shop, pay, manage finances, and protect themselves.
- Must belong to ≥1 of 3 tracks: **AI Assistant** (shopping / personal / payments / sales / finance), **Cybersecurity**, **Anti-Scam**.
- Target user group: self-selected, must be clearly stated in the documentation.

### 1.2 Product Requirements (mandatory)
- **A real, live, online-usable product**, not just a presentation or static prototype.
- **Judges can access and try it themselves**, without depending on the team's local machine.
- **AI is a core component** creating value, not a bolt-on feature.

### 1.3 Deliverables
| Component | Requirement |
|---|---|
| Product | User guide, **max 1 A4 page, PDF**, with product link + **demo accounts** |
| Source code | **.zip** of the entire source. **README** stating: how to run, tech stack, **list of Pre-existing Assets ("Tài sản có sẵn"), OSS libraries, and AI tools used** |
| Presentation deck | **Slides ≤10 pages, PDF**, stating the problem and solution. **Reused as-is for the finals; cannot be edited after submission** |
| Video | **≤3 minutes, MP4**, recording the live working product. Anything past 3 minutes will not be watched |

### 1.4 Timeline
| Milestone | Time |
|---|---|
| Team registration closes | 23:59:59 **27/11** (team lead registers via Google Form) |
| Deadline for prompt clarification questions | 23:59:59 **27/11** → techday@mservice.com.vn |
| **Submission deadline** | 23:59:59 **03/12**. Multiple submissions allowed; the final one is graded |
| Top 5 announcement | 08/12 |
| Finals (in-person, HCMC, all members present) | 11/12, The Adora Premium |

### 1.5 Judging Criteria (Article 18)
1. **Innovation**: novel, breakthrough idea distinct from existing solutions.
2. **Quality & completeness**: runs stably, directly usable hands-on, polished features and UX.
3. **Impact potential**: scalable to a large audience, benefiting many users.

Preliminary round: ≥3 judges score independently. The judging panel includes MoMo's CTO, Head of AI & Data, Research Scientists, and AI Engineering leads — meaning **very technical people**. Fabricated metrics or a thin "AI wrapper" will be spotted immediately.

### 1.6 ⚠️ Rules Easy to Trip Over
- **Articles 12.5 & 31.1: cannot submit a product developed before the contest for this same problem.**
  → Tu's previous loan-eligibility project and the HLBVN docs are **used strictly as ideas/background knowledge**. Code must be written fresh during the contest period. Anything reused (ideas, frameworks, prior code) must be **declared in the README under "Pre-existing Assets" ("Tài sản có sẵn")**. Anything undeclared is presumed to have been built during the contest; intentional concealment is a violation (31.7).
- **Article 31.4: after the deadline, no edits to code, slides, or even the live product at the submitted URL.** → Must **freeze deployments** before 03/12. From 04/12 to 11/12, only keep it alive.
- **Article 10.4: the product must stay live through the end of 11/12.** → Do not use free-tier hosting that sleeps or expires. Must maintain enough LLM budget for judges to test.
- **Article 12.4: data used in the product must clearly state its source, scope, and basis for authorized use.** We use **synthetic data** and state this clearly in the README.
- **Article 28.4: declare AI tools used** (including Claude/ChatGPT used for coding/writing).
- Do not impersonate MoMo: the wallet UI is **the team's demo wallet**; do not use MoMo's logo/brand as if it were the real app.
- The HLBVN docs are Kiên's work from another competition. **Do not copy verbatim into the slides**, only carry over concepts.

---

## 2. Problem & Users

### 2.1 Target Users
**Students aged 18–23 who use e-wallets daily** (matching the "Young First-time 14.5%" segment in the HLBVN docs). Characteristics:
- No fixed salary, no CIC credit history → traditional credit systems return "N/A" (not a low score, but *unscorable*).
- Periodic big-ticket purchase needs: laptop, phone, tuition, headphones, electric bike.
- The **primary target** of predatory loan apps, "disbursement fee" scams, "easy job, high pay" scams, and fake shops.
- Yet they generate **rich behavioral data inside their e-wallet**: top-ups/withdrawals, bill payments, transfers, savings, and shopping.

### 2.2 Problems
1. **Don't know how much they can safely afford to buy or finance.** Decisions are made on gut feeling, risking default.
2. **Get rejected without understanding why, or knowing what to do to qualify.**
3. **Current AI advice is unverifiable.** Financial chatbots give generic answers and sometimes hallucinate numbers. Users don't trust them, so they don't use them.
4. **Low on cash + urgency = easy target for scams.** A common scenario is an online loan app demanding an "application fee" before disbursement.

### 2.3 Differentiators (to score high on "Innovation")
| Common Approach | What We Build |
|---|---|
| Financial chatbot giving generic answers | **Evidence-first**: every claim is attached to proof, with an automated verifier blocking unsourced numbers |
| Credit scoring = approve/reject | **"Don't reject, negotiate"**: alternative options + **actionable what-if roadmap** ("save 300k/week × 3 weeks → unlock 2M VND limit") |
| BNPL pushes young people into debt | **An assistant that dares to say "don't borrow"**: prioritizes Save-Now-Pay-Later (SNPL), checks affordability against the **lowest** income month, not the average |
| Detached scam warnings | **Scam interception right inside the assistant's payment flow**, followed immediately by a legitimate alternative |
| Black-box credit scoring | Tree-based model + SHAP, explained in natural Vietnamese, backed by "proof" |

Tie-in to the "Future Workspace" theme (stretch goal, section 5): an **Ops cockpit** for fintech teams. Gray-zone cases are pre-summarized by AI with evidence so a human reviewer can decide in 1 minute. This is "AI changing how fintech teams work."

---

## 3. Solution: What the Product Includes

Working title: **Alune**. A mobile-first web app (PWA) simulating an e-wallet with an embedded AI assistant.

### 3.1 Core Screens (MVP)
1. **Demo persona login**: pick 1 of 3–4 sample students, each with 6 months of synthetic transaction history. Judges can try it immediately with no sign-up.
2. **Wallet**: balance, transaction history, bills, and savings piggy bank ("heo đất").
3. **Assistant chat**: ask naturally, e.g. *"Mình muốn mua laptop 15tr, trả góp được không?"* ("I want to buy a 15M laptop, can I pay in installments?") or *"Tháng này mình tiêu lố chưa?"* ("Have I overspent this month?"). Replies include clickable **evidence cards**.
4. **Credit Readiness card**: score/tier (T0 save-only → T1 micro 1–3M → T2…), top 3 positive/negative factors (SHAP), and **tier-upgrade roadmap**.
5. **Payment plan**: compares options (pay in full / SNPL / X-installment plan / defer), projected monthly cash flow, and warnings if a plan exceeds safe thresholds.
6. **Transfer screen with Scam Guard**: when transferring to a stranger or pasting a suspicious message, the assistant analyzes it, rates the risk level, explains red flags, and suggests next actions.

### 3.2 Three Demo Scenarios (backbone of the video & finals)
| Persona | Situation | What the Assistant Does |
|---|---|---|
| **An**, 3rd-year student, steady 3–4M/month part-time income, pays bills on time | Buying 1.8M headphones | Eligible for T1. Suggests 3 installments **or** paying in full if balance allows. Proof: 6/6 months with income, 0 late bills… |
| **Bình**, highly volatile spending, irregular income | Buying a 15M laptop | **Should not borrow yet.** Alternative: save 30% over 6 weeks → unlock a limit for the remainder. Concrete what-if. Proof: 2/6 months with negative cash flow… |
| **Chi**, urgently needs 5M, receives message *"vay online duyệt 5 phút, phí hồ sơ 500k"* ("online loan approved in 5 min, 500k application fee") | About to transfer 500k "application fee" | **Scam Guard intercepts**: high risk, highlights red flags (upfront fee before disbursement, urgency pressure, personal bank account). Offers legitimate alternatives (T1 limit if eligible / savings plan) |

---

## 4. Technical Architecture & Pipeline

```
[Synthetic data generator] ─▶ [Feature store (per user)] ─▶ [Scoring: Rule scorecard + LightGBM + SHAP]
                                        │                                │
                                        ▼                                ▼
                              [Affordability / Plan calculator]   [Decision matrix: tier, limit, tenor,
                               (pure code, no LLM math)            down-payment, counter-offers, what-if]
                                        │                                │
[Scam Guard: rules + LLM classifier] ───┴──────────┬─────────────────────┘
                                                   ▼
                              [LLM Orchestrator (tool calling)]
                                                   ▼
                              [Evidence Verifier] ── fail → regenerate / drop claim
                                                   ▼
                              [UI: response + evidence cards + charts]
```

### 4.1 Data (synthetic, transparently declared)
- **Generator** creates N≈5,000 synthetic students × 6–12 months of transactions. Each user has **latent variables** (financial discipline, income stability, impulsivity) → generates transactions: part-time income/family allowance, phone/utility/tuition bills, food, shopping, P2P transfers, piggy-bank deposits.
- **"Default" labels** are generated from latent variables + noise, so the model learns genuine signals in the data rather than memorizing rules.
- The 3–4 demo personas are **fixed, hand-picked records** so demo scenarios reproduce reliably.
- Scam dataset: self-authored ~150–300 messages/scenarios (scam vs. benign) modeled after common patterns in Vietnam. Clearly cite public scam advisories as reference sources.
- **State plainly in slides/README:** data is synthetic; real deployment requires real labels (Champion–Challenger + small exploration budget, adapted from the HLBVN docs). The AI & Data judges will appreciate this honesty.

### 4.2 Feature Engineering (~25–35 features)
Groups: **Income** (months with income, average, *lowest month*, coefficient of variation) · **Spending** (essential spend ratio, volatility, late-night/weekend impulse spending) · **Discipline** (on-time bills, days with balance < threshold, piggy-bank deposit cadence, early piggy-bank withdrawals) · **Network** (P2P borrowing ratio from friends) · **Account / SIM age**.
Each feature stores its **contributing `transaction_id` list** → this is the source of "proof."

### 4.3 Scoring
- **Champion**: transparent rule-based scorecard (for fallback and benchmarking).
- **Challenger**: LightGBM/XGBoost with probability calibration (isotonic/Platt). Metrics: AUC, KS, Brier on a holdout split (synthetic).
- **SHAP (TreeSHAP)** → top factors → Vietnamese explanations via templates, *never* letting the LLM interpret raw SHAP values on its own.
- **What-if / counterfactual**: find the minimal change across *user-controllable* features (save more, pay bills on time for N more months…) to reach the next tier. Built with simple grid search over 2–3 features—no heavy libraries needed.

### 4.4 Decision Matrix (pure code)
- Tiers: **T0** (save-only) → **T1** micro 1–3M, 3 installments → **T2** 3–8M. Adapted from the "graduated credit ladder" concept in the HLBVN docs, rescaled for students.
- **Affordability**: monthly installment ≤ X% of *lowest monthly income* over the past 6 months (responsible lending).
- **Gray zone** → generate 3–4 alternatives: lower limit / higher down payment / shorter tenor / SNPL savings plan.
- All interest, installment, and cash-flow calculations are done in **code**. The LLM only narrates.

### 4.5 Scam Guard
- **Layer 1, rules (cheap, fast)**: first-time recipient + abnormally large amount relative to history, keywords (`"phí hồ sơ"` [application fee], `"phí giải ngân"` [disbursement fee], `"nạp để mở khóa"` [deposit to unlock], `"việc nhẹ lương cao"` [easy job, high pay], `"công an/tòa án"` [police/court]), recipient on reported-accounts list (synthetic), urgency pressure.
- **Layer 2, LLM classifier**: classifies scam scenarios, outputs JSON `{risk: low|med|high, scam_type, signals[], advice}`. Every item in `signals` must quote exact spans from the message as evidence.
- **Action**: high → soft block (confirmation required, 10s countdown, prompt to call a family member/hotline). Then **redirect to a safe alternative** (the assistant's plan).
- Eval: precision/recall on our self-built test set, reported in the slides.

### 4.6 LLM Orchestrator + Evidence Verifier (the heart of "proof")
- LLM calls tools: `get_profile`, `get_transactions(filter)`, `get_features`, `score_user`, `plan_purchase(amount, options)`, `what_if(target_tier)`, `scam_check(text|recipient)`.
- Every tool returns data **paired with an `evidence_id`**.
- The LLM is required to return structured JSON: `{answer_blocks: [{text, evidence_ids[]}], recommendation, alternatives[]}`.
- **Verifier** (code): every currency amount / % / date in `text` must match a value inside the referenced evidence. If a claim lacks evidence, regenerate once; if still invalid, drop that claim. Log **grounding rate** to report in the slides.
- UI renders `evidence_ids` as chips like `"📎 6/6 tháng có thu nhập"` ("6/6 months with income"). Clicking opens the underlying transaction list.
- Guardrails: no investment/stock advice, no promises of real loan approval, always display a "simulated" disclaimer.

### 4.7 Proposed Stack (decide fast, don't over-debate)
| Layer | Choice | Rationale |
|---|---|---|
| Frontend | Next.js + Tailwind + shadcn/ui, mobile-first PWA | Fast, clean, 1-click Vercel deploy |
| Backend | FastAPI (Python) | Same language as ML (LightGBM, SHAP) |
| DB | SQLite (bundled with demo data) or Postgres (Neon/Supabase) | Mostly read-only data |
| LLM | Claude API (`claude-sonnet-5-5` for orchestrator, `claude-haiku-5-5` for scam classifier) or whichever provider the team has credits for | Strong tool calling. **Wrap behind 1 interface** so it is swappable |
| Deploy | Vercel (FE) + 1 **always-on** instance (AWS Lightsail/EC2 since AWS is a sponsor, or paid Railway/Fly) | Won't sleep when judges visit |
| Protection | Rate limit by IP/persona, cache sample queries, **LLM budget cap** | Stay alive through 11/12 |

---

## 5. Scope: MUST / SHOULD / STRETCH

**MUST (cannot submit without these)**
- [ ] 3 personas + wallet + transaction history
- [ ] Assistant chat with tool calling + evidence cards + verifier
- [ ] Credit Readiness (model + SHAP + tiers + what-if)
- [ ] Payment plan (option comparison, affordability)
- [ ] Scam Guard in the transfer flow
- [ ] Online deployment, URL + demo accounts, running stably
- [ ] 4 submission deliverables (1-page guide, README, ≤10 slides, ≤3' video)

**SHOULD**
- [ ] Interactive SNPL piggy bank (deposits, progress, unlocking credit limit)
- [ ] Public "Model card / How it works" page: metrics, limitations, synthetic data disclosure
- [ ] Paste message / message screenshot to check for scams (image via LLM vision)

**STRETCH (only if time permits)**
- [ ] **Ops cockpit** for fintech teams: gray-zone case queue + AI evidence summary + approve button (hits the "Future Workspace" theme)
- [ ] Voice input (ask by voice)
- [ ] Multi-language support

---

## 6. 10-Day Schedule

| Day | Tasks | Output |
|---|---|---|
| **Sun 23/11** | Lock concept + assign roles. **Verify team registration** (deadline 27/11). Create repo, FE/BE skeleton | Concept locked, hello-world repo running |
| **Mon 24/11** | Data generator + DB schema; FE wallet layout; test-deploy FE+BE to real hosting **on Day 2** | Synthetic data v1, live URL |
| **Tue 25/11** | Features + scorecard + LightGBM + SHAP; scam rules + scam dataset; FE wallet/transactions screens | `/score` API, AUC/KS v1 |
| **Wed 26/11** | Decision matrix + plan calculator + what-if; LLM orchestrator + tools v1 | Chat answers 3 sample questions |
| **Thu 27/11** | Evidence verifier + evidence cards; Scam Guard LLM. **Send prompt clarification questions to organizers** (e.g., whether simulating a wallet UI is allowed, whether any resources/APIs are provided) | An scenario works E2E |
| **Fri 28/11** | Credit Readiness + Plan + transfer screens; Bình & Chi scenarios | All 3 scenarios E2E |
| **Sat 29/11** | SNPL piggy bank; evals (AUC, scam P/R, grounding rate); rate limit + cache + budget cap | Metrics table |
| **Sun 30/11** | **Feature freeze 22:00.** Bug fixes, UI polish, test on real phones, have 3–5 outside friends test | Bug list → 0 critical |
| **Mon 01/12** | 10-page slides + 1-page guide + README (pre-existing assets, OSS, AI tools, data sources) | 3 draft PDF/MD files |
| **Tue 02/12** | Record + edit 3' video; cross-review everything; re-verify links/accounts from another device & network | Video MP4 |
| **Wed 03/12** | **Submit before 18:00** (don't wait until midnight). Git tag `submission`. **Stop all deployments** | ✅ Submitted |
| 04–11/12 | Monitor uptime + LLM budget (no code edits!). From 08/12 if Top 5: practice pitch, prepare Q&A | Finals-ready |

---

## 7. Role Split (proposed, team to adjust)

| Role | Ownership | Suggestion |
|---|---|---|
| **ML & Data** | Generator, features, scoring, SHAP, what-if, scam dataset, evals | Tu (previously worked on loan-eligibility modeling) |
| **Backend & LLM** | FastAPI, orchestrator, tools, verifier, Scam Guard LLM, deploy, rate limit | |
| **Frontend & Product** | Wallet/chat/evidence-card UI, Vietnamese UX copy, slides, video, guide | |

All three review slides + video together. 15-minute daily sync every evening: what finished today, what's tomorrow, any blockers.

---

## 8. Deliverables: Outline

### 8.1 Slides (≤10 pages, PDF, **cannot be edited after submission**, reused for finals)
1. Hook: Students × credit × scams (1 number + 1 story)
2. Problem & users (why current systems return "N/A")
3. Solution: an assistant that dares to say "yes / not yet / don't" + proof
4. Demo flow (3 personas, screenshots)
5. Architecture & pipeline (diagram from section 4)
6. How "Proof" works: evidence + verifier + SHAP + what-if
7. Scam Guard
8. Measured results: AUC/KS (synthetic), scam P/R, grounding rate, latency
9. Impact & scale: integration into real wallets, real labels, Ops cockpit, expansion to gig/freelance workers
10. Honest limitations + roadmap + team

### 8.2 User Guide (1 A4 page)
Link · demo accounts/personas · 3 suggested prompts per persona · how to test Scam Guard (sample messages to copy) · "simulated data" notice.

### 8.3 README
How to run locally + env vars · stack · architecture · **Pre-existing Assets ("Tài sản có sẵn")** (ideas/framework from Tu's prior project and HLBVN docs—explicitly noting these are ideas, not code) · OSS libraries + licenses · **AI tools used** (in-product LLMs + coding/writing assistants) · data sources & basis for use.

### 8.4 Video (≤3 minutes)
0:00–0:20 problem → 0:20–2:30 live demo of 3 personas (phone screen recording with subtitles) → 2:30–3:00 architecture + metrics + closing. **Trim to 2:50 to be safe.**

---

## 9. What We Carry Over from HLBVN Docs (ideas only)

| Idea in the Docs | How It's Used Here |
|---|---|
| Thin-file = legacy systems return "N/A", not a low score | Core argument on Slide 2 |
| Alternative credit scoring (XGBoost/LightGBM + SHAP) | Scoring engine, using wallet data instead of bank CASA |
| Graduated Credit Ladder (T1 micro-test → T2 → T3) | T0–T2 tiers for students |
| "Don't reject, negotiate" + counter-offer | Alternative plans + what-if |
| SNPL "heo đất" (piggy bank) for Young First-time | Savings piggy bank—both a product and a behavioral signal |
| DTI calculated on the **lowest** income month | Affordability check |
| Champion–Challenger, cold-start, model card, PSI drift | "Limitations & roadmap" section and Model Card page |
| Engine B anti-fraud | Scam Guard, flipping the perspective to **protect users** rather than protect the bank |

**Not used:** P&L financials, Knox Guard device locking (goes against "human-centered" for students), eKYC/C06 (out of scope for 10 days). One caveat: some statistics in the docs were AI-generated (the docs themselves note *"cái này AI bịa thì phải"* — "AI probably made this up"), and certain legal citations like Law 91/2025 and Decree 356/2025 (NĐ 356/2025) must be **independently verified** before putting them on slides.

---

## 10. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| Too many features, run out of time | Stick to MUST. Feature freeze 30/11. Only touch STRETCH once MUST is done |
| Judges criticize "fake data" | Be upfront and transparent: structured synthetic data, model card, clear roadmap to real labels. Value lies in the pipeline + UX proof |
| LLM hallucinates numbers | Code does all math + verifier + structured output. Grounding rate is a tracked metric |
| Downtime / LLM quota exhaustion during judging | Always-on instance, budget cap + alerts, cache the 3 demo scenarios, template fallback when LLM fails |
| Violating Article 12.5 (reusing a prior product) | Write fresh code, commit history starting 23/11, full declaration of pre-existing assets |
| Accidental edits after deadline | Tag `submission`, disable auto-deploy after submitting |
| Harmful financial advice | Disclaimer, conservative defaults (prioritize saving), never promise real loan approval |

---

## 11. Open Questions to Resolve Today

1. **Is the team registered yet?** (deadline 23:59 27/11, team lead fills out the form; all 3 members must be 18–23 years old, currently students, and not working for MoMo in any capacity)
2. Lock the product direction as in section 0, or lean purely into one branch (credit-only or scam-only)?
3. Who owns which role?
4. Which LLM provider, and who has credits/budget? Estimate cost for judges testing through 11/12.
5. Does anyone have access to AWS credits (contest sponsor)?
6. Official product name (working title: **Alune**).
