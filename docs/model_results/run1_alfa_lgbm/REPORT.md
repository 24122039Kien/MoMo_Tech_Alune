# Alfa credit default: results

- Data: 963,811 applications, 270,450,065 transactions,
  default rate 2.76% (50 of 50 shards)
- Split: 80% train (5-fold CV) / 20% holdout test, stratified, seed 42
- LightGBM probabilities are calibrated with isotonic regression fitted on out-of-fold predictions

| Model | Features | Test AUC [95% CI] | PR-AUC | KS | Brier |
|---|---|---|---|---|---|
| logreg_all | 139 | 0.757 [0.750, 0.762] | 0.101 | 0.380 | 0.0258 |
| logreg_portable | 16 | 0.675 [0.667, 0.682] | 0.063 | 0.269 | 0.0265 |
| lgbm_all | 139 | 0.787 [0.780, 0.793] | 0.127 | 0.423 | 0.0254 |
| lgbm_portable | 16 | 0.702 [0.695, 0.709] | 0.079 | 0.294 | 0.0262 |

Base rate (PR-AUC of a random model): 0.0276

LightGBM test predictions = mean of the 5 fold models, then isotonic calibration.

## Paired bootstrap of the AUC difference

| A | B | AUC(A) − AUC(B) | 95% CI | p (A not better) |
|---|---|---|---|---|
| lgbm_all | logreg_all | +0.0298 | [+0.0262, +0.0331] | 0.000 |
| lgbm_all | lgbm_portable | +0.0845 | [+0.0787, +0.0904] | 0.000 |
| lgbm_portable | logreg_portable | +0.0272 | [+0.0222, +0.0315] | 0.000 |

Possible optimism: the dataset has no client id, so one client with several applications
could appear in both train and test.

**Portable** = features Alune also computes from a wallet (timing, frequency,
regularity). amnt_cv assumes the bank normalized amounts linearly.

Limits: Alfa-Bank clients (Russia), not Vietnamese students; amounts normalized;
category codes have no published meaning.

Runtime: 461.8 min. Environment: {"python": "3.13.18", "platform": "Linux-6.18.55+-x86_64-with-glibc2.39", "cpus": 4, "numpy": "2.1.3", "pandas": "2.3.3", "pyarrow": "23.0.1", "sklearn": "1.6.1", "lightgbm": "4.6.0", "optuna": "5.1.0", "matplotlib": "3.10.0", "huggingface_hub": "1.33.0", "ram_gb": 33.7, "disk_free_gb_tmp": 2698.4, "disk_free_gb_working": 20.9}
