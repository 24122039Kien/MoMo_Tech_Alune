# Which Models Run in the App, and Why (29/11/2026)

Enabled via `ML_IMPL=real`. Code is in `backend/alune/ml/toolbox.py` and `backend/alune/ml/scoring/credit.py`.

## Credit Scoring

| Step | Decided By | Details |
|---|---|---|
| Features | Code | 6 behavioral features (`ml/features/core.py`) and 7 bill-payment features, each paired with the transactions that produced it |
| Delinquency probability | Taiwan `lgbm_portable` model (5-fold, monotone, isotonic) | Uses bill-payment history only |
| Score | Taiwan Scorecard (WoE) | `scorecard_points` |
| Tier | Rules (`credit.py`) | T1 when all 3 responsible-lending conditions are met **and** probability ≤ 22.1% (default rate of the Taiwan dataset). T2 requires installment repayment history on Alune, which no persona has yet |

The three conditions: part-time income in at least 5/6 months; at most 1/6 months with spending exceeding income; at most 1 late bill.

| Persona | Tier | Probability | Score | Reason |
|---|---|---|---|---|
| An | T1 | 10.7% | 554 | Meets all 3 conditions, zero late-payment months |
| Bình | T0 | 17.1% | 538 | 4/6 months with income, 2/6 months spending over income; 1 late-payment month |
| Chi | T1 | 10.7% | 554 | Same as An. Installments are still blocked if they exceed 30% of minimum monthly income |

## Why the Alfa Model Is Not Used in the App

The portable Alfa model (AUC 0.702 on Alfa data) gives all three personas nearly **the exact same probability** (1.28–1.31%):

- Its 16 features only measure **transaction cadence and timing** (frequency, inter-transaction gaps, hour of day). The three personas were generated with the same cadence, so the model sees no difference.
- What actually distinguishes the three personas (regular vs. irregular income, overspending, late bill payments) is **not present** in those 16 features.
- `amnt_cv` for all three falls **outside the training range** (around 2.0–2.9, while the model only saw up to 1.58): an Alune wallet contains both inflows and outflows, whereas Alfa is card transactions.

The Alfa results remain valuable for the report (GRU learning from raw sequences matches LightGBM), but are not used for tier assignment. The 16-feature computation code remains in `ml/features/portable.py` so it can be re-evaluated once real wallet data is available.

## Limitations That Must Be Stated Clearly

- The Taiwan model was trained on Taiwanese credit card holders from 2005, so its probability is a **ranking signal**, not the true default probability of Vietnamese students. The `ev_score` evidence explicitly states this.
- Taiwan measures delinquency in **months**, whereas Alune counts even a few days late as one late month, making it stricter than the training data.
- Alune bills are either paid in full or unpaid, so the three payment-ratio features are almost always equal to 1. The model differentiates mainly via the number of late-payment months.
- The 5/6, 1/6, and 1-bill thresholds are **policy rules set by the team**, not learned from data.
- `what_if` holds probability constant: the roadmap changes tier by satisfying the policy conditions, while the model's inputs only change when new bills arrive.
