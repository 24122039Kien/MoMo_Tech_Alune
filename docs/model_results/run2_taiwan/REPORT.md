# Taiwan credit default: results

- 30,000 clients, default rate 22.12%; 80/20 stratified split, seed 42
- Sex, marital status and age are not used by any model (fairness table: `fairness.csv`)
- LightGBM probabilities calibrated with isotonic regression on out-of-fold predictions

| Model | Features | Test AUC [95% CI] | PR-AUC | KS | Brier |
|---|---|---|---|---|---|
| logreg_all | 33 | 0.749 [0.734, 0.766] | 0.505 | 0.393 | 0.1420 |
| logreg_portable | 7 | 0.717 [0.701, 0.736] | 0.494 | 0.387 | 0.1442 |
| lgbm_all | 33 | 0.780 [0.767, 0.796] | 0.548 | 0.427 | 0.1343 |
| lgbm_portable_free | 7 | 0.741 [0.726, 0.758] | 0.504 | 0.404 | 0.1387 |
| lgbm_portable | 7 | 0.736 [0.720, 0.753] | 0.502 | 0.405 | 0.1407 |
| scorecard_woe | 6 | 0.724 [0.707, 0.742] | 0.471 | 0.387 | 0.1456 |

- `lgbm_portable` has monotone constraints (risk never falls with more late months, never
  rises with a larger share paid); `lgbm_portable_free` is the same without them.
- `scorecard_woe`: quantile bins, WoE, logistic regression, points (600 = odds 50:1,
  PDO 20). Table: `scorecard.csv`; Information Value per feature in `metrics.json`.
- LightGBM test predictions = mean of the 5 fold models, then isotonic calibration.

## Paired bootstrap of the AUC difference

| A | B | AUC(A) − AUC(B) | 95% CI | p (A not better) |
|---|---|---|---|---|
| lgbm_all | logreg_all | +0.0313 | [+0.0224, +0.0393] | 0.000 |
| lgbm_all | lgbm_portable | +0.0444 | [+0.0339, +0.0538] | 0.000 |
| lgbm_portable | scorecard_woe | +0.0122 | [+0.0074, +0.0174] | 0.000 |
| lgbm_portable | lgbm_portable_free | -0.0053 | [-0.0121, +0.0014] | 0.934 |
| lgbm_portable | logreg_portable | +0.0190 | [+0.0123, +0.0257] | 0.000 |

**Portable** = late months and share of each bill paid: what Alune computes from bill
payments in a wallet. Limits: Taiwan 2005 credit card holders, not Vietnamese students.
