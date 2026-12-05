# EDA: Model Training Data (28/11/2026)

> Conducted after Run 1 (`run1_taiwan`, `run1_scam_classic`) to explain the results and fix the notebooks before Run 2.
> Datasets were downloaded to a temporary directory for analysis and then deleted (not committed to the repo). EDA on Alfa (parquet) was not run locally because Windows blocked the parquet reader library; the Alfa figures below come from the `SMOKE` log on Kaggle.

## 1. Vietnamese Scam SMS Dataset (2,991 messages, CC BY 4.0)

### Findings

| # | Finding | Numbers | Consequence |
|---|---|---|---|
| S1 | **"Normal" messages are almost exclusively carrier and bank notices** (data promos, OTPs, notifications) | Only ~11% of normal messages look like personal chat (≥ 3 casual words such as *mình, bạn, nha, nhé*) | The model has never seen normal personal chat → **false-positives on 7/9 benign chat messages** in the Alune scenario suite |
| S2 | **Diacritics vs. no diacritics acts as a "shortcut"** | 70% of scam messages have diacritics, vs. only 39% of normal messages | The model learns "no diacritics = safe" → stripping diacritics drops recall from 0.87 to 0.67 |
| S3 | **Carrier prefixes act as a "shortcut"** | `[TB]` appears in 19.7% of normal messages vs. 0.1% of scams; `[DATE]` 24.6% vs. 1%; `(QC)` 8.4% vs. 0.1% | Alune chat messages lack these prefixes → the model loses a familiar signal |
| S4 | **Labels coincide with collection periods** | August 2026: 627 messages, 100% normal; May 2026: 90% scam | The two classes were collected in different batches → the model may learn "batch style" instead of actual content |
| S5 | **Scam messages contain many junk/obfuscated strings** (`"c0 g4i live sTre4m…"`) | Common across the 15 sampled messages | The model learns "weird text = scam" → inserting dots actually *increases* recall to 0.99: **not genuine robustness** |
| S6 | **Duplicates** | 547 exact duplicates (none with conflicting labels); test set has 101 near-duplicates of train | CV and test metrics are overly optimistic if unfiltered |
| S7 | Legitimate loan ads (e.g., loans via licensed apps) are labeled **normal** | Observed in samples | Label 1 means "scam or spam", not simply "mentions a loan" |
| S8 | Distinctive words | Normal: `data, viettel, soan, km, tb, qc`; Scam: `stk, ctv, zalo, telegram, duyet, gap, rut, nop, vip` | Scam terms make sense; normal terms are pure telco jargon |

### Fixes Applied in `scam_sms_classic` (Run 2)

- Deduplicate training messages before CV (S6).
- Strip carrier prefixes `[TB] (QC) [DATE] [TIME]` before training and scoring (S3).
- Add a `_fold` model that strips diacritics inside the vectorizer (`strip_accents`) so diacritics are no longer a signal (S2).
- Add an `_aug` model: diacritic-stripped copies + 52 chat-style messages (S1). These messages are AI-generated and **must be disclosed in the README**.
- Evaluate on the Alune scenario suite and robustness suite, while interpreting the "dot insertion" result cautiously (S5).

### Conclusion

This SMS dataset is **suitable for detecting SMS-style scam messages**, but **insufficient to decide whether a chat message is safe**: the "normal" class does not represent everyday student chat. No matter how much we clean it, a model trained on this dataset should only serve as an auxiliary layer (see Section 4).

## 2. Taiwan (30,000 customers, CC BY 4.0)

