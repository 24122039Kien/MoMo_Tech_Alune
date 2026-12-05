# Alune Project Overview

**Alune** is an AI-powered personal finance and payment assistant for students, running on top of a simulated e-wallet. The project is being developed for **MoMo Tech Contest 2026**, combining two themes: **AI Assistant (Payments & Finance)** and **Anti-Scam**.

> **Current status note:** The source code in the repository is currently at the **baseline** stage (a monorepo skeleton with the full `schemas.py` API contract, the `/api/health` endpoint, and a basic Next.js UI). The architecture and detailed flows below are compiled from the team's design documents (`plan_and_report/plan.md` and `plan_and_report/implementation_plan.md`).

---

## 1. Project Purpose

Students (aged 18–23) are a user group with a high frequency of e-wallet usage, but they usually have no fixed income and no credit history (traditional banking systems typically return "N/A"). This leads to four major problems:

1. **Spending decisions driven by emotion:** They do not know exactly how much they can afford when they want to make a large purchase (laptop, phone, tuition...), which easily leads to cash-flow imbalance.
2. **Rejected without knowing how to improve:** Traditional scoring systems only return "approved" or "rejected" like a black box, giving users no concrete roadmap to meet the requirements.
3. **Lack of trust in financial chatbots:** Typical AI assistants often answer vaguely or speculate/fabricate figures, so users do not dare to trust them for financial decisions.
4. **Easily becoming scam targets when short of money:** When they urgently need money, students easily fall into the traps of loan apps demanding "application/disbursement fees", easy-high-paying jobs, or fake shops.

**Alune's goals:**
- Build a financial assistant that **dares to say "yes", "not yet", or "don't"** instead of encouraging borrowing at all costs.
- **Evidence-first (every claim is backed by evidence):** Every figure and recommendation is tied to real transactions or metrics so users can verify them themselves.
- **Don't reject, negotiate:** When a user is not yet eligible, the assistant does not simply refuse but proposes alternatives (saving first — *Save-Now-Pay-Later*) and a concrete improvement roadmap (*What-if*).
- **Proactive protection:** Integrate an anti-scam shield (**Scam Guard**) directly into the money transfer flow and advise on safe financial exits.

---

## 2. Architecture Overview

The project is organized as a monorepo with 2 main parts (communicating via REST API, with the data contract synchronized from `backend/alune/schemas.py` to `web/lib/types.gen.ts`):

- **Frontend (`web/`):** Next.js 16 + TypeScript + Tailwind CSS (mobile-first PWA approach), displaying the simulated wallet, the chat panel with the assistant, interactive evidence cards, a payment option comparison table, and scam alerts.
- **Backend (`backend/`):** FastAPI (Python 3.12) combined with:
  - **ML & Scoring (`alune/ml/`):** Generates synthetic data (5,000 virtual students), extracts 25–35 behavioral features along with lists of `tx_ids`, performs credit scoring (Rule Scorecard + LightGBM + TreeSHAP), and finds *What-if* roadmaps.
  - **Domain Logic (`alune/domain/plan.py`):** Calculates payment options and cash flow in pure code (the LLM does not do any calculation itself).
  - **LLM Orchestrator & Evidence Verifier (`alune/llm/`):** Coordinates tool calling and re-verifies all figures and decisions in the LLM's answers.
  - **Scam Guard (`alune/scam/`):** Detects scam signals in 2 layers (Rules + LLM Classifier).

---

## 3. Detailed Flows

### 3.1. Overall Data Processing and Response Architecture

```mermaid
flowchart TD
    U["User / Judges (Web UI)"] -->|"1. Choose a Persona or send a request"| API["FastAPI Backend + Session Overlay"]
    
    API -->|"Chat / Shopping advice"| LLM["LLM Orchestrator (Tool Calling)"]
    API -->|"Transfer money / Check message"| SG["Scam Guard (Layer 1: Rules + Layer 2: LLM)"]
    
    LLM -->|"Call tools"| ML["ML Service (Features, Scoring, SHAP, What-if)"]
    LLM -->|"Call tools"| PLAN["Plan Calculator (Pure code)"]
    LLM -->|"Call tools"| SG
    
    ML -->|"Data + evidence_id"| LLM
    PLAN -->|"Options + cash flow + evidence_id"| LLM
    
    LLM -->|"Structured JSON (answer_blocks + evidence_ids)"| VER["Evidence Verifier (Verify figures & decisions)"]
    VER -->|"Mismatch / Missing evidence"| LLM
    VER -->|"Valid"| UI["Return to UI: Answer + Evidence cards + Charts"]
    SG -->|"High risk"| BLOCK["Soft block + Quoted warning + Safe suggestions"]
```

### 3.2. Main Business Flows

