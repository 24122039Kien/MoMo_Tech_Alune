Number of forecasts: 120 (3 personas x 8 months x 5 cutoff days). Model: stats/1

| | Result |
|---|---|
| Actual value inside `"7 trên 10"` ("7 out of 10") interval | 79% (target ~70%) |
| Mean error of median (MAPE) | 8.3% |
| Naive baseline 1: spending pace to date | 23.6% |
| Naive baseline 2: median of prior months (only 105 runs with prior months; model on those same runs: 8.2%) | 5.1% |

| Cutoff Day | In Interval | MAPE |
|---|---|---|
| 5 | 92% | 8.7% |
| 10 | 83% | 11.0% |
| 15 | 79% | 7.3% |
| 20 | 62% | 9.4% |
| 25 | 79% | 5.0% |

## lgbm (same 120 runs, same bills)

Number of forecasts: 120 (3 personas x 8 months x 5 cutoff days). Model: lgbm/20261202

| | Result |
|---|---|
| Actual value inside `"7 trên 10"` ("7 out of 10") interval | 82% (target ~70%) |
| Mean error of median (MAPE) | 10.2% |
| Naive baseline 1: spending pace to date | 23.6% |
| Naive baseline 2: median of prior months (only 105 runs with prior months; model on those same runs: 10.2%) | 5.1% |

| Cutoff Day | In Interval | MAPE |
|---|---|---|
| 5 | 92% | 12.4% |
| 10 | 83% | 13.0% |
| 15 | 88% | 9.9% |
| 20 | 67% | 10.2% |
| 25 | 83% | 5.6% |
