# PAIN POINT — Which pain points does Alune actually solve?

> Written on 25/11/2026 after re-verifying public figures (sources at the end of the file).
> Purpose: re-check the "Problem" section of [plan.md](plan.md) Section 2 before writing slides 1–2, since slides **cannot be edited after submission**.
> This is a proposal. The whole team should read and finalize decisions in Section 7 before updating plan.md and implementation_plan.md.

---

## 0. Executive Summary

1. **The pain point with the strongest evidence is scams, not credit.** MoMo's CEO announced in May 2026: according to 2025 internal data, **50% of financial scam victims on MoMo are students under 22**, and 2/3 of victims experience prolonged stress. This is data published by the competition judge itself.
2. **The premise "students cannot borrow because they have no CIC history" (taken from HLBVN docs) is no longer true in MoMo's context.** Students on MoMo can already open Ví Trả Sau (Postpaid Wallet) with a credit limit up to 20 million VND, 0% interest for up to 45 days, and **"no proof of income required"**. The real pain is **borrowing too easily without knowing whether you can actually repay**, rather than "being rejected".
3. **MoMo already has almost every individual feature block** described in the current plan: AI-powered Điểm Tin Cậy (Trust Score), Ví Trả Sau, AI color labels for recipient accounts, abnormal transaction blocking, automatic income/expense categorization, and Túi Thần Tài (savings pouch). If we pitch "we score student credit with AI", MoMo's judges will say "we already built that".
4. **The real gaps lie in 3 areas MoMo has not yet addressed:**
   - **Explainability:** Điểm Tin Cậy is a black box. Users don't know why their limit is X, nor what to do to increase it.
   - **Pre-spend decision-making:** there is no tool that answers "can I afford this item, and is there a cheaper way?"
   - **Scam context:** MoMo's CEO openly acknowledged that the platform only sees **"the 89th minute"** of a scam. Color labels evaluate the **recipient account**, not the **reason for the transfer** or the **messages the user just received**.
5. **The two halves of the product (personal finance + anti-scam) connect through a single shared moment:** when a student **is short on cash or wants to buy urgently**. At that moment, they are both prone to reckless borrowing and vulnerable to "việc nhẹ lương cao" (easy job, high pay) or "quick loan with upfront processing fee" scams. Scammers even pressure victims to **borrow and transfer immediately**, and MoMo itself already uses "just borrowed, immediately transferred" as a blocking signal. This is the answer to "why do these two features live in the same product?"
6. **Proposed repositioning:** Alune is not a "student credit-scoring app", but an **assistant at the moment of a money decision**: before borrowing, before buying, before transferring. It says "yes / not yet / don't", always proves why, and offers a safe way out.
7. This matches word-for-word the philosophy MoMo's CEO stated on 14/05/2026: shifting from "blocking bad actors" to **"walking alongside good people to protect them from making mistakes"**, through "the right question at the right time, a moment to pause". We should use this as the slide hook.

---

## 1. Root Question: Who hurts, and when?

**User:** students aged 18–23 who use e-wallets daily and live on family allowances plus part-time work. Income is irregular, and most have no emergency fund.

**Job-to-be-done:** *"When I need or want an amount of money larger than what I currently have, I want to know what the safe move is, so I don't fall into debt or get scammed."*

**Moments of pain** (this is where the product must appear, not on an empty chat screen):

| Moment | Example | Risk of a wrong decision |
|---|---|---|
| Wanting to buy a big-ticket item | Laptop at the start of the school year, phone, headphones during the 11.11 sale | Overextended installments, late payment, recorded on CIC |
| Running short at month-end | Rent increase, illness, losing a part-time job | Online loan apps, predatory/black-market loans, borrowing from friends and straining relationships |
| Seeing a "quick money" opportunity | "Việc nhẹ lương cao" (easy job, high pay), "complete tasks for commission", "investment platform paying 3%/day" | Losing money, sometimes pressured to borrow more to "recover" |
| Being threatened or intimidated | Fake "police" calling to claim involvement in a drug ring, demanding a transfer to "prove innocence" | Losing all savings, pulling in family money ("bắt cóc online" — online kidnapping scam) |
| Having idle cash | Receiving a scholarship or summer job wages | Leaving it idle in the wallet, or putting it into a fraudulent "investment channel" |