#### Flow 1: Initializing a Trial Session (Persona & Session Overlay)
1. The user opens the app and chooses one of the sample student personas (for example: **An** — steady part-time income; **Bình** — irregular income, volatile spending; **Chi** — urgently needs money and receives a scam loan message).
2. The backend issues a `session_token` via `POST /api/session`.
3. Every action that occurs during the trial (money transfers, piggy bank top-ups) is stored in a separate per-session overlay (`session_events`) and does not change the persona's original data. As a result, multiple people can try the same persona in parallel without affecting one another, and the state can be reset at any time via `/api/session/reset`.

#### Flow 2: Credit Readiness Scoring & What-if Roadmap
1. The system aggregates features from the wallet transaction history (income rhythm, **lowest-income month**, essential spending ratio, spending volatility, on-time bill payment history, piggy bank top-up rhythm, P2P transactions...). Each feature is stored along with the list of contributing `tx_ids`.
2. The scoring model (transparent rule Scorecard + probability-calibrated LightGBM) ranks the user into tiers **T0** (saving only), **T1** (small limit of 1–3 million) or **T2** (3–8 million).
3. **TreeSHAP** extracts the top 3 positive factors and top 3 negative factors, and turns them into Vietnamese explanations accompanied by `evidence_id`.
4. If the user is in a low tier, the **What-if** algorithm finds the smallest change in the factors the user can adjust on their own (for example: saving more each week, paying bills on time for N months) to produce a roadmap for moving up a tier.

#### Flow 3: Shopping Advice & Evidence Verification (Chat + Evidence Verifier)
1. The user asks a natural question (for example: *"Mình muốn mua laptop 15 triệu, trả góp được không?"* (I want to buy a 15-million laptop, can I pay in installments?)).
2. The **LLM Orchestrator** calls internal tools (`score_user`, `plan_purchase`, `what_if`, `get_transactions`...).
3. The **Plan Calculator** checks eligibility from the scoring result and calculates affordability based on a safety principle: *the monthly payment must not exceed a threshold % of the income of the lowest month within the last 6 months*. From this it generates the valid options (`pay_now`, `snpl`, `installment`, `wait`) along with a projected cash-flow table.
4. The LLM composes the answer as structured JSON, attaching an `evidence_id` to each content block (`answer_blocks`).
5. The **Evidence Verifier** (run in code) checks:
   - Every monetary amount, percentage, and time period in the text must match the data in the corresponding `evidence`.
   - The recommendation (`recommendation.type`) must match the decision computed by code (`decision.status`), preventing the LLM from changing the decision on its own.
   - If there is a violation, the system asks the LLM to regenerate; if it is still wrong, it removes the unsupported block or switches to a fallback template.
6. The UI displays the answer with evidence chips; when the user taps a chip, it opens the list of original transactions that produced that conclusion.

#### Flow 4: Anti-Scam Shield in the Money Transfer Flow (Scam Guard)
1. When the user makes a money transfer (`POST /api/transfer`) or pastes a suspicious message/information into `POST /api/scam/check`, the data passes through 2 layers of checks:
   - **Layer 1 (Rules):** Checks quick signals such as a first-time recipient combined with an unusually large amount, an account on the reported list, sensitive keywords (*"phí hồ sơ"* (application fee), *"phí giải ngân"* (disbursement fee), *"việc nhẹ lương cao"* (easy job, high pay)...), and an urgent-pressure context.
   - **Layer 2 (LLM Classifier):** Classifies the scam scenario (`advance_fee_loan`, `job_scam`, `fake_shop`...) and is required to quote the verbatim passage of the input text (`quote`) as evidence (code automatically discards signals if the `quote` is not a verbatim substring).
2. If the risk level is **high** and the user has not confirmed the warning, the transfer API returns a `409` code along with the analysis result so the UI can perform a **soft block** (showing the warning, the quoted signals, and a confirmation countdown).
3. Right after the warning, the system suggests safe alternative options (`safe_alternatives`) such as opening a legitimate savings plan or contacting relatives/a hotline.

---

## 4. Core Domain Terminology (Fintech, AI & Anti-Fraud)

Standard domain terms used in technical documents, defense slides, and communication with the expert panel (CTO / Head of AI & Data):

### 4.1. Credit Risk & Digital Lending
- **Thin-file / Credit Invisible:** Users who have little or no data at traditional credit bureaus (CIC), usually returned as "N/A" by legacy systems.
- **Alternative Credit Scoring:** Credit scoring based on digital behavioral data (e-wallet cash flow, bill payment history, saving rhythm).
- **Probability of Default (PD) & Probability Calibration:** Calibrated default probability (Isotonic / Platt scaling) so that the score reflects the true risk probability.
- **Graduated Credit Ladder:** A tiered limit-granting mechanism (T0 → T1 → T2), expanding gradually based on proven behavioral discipline.
- **Affordability & Worst-Month DTI (Debt-to-Income):** Assesses the ratio of debt obligations to income; Alune applies a conservative standard based on the **lowest-income month** instead of the average.
- **Save-Now-Pay-Later (SNPL) & Responsible Lending:** A model of saving before spending and lending responsibly, prioritizing cash-flow safety for young people.
- **Champion–Challenger Framework:** An architecture that runs a transparent baseline model (Rule Scorecard) and a machine learning model (LightGBM) in parallel to control *domain shift* risk.