| # | Finding | Numbers | Consequence |
|---|---|---|---|
| T1 | No missing values, 22.1% default rate | | Clean dataset, large enough for logistic regression and LightGBM |
| T2 | **Undocumented category codes** | `EDUCATION` 0, 5, 6 (465 rows); `MARRIAGE` 0 (54 rows) | Merge `EDUCATION` 0, 5, 6 into group 4 ("other") |
| T3 | **1-month delay code only appears in the most recent month** | `PAY_1 = 1` is 12.3%; `PAY_2` through `PAY_6` are ~0% | Known encoding quirk of this dataset: "months delayed" is shifted across months. Document under limitations |
| T4 | **Risk increases monotonically with months late** | 0 months: 11.7% → 6 months: 70.3% default | Supports monotonic constraints and scorecard design |
| T5 | **Risk decreases monotonically with bill payment ratio** | Paid < 2%: 66.8% default; paid in full: 14% | Same as T4 |
| T6 | **Two nearly identical features** | `n_late_months` and `max_delay`: Spearman correlation 0.98; `pay_ratio_mean` and `n_full_pay`: 0.85 | **Root cause of inverted scorecard coefficients in Run 1** → drop `max_delay` from the portable feature set |
| T7 | Credit utilization has a U-shaped relationship | Unused (≤ 0): 24.7% default; 0–30% used: 16.9%; > 100%: 30.1% | Do not enforce monotonicity on this feature |
| T8 | Most customers only pay the minimum | Median payment ratio 6.6% | Differs from student e-wallets (bills are usually paid in full): another domain shift |
| T9 | **Few young borrowers** | Ages 21–79, only 12.9% ≤ 25 | Alune's target users are underrepresented in the training data |

## 3. Alfa (from the Kaggle `SMOKE` log)

- 2 files contain **45,643 applications**, so the full dataset is roughly **1.1 million applications**. The Hugging Face page only displays a subset.
- Default rate is **2.72%**. Strongly imbalanced, so report PR-AUC (random baseline is 0.027).
- Median **150 transactions** per application. Hours 0–23, days before application 1–359. Verified 100% `app_id` match.
- 4 loan products: 17,624 / 17,701 / 6,692 / 3,626 applications.
- `SMOKE`: full features AUC 0.733–0.738; portable features 0.64–0.67. LightGBM does not yet beat logistic regression on small data.
- Still needed: distribution of normalized amounts (to see if `amnt_cv` is meaningful) and default rate by product. Will add an EDA cell to the Alfa notebook.

## 4. With so little data, aren't the models weak compared to an API LLM?

> **Update 29/11:** measured. The production design and numbers are in `SCAM_GUARD.md`; the scam reasoning below was the pre-measurement hypothesis.

**Credit scoring: use an ML model, not an LLM.**
- The data is not small at all: 30k rows in Taiwan, ~1.1M applications in Alfa.
- LLMs are ill-suited for credit scoring:
  - The same profile can yield different outputs across calls.
  - Probabilities cannot be calibrated.
  - Decisions cannot be explained numerically.
  - Fairness is difficult to audit and prove.
- ML models provide AUC, calibration, SHAP, and point scorecards — exactly what the credit industry and judges expect.
- **The real weakness is domain shift**, not data volume: Taiwan and Russia vs. Vietnamese university students.

**Scam detection: LLM as the primary layer, small model as an auxiliary layer.**
- 2,400 SMS messages written in telco style are too small and too skewed to decide whether a chat message is safe (Section 1).
- An LLM understands Vietnamese context and recognizes novel scam scripts it has never seen before.
- However, LLMs cost money, have higher latency, and can go down, so the other layers are still necessary:

| Layer | Role | Why |
|---|---|---|
| 1. Rules | Immediately block high-certainty signals (upfront fee before disbursement, OTP requests, reported-account threats) | High precision, zero cost, explainable, works even when the LLM is down |
| 2. Small model (TF-IDF) | Fast filter, computes a "suspicion" score to decide whether to call the LLM; fallback when the LLM is down | Under 3 ms per message, runs offline |
| 3. LLM | **Primary decision** for uncertain messages: scam category and verbatim red-flag quotes | Understands context, generalizes well |

**Measure, don't guess:** run the LLM (via gateway) on the **exact same test sets**: deduplicated SMS test set, Alune scenario suite, and robustness suite. Compare precision, recall, cost, and latency against the small model. This comparison table will be strong evidence for the architecture slide. Requires an API key, so run it locally via `backend/eval/`, not on Kaggle.