---

## 2. Evidence: What we know and how certain we are

Confidence levels: **A** = named organization's own publication, primary source read · **B** = reported by press, primary source not yet seen · **C** = small survey, convenience sample, or individual case only.

| # | Metric / Finding | Source | Confidence | Use on slides? |
|---|---|---|---|---|
| E1 | 50% of financial scam victims on MoMo are students under 22 (2025 internal data) | MoMo CEO Nguyễn Mạnh Tường at Digital Trust in Finance 2026, Tiền Phong 12/05/2026. Press report, not a verbatim transcript | A− | **Yes**, explicitly cite "announced by MoMo, 05/2026" |
| E2 | 2/3 of scam victims experience prolonged stress; nearly half suffer mental health impacts | Same article as E1 | A− | Yes, if needed to emphasize impact |
| E3 | In 2025, Vietnamese people lost over 8,000 billion VND to online scams | MoMo press release 14/05/2026, citing Ministry of Public Security | A− (origin: Ministry of Public Security, read via MoMo) | Yes |
| E4 | MoMo flags nearly 29,000 abnormal transactions per day; over 10,000 users receive proactive warnings daily; 99.5% of warned users pause to reconsider | MoMo press release 14/05/2026, Safety & Security Bulletin Q2/2026 | A (self-published) | Yes, to show that **timely warnings work** |
| E5 | MoMo acknowledges the platform only sees "the 89th minute" of a scam journey; a single platform's technology alone is not enough | MoMo press release 14/05/2026 | A | **Yes**, this is the gap Alune fills |
| E6 | "Bắt cóc online" (online kidnapping): ~50 recorded cases from mid-2024 to 08/2025, 90% of victims female, 100% aged 18–22; some cases lost over 800 million VND | The 50 cases / 100% aged 18–22 figures: preliminary Ministry of Public Security data, **seen only via search snippets, primary article not yet confirmed**. Over-800M case: Tuổi Trẻ 07/2025 | B− | Only use after opening the primary article |
| E7 | Ví Trả Sau: credit limit 1–20 million VND, 0% interest up to 45 days, "no proof of income required", 30,000 VND/month service fee; limit assessed via Điểm Tin Cậy | momo.vn (blog, Student Pass 10/2024–06/2025, student landing page) | A | Yes, for positioning (without criticizing MoMo's product) |
| E8 | MoMo's Điểm Tin Cậy is calculated by AI from "tens of thousands of factors", updated on the 3rd of each month; public pages only list general behaviors, with no per-user explanation | MoMo blog on increasing Ví Trả Sau credit limit | A | Yes |
| E9 | Payments overdue under 10 days are still recorded on CIC; 10–90 days is Group 2 debt; over 90 days is bad debt; Group 3 and above are usually auto-rejected | VIB, Home Credit, MoMo blogs | B (corporate blogs; cross-check against SBV/NHNN circular) | Yes, once circular is verified |
| E10 | Nearly 60% of young people have at least one consumer debt; 25% often forget or pay late | "VNPAY 2025 Consumer Finance Report", seen only via 24hmoney | B− | **Not yet**, must find primary report |
| E11 | Over 60% of people aged 18–30 have used at least one form of digital consumer lending | VietnamFinance 30/08/2026, survey source not named | C | No |
| E12 | About 90% of students know about BNPL; 74% of them have used or are using it (survey of nearly 200 students) | VietnamFinance, online survey | C | No, only use to design validation questions |
| E13 | Students spend ~6.4 million VND/month (excluding tuition); 80% spend under 5 million VND/month; rent rose 5–20% in late 2025 | Q&Me, Cốc Cốc (via press), Nhân Dân | B | Use to **calibrate personas**, not on slides |
| E14 | Vietnam's financial literacy is significantly below the average of 30 OECD/INFE economies | Academic study of over 1,000 young people, seen only via search results, **exact paper not yet confirmed** | B− | Only use after opening the primary paper |

**What we haven't found yet:** there is no official statistic on student-specific bad-debt rates or student late-payment rates on Ví Trả Sau. Therefore, **the credit branch must rely on the team's own validation** (Section 6), not on existing published figures.

---

## 3. Pain Points — Detailed Breakdown

Scoring scale: **Frequency** (how many students encounter it) and **Severity** (consequences if it happens), each rated 1–5. **Evidence** references Section 2.

### P1. Getting scammed at the most vulnerable moment — Frequency 3 · Severity 5 · Strong evidence (E1–E6)

**Description.** Students are the single largest victim group on MoMo itself. Scam playbooks specifically targeting students:

| Scenario | How it works | Signals detectable inside the wallet |
|---|---|---|
| Fake police, "bắt cóc online" (online kidnapping) | Calls claiming involvement in a drug or money-laundering ring; forces isolation and hotel check-in; demands transfers to "prove innocence" or stages a kidnapping for family ransom | Unusually large transfer, first-time recipient, transfer note like `"tam giu"` ("safekeeping"), odd hours, draining the entire balance |
| "Việc nhẹ lương cao" (easy job, high pay), online tasks | Pays small profits the first few times, then demands larger deposits to "unlock commissions" | Escalating series of deposits to the same recipient; receiving small payouts then transferring large sums |
| Fake investment platforms, romance scams | Pulls victim into Telegram or Zalo groups, posing as an expert or romantic partner, pitching investments to "build a future together" | Escalating recurring transfers; user asks the assistant about "3%/day returns" |
| Online loan "processing fee" / "disbursement fee" | Demands an upfront fee before disbursement, creating urgency | Small transfer to a personal account with `"phí"` ("fee") in the note while the user is short on cash |
| Fake scholarships, university impersonation | Announces a scholarship award, demands an application fee or collects personal data | Note containing `"phí học bổng"` ("scholarship fee"), recipient is not an official university account |
| Coerced borrow-then-transfer | Scammer instructs victim to open Ví Trả Sau or take a quick loan to "keep depositing" | **Borrow then immediately transfer**, a signal MoMo already uses |

**Root causes.**
- Cash shortage plus time pressure: scammers always manufacture urgency.
- Lack of experience with authorities: not knowing that police never conduct official proceedings by phone or demand money transfers.
- Isolation: "bắt cóc online" scripts forbid victims from talking to anyone.
- Sunk-cost / "try to recover" bias: after losing a small amount, victims put in more to win it back.

**Existing solutions and gaps.**
- MoMo has color labels for recipient accounts (based on community reports, government agency data, and risk detection systems) and blocks abnormal transactions. This is very strong for **already-reported accounts**.
- Gaps:
  1. **Brand-new accounts** with no prior reports are not flagged red yet.
  2. **Transfer intent/reason** is never asked. An "online kidnapping" victim transfers to a clean account, but for an obviously abnormal reason.
  3. **Grooming messages** (Zalo, Telegram, SMS) happen outside the wallet, from "minute 1 to 88".
  4. Warnings are **color badges**, not conversations. Someone being socially engineered needs the right question at the right moment, not just a color.

**What Alune does.**
- When a transfer shows abnormal signals, the assistant **asks the reason** in 1–2 quick prompts (quick-select options: "paying for goods", "paying a fee", "requested by authorities", "investment"...). If the reason falls into a high-risk category, it explains the matching scam playbook.
- Users can **paste messages** they received for the assistant to analyze, quoting suspicious passages verbatim as evidence.
- After blocking, it **offers a legitimate way out**: if the user genuinely needs money, it shows a savings plan, legitimate credit limit, or the university's student aid fund. This connects directly to P2.
- Positioning: **complements** MoMo's color labels (as a context layer), rather than replacing them.

**Assumption to validate:** will students actually answer a reason-for-transfer question before sending money, or find it annoying? Measure via survey and UX testing (Section 6).

---

### P2. Borrowing too easily without knowing if you can repay — Frequency 4 · Severity 3 · Moderate evidence (E7, E9; E10–E12 weak)

**Description.** Postpaid products aimed at students advertise "0% interest", "no proof of income required", and "easy first credit". Credit limits can far exceed a student's actual income. Experts (Banking Academy) note that young people often **mistake a credit limit for income** and assume "I'll have money to pay it back later".

**Frequently overlooked consequences.**
- Being even a few days overdue is recorded on CIC; over 10 days becomes Group 2 debt.
- That credit history follows students after graduation when applying for credit cards, auto loans, or mortgages.
- Monthly service fees and late fees turn "0% interest" into a real cost.
- No emergency fund: losing a part-time job for just one month triggers a missed payment.

**Root cause.** Decisions are made in a moment of excitement (flash sales, dream items) when the only visible number is "remaining limit X", not "after installments, how much will you have left in your worst income month?"

**Existing solutions and gaps.** The Ví Trả Sau page only gives a generic reminder to "carefully consider your financial capacity". There is no tool that calculates affordability from actual cash flow, suggests saving first, or recommends cheaper alternatives.

**What Alune does.**
- **Stress-tests affordability against the lowest-income month** (not the average), backed by transaction evidence.
- Compares options: pay upfront / save first (SNPL) / installment / defer / cheaper alternative. All numbers are computed by code.
- Is willing to say **"not yet"** and lay out a concrete path.

**Sensitive point when pitching to MoMo judges.** Ví Trả Sau generates revenue for MoMo and its lending partners, yet Alune advises "don't borrow". How to address this:
- Responsible borrowing **reduces bad debt** for lending partners and retains users long-term (today's students are tomorrow's salaried professionals).
- Matches the philosophy of "protecting good people from making mistakes" stated by MoMo's CEO.
- Alune does not block borrowing. It gives users an **informed decision**, and when they can afford it, it says "yes".

---

### P3. Credit limit and score are a black box — Frequency 3 · Severity 2 · Moderate evidence (E8)

**Description.** Điểm Tin Cậy determines credit limits, yet users only see a generic list of behaviors. When rejected or given a low limit, the stated reasons are "new account with few transactions" or "insufficient system data, try again later".

**Why it hurts.** Users don't know where they stand, what to do, or how long it will take. Some pointlessly "grind transactions"; others turn to external loan apps.

**What Alune does.** Explains scores using SHAP + clickable evidence, plus **actionable what-if roadmaps** ("pay bills on time for 2 more months and keep balance above 500k VND to qualify for Tier T1").

**Honesty note.** We do not have MoMo's real Điểm Tin Cậy. On the slides we should state: *"Alune demonstrates the explainability layer using its own model. In real integration, this layer sits on top of the existing scoring system."* That way our model is a **vehicle to demonstrate the explainability layer**, not a competitor to Điểm Tin Cậy.

---

### P4. Irregular income, no emergency fund — Frequency 5 · Severity 3 · Moderate evidence (E13)

**Description.** Family allowance of ~3 million VND/month plus irregular part-time earnings. Rent rose 5–20%. Freshmen run out of money before month-end. This is the **underlying cause** of both P1 and P2.

**What Alune does.** Weekly savings plans, spare-change round-ups, building an emergency fund before term savings, and alerts when "you're spending faster than usual this month".

**Do not over-emphasize.** MoMo already covers much of this (expense categorization, Túi Thần Tài, group funds). Only highlight the bridge to P1–P2: an emergency fund is what prevents students from **panic-borrowing or falling for scams** when cash runs low.

---

### P5. Low financial literacy — Frequency 5 · Severity 2 · Moderate evidence (E14)

Real, but **standalone education doesn't work**: nobody reads a "10 saving tips" article when they urgently need money. Alune teaches **just in time**: explaining "what Group 2 debt means" when the user is about to take an installment plan, or "police never conduct official business by phone" when they are about to transfer money to "prove innocence". The book list (answer.md Section 8) is strictly secondary.

---

### P6. Distrust of AI advice — Frequency ? · Severity ? · **No user evidence yet**

The current plan treats this as a user pain point ("finance chatbots give generic answers and sometimes hallucinate numbers"). In reality, this is a **team assumption**, with no survey data yet. It still matters, but more to **technical judges** than to students: judges will ask "how do you know the AI isn't hallucinating?" Therefore:
- Do not put "AI is untrustworthy" as the #1 user pain point on the slides.
- Position "proof + verifier" as **how Alune makes advice safe**, i.e., in the solution and technical sections.
- Add 1 question to the survey (Section 6) to gather our own data.

---

### Pain points of other stakeholders (for the "Impact Potential" criterion)

| Stakeholder | Pain point | How Alune helps |
|---|---|---|
| Families | They are the ones losing real money in "bắt cóc online" scams; unaware their child is in debt | Intervenes on the student's side before the scam escalates to the family |
| E-wallets & lending partners | Bad debt among young users; scam-handling costs and reputational damage; only seeing "minute 89" | Fewer overextended loans; adds contextual signals to anti-scam systems |
| Universities | Students targeted by university-impersonation scholarship scams; dropouts due to debt | Detects fake-scholarship scripts and points to official aid funds |
| Regulators | Over 8,000 billion VND/year lost to online scams | A preventive layer right at the point of transfer |

---

## 4. Causal Chain: Why Personal Finance and Anti-Scam Belong in One Product

```
Irregular income + no emergency fund (P4) + low financial literacy (P5)
                              │
                              ▼
          MOMENT OF CASH SHORTAGE or URGENT PURCHASE   ◀── Alune steps in here
                 │                            │
                 ▼                            ▼
   Easy borrowing, no affordability   Chasing quick cash: easy-job scams,
   check (P2); opaque limits (P3)     upfront-fee loan apps, fake investments (P1)
                 │                            │
                 ▼                            ▼
   Late payment → CIC record →        Lost money → pressured to borrow more
   even shorter on cash               to "recover" → even shorter on cash
                 └──────────────┬─────────────┘
                                ▼
                 Debt + scam spiral, prolonged stress (E2)
```

**Key message for Slide 2:** *"Students don't hurt because they lack finance apps. They hurt at one specific moment: when they're short on money and have to decide fast. Right then, reckless debt and scams sit side by side as two traps."*

---

## 5. Comparison with What MoMo Already Has

| Capability | What MoMo already has | Gap | Alune |
|---|---|---|---|
| Behavioral scoring | Điểm Tin Cậy (AI, "tens of thousands of factors") | No per-user explanation, no roadmap | **Explainability + what-if** layer with verifiable proof |
| Student credit | Ví Trả Sau up to 20M VND, 0% up to 45 days, Student Pass | No affordability check before use | **Worst-month stress test**, option comparison, willing to say "not yet" |
| Recipient warning | AI green/yellow/red color labels, temporary block on red | Account-based only; ignores transfer reason and messages | **Asks transfer reason + reads messages**, explains scam playbook |
| Anomaly blocking | E.g., "just borrowed, immediately transferred", "rapid large transfer" | Pauses transaction without dialogue | Interactive explanation + legitimate way out |
| Expense management | Auto-categorization, group funds | Disconnected from buying or borrowing decisions | Uses spending data as **evidence** for decisions |
| Savings | Túi Thần Tài (up to 4%/year) | Not tied to a specific purchase goal | Goal-based piggy bank (SNPL) |
| Education | Safety & Security handbook, blog | Detached from the moment of decision | Just-in-time teaching, inside the flow |

**Conclusion:** Alune's value **does not lie in individual blocks** (MoMo already has them all), but in the **assistant layer that connects those blocks at the moment of decision**, with verifiable proof. This also directly answers the judging criterion "Innovation: how it differs from existing solutions".

---

## 6. Unvalidated Assumptions & How to Validate in 2–3 Days

Merge into the Google Form collecting eval questions (answer.md Section 3, owned by Tài), send **immediately on 25–26/11**, target ≥ 50 students outside the team. Add the following questions:

| # | Question | Assumption tested |
|---|---|---|
| Q1 | In the past 6 months, have you used installments or BNPL (e-wallet, e-commerce, card)? | Whether P2 is widespread |
| Q2 | Have you ever paid late or nearly paid late? Why? | P2, P4 |
| Q3 | Did you know being a few days late can be recorded on CIC? | P2, P5 |
| Q4 | Do you have an emergency fund covering 1 month of living expenses? | P4 |
| Q5 | Have you or your friends ever received scam messages or calls? What kind? (multi-select) | Priority order of P1 scenarios |
| Q6 | Have you or someone you know ever lost money to a scam? Roughly how much? | Severity of P1 |
| Q7 | If before transferring money to a stranger, the app asked 1 question "what is this transfer for?", how would you feel: helpful / neutral / annoying? | UX risk of P1 solution |
| Q8 | Would you trust financial advice from an AI? What would make you trust it more? | P6 |
| Q9 | The last time you wanted to buy something over 2 million VND, how did you decide? | P2, real user decision process |
| Q10 | (open-ended) What worries you most about money? | Uncover pain points the team missed |

**Decision thresholds:**
- If > 30% choose "annoying" on Q7, only ask the transfer reason when risk is medium or higher, not on every transfer.
- If < 30% answer yes on Q1, reduce the installment emphasis in the demo and increase focus on anti-scam and savings.
- Survey results (sample size, sampling method) **will be explicitly shown on the slides** as the team's own primary data — evidence most other teams won't have.

Add 3–5 **15-minute interviews** with students who have been scammed or missed a payment, to capture 1 real story (anonymized, with consent) as the hook for Slide 1.

---

## 7. Proposed Changes for Team Sign-Off

| # | Change | Impact | Owner |
|---|---|---|---|
| D1 | Drop the claim "students get N/A from the system and can't borrow" from Slide 2. Replace with "borrowing too easily without knowing your limits" + "moment of cash shortage" | plan.md Sections 2.2 and 8.1 | Tài (slides), Kiên (update plan) |
| D2 | Reposition as: **"assistant at the moment of a money decision"**, complementing existing systems, not a "credit-scoring app" | Slide 3, README, one-liner pitch | Whole team |
| D3 | Keep Credit Readiness technically unchanged, but present it as an **explainability + roadmap layer** | Slide 6, model card page | Tu |
| D4 | Scam Guard: dataset and eval **cover all 6 scenarios in P1**, not just "loan processing fee". Add the "borrow then immediately transfer" signal and the **transfer-reason question** | TU-xx (scam dataset), KI-xx (Scam Guard), TA-xx (transfer screen) | Tu, Kiên, Tài |
| D5 | Persona Chi: switch to the **fake police, "transfer money to prove innocence"** scenario (highest financial loss, directly targeting ages 18–22 per E6). Move "loan processing fee" to the eval suite | plan.md Section 3.2, video script | Tài, Kiên |
| D6 | Slide 1 hook uses metric E1 (50% of victims are students under 22) and MoMo CEO's philosophy quote, with source and date | Slide 1 | Tài |
| D7 | Add the 10 survey questions from Section 6 to the Google Form, send before evening of 26/11 | answer.md Section 3 | Tài |
| D8 | Do not put B−/C-confidence figures (E10–E12) on slides until primary sources are obtained | Slides | Whole team |

**What does NOT change:** architecture, tech stack, proof + verifier, MUST/SHOULD list in answer.md Section 12, feature freeze milestone on 30/11.

**Risk of repositioning:** pitching too close to MoMo's existing products could be seen as "rebuilding what already exists". How to avoid this: always draw a clear line between **what MoMo already has** and **what Alune adds** (table in Section 5), and prove the added value with metrics (grounding rate, per-scenario scam recall, survey results).

---

## Sources Checked (25/11/2026)

**Scams**
- [Tiền Phong 12/05/2026 — 50% of financial scam victims are students under 22](https://tienphong.vn/50-nan-nhan-cua-lua-dao-tai-chinh-la-sinh-vien-duoi-22-tuoi-post1842753.tpo)
- [MoMo 14/05/2026 — Protecting good people from making mistakes](https://www.momo.vn/tin-tuc/thong-cao-bao-chi/cach-lam-khac-biet-de-bao-ve-nguoi-dung-so-tu-8721)
- [MoMo — Safety & Security Bulletin #1, Q2/2026](https://www.momo.vn/an-toan-bao-mat/ban-tin-so-1)
- [MoMo — Receiver Label, color labels before transferring money](https://www.momo.vn/blog/nhan-nguoi-nhan-c198dt2858)
- [MoMo — AI warnings for recipient accounts](https://www.momo.vn/tin-tuc/thong-bao/an-tam-giao-dich-voi-2-tinh-nang-an-toan-bao-mat-7646)
- [Tuổi Trẻ 07/2025 — Multiple HCMC students fall into "bắt cóc online" trap](https://tuoitre.vn/lien-tiep-sinh-vien-o-tp-hcm-sap-bay-lua-bat-coc-online-20250710135256198.htm)
- [Tuổi Trẻ 08/2025 — How to prevent "bắt cóc online" targeting students](https://tuoitre.vn/cach-nao-ngan-bat-coc-online-hoc-sinh-sinh-vien-20250810234540125.htm)
- [Nhân Dân — Stolen dreams (fake scholarships)](https://nhandan.vn/ocop/nhung-giac-mo-bi-danh-cap-post920522.html)
- [CafeF — Setting scholarship traps to steal money](https://cafef.vn/giang-bay-hoc-bong-de-lua-tien-thu-thap-du-lieu-ca-nhan-188260912101908292.chn)
- [Handbook on Preventing Online Scams (Can Tho University)](https://ssc.ctu.edu.vn/images/upload/2025hd/Cm_nang_Chung_tay_phng_chng_la_o_Online.pdf)
- [Tiền Phong — What students who accidentally borrowed from predatory loan apps should do](https://tienphong.vn/sinh-vien-lo-vay-tien-qua-app-tin-dung-den-can-lam-gi-de-thoat-bay-post1884486.tpo)

**Credit & MoMo Products**
- [MoMo — Requirements to open Ví Trả Sau](https://www.momo.vn/blog/dieu-kien-mo-vi-tra-sau-la-gi-c116dt2575)
- [MoMo — How to increase Ví Trả Sau credit limit (Điểm Tin Cậy)](https://www.momo.vn/blog/cach-nang-han-muc-vi-tra-sau-momo-c116dt1868)
- [MoMo — Student Pass (10/2024–06/2025 program)](https://www.momo.vn/tin-tuc/khuyen-mai/dac-quyen-momo-student-pass-mien-phi-3-thang-phi-6752)
- [MoMo — Student page](https://momo.vn/sinh-vien)
- [VIB — What is bad debt?](https://www.vib.com.vn/vn/cam-nang/ngan-hang-so/tien-ich-va-trai-nghiem/no-xau-la-gi) · [Home Credit — What is overdue debt?](https://www.homecredit.vn/blog/no-qua-han-la-gi-clx)
- [VietnamFinance 30/08/2026 — Students and the digital credit trap](https://vietnamfinance.vn/sinh-vien-va-bay-tin-dung-so-khoang-trong-kien-thuc-truoc-nguong-cua-cuoc-doi-d148956.html)
- [24hmoney — Buy Now Pay Later: when convenience becomes risk (citing VNPAY)](https://24hmoney.vn/news/mua-truoc-tra-sau-khi-tien-ich-tro-thanh-rui-ro-c4a2681534.html)

**Spending & Financial Literacy**
- [Tiền Phong 11/10/2026 — No emergency fund: what are young people spending on to go broke?](https://tienphong.vn/post-1883913.html)
- [Nhân Dân — Keeping pace amid rising living costs](https://nhandan.vn/giu-nhip-song-trong-vong-xoay-chi-phi-post956875.html)
- [VnExpress — Freshmen hit by spending shock](https://vnexpress.net/tan-sinh-vien-soc-chi-tieu-4523423.html)
- [Brands Vietnam — Cốc Cốc: Decoding students](https://www.brandsvietnam.com/congdong/topic/coc-coc-giai-ma-sinh-vien-the-he-cua-lan-song-tieu-dung-moi)
- [MDPI Sustainability 15(20):14854](https://mdpi.com/2071-1050/15/20/14854) (one of the search results on financial literacy in Vietnam; not yet confirmed as the source study for E14)

**Follow-up needed before putting on slides:** find the primary VNPAY 2025 report (E10); cross-check the SBV (NHNN) circular on debt classification and CIC retention periods (E9); open the primary article for the Ministry of Public Security's "bắt cóc online" figures (E6).