### 4.2. Explainable AI (XAI) & Machine Learning
- **TreeSHAP (SHapley Additive exPlanations):** Quantitatively explains the local contribution of each behavioral feature to the scoring result.
- **Counterfactual Explanations (What-if Analysis):** Counterfactual analysis — finds the smallest change in variables the user controls (*actionable features*) to raise the credit tier.
- **AUC-ROC, KS Statistic & Brier Score:** A set of credit risk model evaluation metrics: the ability to separate good/bad groups (AUC, Kolmogorov–Smirnov) and the accuracy of predicted probabilities (Brier).
- **Model Card:** A model transparency document (data sources, scope of application, metrics, limitations, and biases).

### 4.3. AI Engineering & Guardrails (LLM Engineering & Control)
- **Deterministic Tool Calling:** Completely separates financial calculation into pure code; the LLM only acts as the coordinator (*Orchestrator*) and expresses results in natural language.
- **Evidence Grounding & Hallucination Guardrails (Verifier):** A mandatory post-check mechanism requiring every figure and decision from the LLM to match the original data (`evidence_id`), measured by the **Grounding Rate**.
- **Human-in-the-Loop (HITL) / Action Gating:** A control gate (`interrupt`) that forces the user to explicitly confirm before any action that changes monetary state.
- **Circuit Breaker & Graceful Degradation:** A circuit-breaking mechanism when the LLM provider fails or exceeds budget, automatically switching to a fallback chain and ending with a *fallback template*.

### 4.4. Anti-Fraud & Privacy
- **Advance-Fee Fraud & Smishing:** Scam scenarios that charge a fee before disbursement ("phí hồ sơ" (application fee)) and scams via text messages (SMS phishing).
- **Defense-in-Depth (Hybrid Rule + Classifier):** Multi-layer defense combining deterministic rules (keywords, blacklists, transaction anomalies) and a semantic classifier (PhoBERT ONNX / LLM).
- **Inline Friction / Soft-Block:** Intervening directly in the money transfer flow with deliberate delay (warning countdown + verbatim quotes of the signals) to break the victim's sense of urgency.
- **Privacy by Design (PII Masking & Pseudonymization):** Masking/anonymizing personally identifiable information before logging or sending it to an external LLM.

### 4.5. Practical Benefits of Standardizing These Terms
- **Technically and product-wise:**
  - *Clear separation of responsibilities:* The concepts `Deterministic Tool Calling`, `Evidence Grounding`, and `Worst-Month DTI` help the engineering team settle on the principle that **code calculates, the LLM only expresses**, eliminating the risk of AI fabricating financial figures.
  - *Operational risk control:* `Champion–Challenger`, `Circuit Breaker`, and `HITL Action Gating` ensure the system always has a fallback when the model or LLM fails, and never executes money transactions on its own.
  - *In-depth user protection:* `Graduated Credit Ladder`, `SNPL`, and `Inline Friction` turn the system from a passive "approve/reject" tool into a companion assistant that both protects students from bad debt and promptly interrupts scam transactions.
- **In presentations & defense before the expert panel (CTO / Head of AI & Data):**
  - *Demonstrating deep expertise:* Using the right industry language (PD Calibration, KS/Brier, TreeSHAP, Counterfactual, Domain Shift) helps the judges see this as a well-structured AI/Fintech architecture rather than a thin "AI wrapper".
  - *Showing scientific honesty:* By proactively raising `Domain Shift` and `Model Card`, the team turns the weakness of simulated data into a plus for real-world deployment thinking.

---

## 5. Recommended Configuration

An optimal configuration to ensure stability, low cost, and good latency throughout the judging period:

| Component | Recommended Choice | Rationale |
|---|---|---|
| **Backend & ML Runtime** | **FastAPI (Python 3.12)** + Pydantic v2 | Same language as LightGBM, TreeSHAP, LangGraph; supports `async` while waiting on the LLM and auto-exports `openapi.json` → `types.gen.ts` for Next.js. |
| **Database** | **SQLite** (dev/test) → **PostgreSQL** (deploy) | Switch via `DATABASE_URL` (`backend/alune/config.py`). Postgres avoids file-locking errors (*database locked*) when many judges test in parallel. |
| **Frontend** | **Next.js 16 + React 19 + Tailwind CSS v4** | Deployed on **Vercel** for fast load times and a mobile-first PWA interface. |
| **LLM Orchestrator** | **Fallback chain + Template** (`LLM_CHAIN`) | Configure a chain of multiple providers that **always ends with `template`**, with a limit of `DAILY_BUDGET_USD=5.0` so the app does not crash when quota runs out or the API errors. |
| **Credit Scoring** | **Rule Scorecard + LightGBM + TreeSHAP** | Runs entirely on CPU (< 100ms/user), incurs no LLM cost, and explains each good/bad factor. |
| **Scam Guard** | **Rules (Layer 1) + PhoBERT ONNX / lightweight LLM (Layer 2)** | Rules quickly catch keywords/blacklisted account numbers (0đ). Layer 2 prefers a fine-tuned **PhoBERT** running ONNX on CPU (messages never leave the server), falling back to a lightweight LLM when needed. |
| **Backend Hosting** | **Railway (paid plan)** or **AWS Lightsail/EC2** | Ensures **always on 24/7**, avoiding free-tier sleep while the judges are grading. |

---

## 6. Reference Datasets

Since there is no public dataset of *"Vietnamese student e-wallet transactions with default labels"*, the system uses the real datasets below to train/evaluate models and as distribution anchors for the demo data (with transparent disclosure per the contest rules):

### 6.1. Alternative Credit Scoring & Transaction Behavior
1. **[Home Credit Default Risk](https://www.kaggle.com/competitions/home-credit-default-risk) (Kaggle):** ~307 thousand records, focused on groups with little traditional credit history (*unbanked/thin-file*), with tables of installment history and card balances — used to learn the relationship between on-time payment behavior / debt pressure and default risk.
2. **[Give Me Some Credit](https://www.kaggle.com/competitions/GiveMeSomeCredit) (Kaggle):** ~150 thousand consumer credit records — a classic benchmark for credit utilization, debt-to-income, and delinquency frequency.
3. **[PKDD'99 Czech Financial Dataset (Berka)](https://www.kaggle.com/search?q=PKDD+99+Berka+financial):** Contains 682 loans along with the **full anonymized real account transaction history** — used to compute cash-flow features and to anchor the transaction-rhythm distribution for demo personas.
4. **[Default of Credit Card Clients](https://archive.ics.uci.edu/datasets?search=Default+of+Credit+Card+Clients) (UCI, Taiwan):** 30 thousand credit card records — used to cross-check the performance of the Rule Scorecard and tree models.
5. **[Financial Transactions Dataset: Analytics](https://www.kaggle.com/search?q=Financial+Transactions+Dataset+Analytics) & Sparkov Generated Data (Kaggle):** Detailed transaction data by merchant category (MCC) — used as a reference for designing spending-behavior features.
6. **Reference repos for pipelines & synthetic datasets:**
   - [farhan-ml/alternative-credit-scoring-system](https://github.com/farhan-ml/alternative-credit-scoring-system) (GitHub): Reference architecture for building an alternative credit scoring system for people with little banking history.
   - [JLZml/Credit-Scoring-Data-Sets](https://github.com/JLZml/Credit-Scoring-Data-Sets) (GitHub): A collection of credit scoring datasets with preprocessing scripts.

### 6.2. Scam Guard (Scam & Transaction Fraud Detection)
1. **[PaySim: Synthetic Financial Datasets For Fraud Detection](https://www.kaggle.com/datasets/ealaxi/paysim1) (Kaggle):** A simulated **Mobile Money** (e-wallet / mobile money transfer) transaction dataset with fraud labels — very close to the problem of detecting abnormal transfers in the Alune wallet.
2. **[Vietnamese Spam SMS (Pham & Le-Hong, 2017)](https://github.com/search?q=Vietnamese+Spam+SMS+Le-Hong):** 6,599 Vietnamese messages collected from Viettel and Vinaphone, manually labeled — suitable as a foundation for Vietnamese text classification (the financial scam samples need to be filtered and relabeled with `scam_type`).
3. **[PhishVN](https://data.mendeley.com/research-data/?search=PhishVN) (Mendeley Data):** A set of phishing URLs in Vietnam compiled from the National Cyber Security Center (NCSC) "Tín nhiệm mạng" source — used to identify `phishing_link`.
4. **[UCI SMS Spam Collection](https://archive.ics.uci.edu/datasets?search=SMS+Spam+Collection) (UCI / Kaggle / Hugging Face):** 5,574 English SMS messages (`ham` ~87%, `spam` ~13%) — a standard benchmark for testing the text classification pipeline before applying it to the Vietnamese set.
5. **[Credit Card Fraud Detection](https://www.kaggle.com/search?q=Credit+Card+Fraud+Detection+ULB) (Kaggle - ULB):** 284,807 European card transactions — used as a reference for techniques to handle data imbalance (*class imbalance*) when evaluating fraud models with Precision/Recall/PR-AUC.
