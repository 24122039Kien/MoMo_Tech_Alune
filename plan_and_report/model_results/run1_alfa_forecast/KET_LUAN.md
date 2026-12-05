# Spending Forecast Model (Alfa): Conclusion 03/12/2026

Artifacts: `backend/alune/ml/artifacts/forecast/` (version 20261202, sha256 matches `spend_forecast.json`). Full run on Kaggle CPU, 197,911 users, 2,328,396 samples, train/valid/test split by user.

## On Real Data (Alfa, Test Set, h = 30 Days)

| | LightGBM | Weekly Bootstrap (current app method) | Median of Prior Periods |
|---|---|---|---|
| Pinball loss | 0.301 | 0.344 | 0.420 (q50 only) |
| 15–85 interval coverage (target 70%) | **71%** | 49% | – |
| WAPE | 57.8% | 61.3% | 61.5% |

LightGBM beats the median of prior periods by ~3.75 WAPE points (95% CI [-4.02, -3.49], paired bootstrap by user). The clearest advantage is the prediction interval: weekly bootstrap only covers 49% at h = 30, while the model covers 71%. Error remains high (MAPE 61%): an individual's day-to-day card spending is very noisy.

## On the 3 Demo Personas (120-Run Backtest, `INSIGHTS_backtest_lgbm.md`)

| | stats (currently active) | lgbm |
|---|---|---|
| Inside `"7 trên 10"` ("7 out of 10") interval | 79% | 82% |
| Median MAPE | **8.3%** | 10.2% |
| Median of prior months (105 runs) | 5.1% | 5.1% |

## Decision

`FORECAST_IMPL` **stays `stats`**. Per our documented rule, `lgbm` is only enabled when it is no worse than `stats` on both coverage and MAPE; on the personas, MAPE is worse (10.2% vs. 8.3%). The personas are synthetic, regular, and have fixed bills, so simple statistics fit well; Alfa is real card data and much noisier.

## Limitations to State Honestly

- In Alfa, `amnt` is normalized (p1–p99: 0.18–0.64), not real currency amounts; the model learns in units of "spending relative to that person's own normal," so it proves nothing about VND amounts.
- These are bank customers, not students.
- Therefore `lgbm` is kept as an option toggled via an environment variable (and as proof of the swappable-model architecture), not as the default.
