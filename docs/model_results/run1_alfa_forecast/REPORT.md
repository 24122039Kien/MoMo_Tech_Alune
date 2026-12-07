# Spend forecast on Alfa (test set, user-level split)

Version 20261202. 197911 users, 2328396 samples. Unit: spend per day / the user's own mean daily spend.

| Horizon | Method | Pinball (mean of 3) | Coverage 15–85 | MAPE (y≥0.1) | WAPE |
|---|---|---|---|---|---|
| 3 | lgbm | 0.4090 | 76% | 69.4% | 83.1% |
| 3 | boot_weeks | 0.4442 | 77% | 72.7% | 87.6% |
| 3 | naive_usual | 0.5383 (q50 only) | – | 71.7% | 86.6% |
| 3 | naive_pace | 0.6315 (q50 only) | – | 94.8% | 101.6% |
| 7 | lgbm | 0.3635 | 71% | 68.4% | 73.7% |
| 7 | boot_weeks | 0.3968 | 69% | 72.3% | 78.1% |
| 7 | naive_usual | 0.4960 (q50 only) | – | 71.8% | 77.7% |
| 7 | naive_pace | 0.5565 (q50 only) | – | 93.0% | 87.2% |
| 14 | lgbm | 0.3266 | 71% | 65.3% | 65.2% |
| 14 | boot_weeks | 0.3598 | 61% | 68.4% | 69.0% |
| 14 | naive_usual | 0.4506 (q50 only) | – | 68.3% | 68.9% |
| 14 | naive_pace | 0.4806 (q50 only) | – | 83.2% | 73.5% |
| 30 | lgbm | 0.3013 | 71% | 61.1% | 57.8% |
| 30 | boot_weeks | 0.3443 | 49% | 63.3% | 61.3% |
| 30 | naive_usual | 0.4200 (q50 only) | – | 63.9% | 61.5% |
| 30 | naive_pace | 0.4233 (q50 only) | – | 69.7% | 62.0% |

Paired bootstrap, h=30, WAPE lgbm − baseline (95% CI, points): {'vs_usual': [-4.02, -3.75, -3.49], 'vs_pace': [-4.46, -4.24, -4.03]}

Feature importance (gain, q50):

```
horizon            0.401
rate_28            0.292
cycle_ahead        0.065
active_28          0.060
median_day         0.057
rate_7             0.034
week_cv            0.024
rate_14            0.019
since_income       0.016
max_day_28         0.009
history_share      0.008
top_category_28    0.007
trend_28           0.006
income_ahead       0.002
```
