# Taiwan credit default: results

- 30,000 clients, default rate 22.12%; 80/20 stratified split, seed 42
- Sex, marital status and age are not used by any model (fairness table: `fairness.csv`)
- LightGBM probabilities calibrated with isotonic regression on out-of-fold predictions

| Model | Features | Test AUC [95% CI] | PR-AUC | KS | Brier |
|---|---|---|---|---|---|
| logreg_all | 33 | 0.749 [0.734, 0.766] | 0.505 | 0.394 | 0.1420 |
| logreg_portable | 8 | 0.716 [0.699, 0.734] | 0.488 | 0.390 | 0.1435 |
| lgbm_all | 33 | 0.781 [0.769, 0.797] | 0.551 | 0.427 | 0.1343 |
| lgbm_portable_free | 8 | 0.746 [0.731, 0.764] | 0.512 | 0.402 | 0.1386 |
| lgbm_portable | 8 | 0.720 [0.705, 0.736] | 0.422 | 0.397 | 0.1465 |
| scorecard_woe | 8 | 0.711 [0.695, 0.730] | 0.452 | 0.387 | 0.1482 |

- `lgbm_portable` has monotone constraints (risk never falls with more late months, never
  rises with a larger share paid); `lgbm_portable_free` is the same without them.
- `scorecard_woe`: quantile bins, WoE, logistic regression, points (600 = odds 50:1,
  PDO 20). Table: `scorecard.csv`; Information Value per feature in `metrics.json`.
- LightGBM test predictions = mean of the 5 fold models, then isotonic calibration.

## Paired bootstrap of the AUC difference

| A | B | AUC(A) − AUC(B) | 95% CI | p (A not better) |
|---|---|---|---|---|
| lgbm_all | logreg_all | +0.0325 | [+0.0241, +0.0407] | 0.000 |
| lgbm_all | lgbm_portable | +0.0618 | [+0.0526, +0.0700] | 0.000 |
| lgbm_portable | scorecard_woe | +0.0083 | [-0.0012, +0.0170] | 0.046 |
| lgbm_portable | lgbm_portable_free | -0.0268 | [-0.0336, -0.0194] | 1.000 |
| lgbm_portable | logreg_portable | +0.0039 | [-0.0061, +0.0126] | 0.210 |

**Portable** = late months and share of each bill paid: what Alune computes from bill
payments in a wallet. Limits: Taiwan 2005 credit card holders, not Vietnamese students.
