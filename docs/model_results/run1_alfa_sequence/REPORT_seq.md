# Alfa sequence models: results

- 963,811 applications (50 of 50 shards), default rate 2.76%,
  last 256 transactions, holdout test 192,763, validation 38,552, 2 GPU(s)
- Early stopping on validation AUC (patience 4, max 20 epochs); test used only for reporting

| Model | Seed | Epochs | Val AUC | Test AUC | Test PR-AUC | Test KS | Minutes |
|---|---|---|---|---|---|---|---|
| gru | 42 | 12 | 0.7944 | 0.7787 | 0.1181 | 0.4146 | 108.4 |
| gru | 43 | 9 | 0.7926 | 0.7799 | 0.1197 | 0.4124 | 81.4 |
| gru | 44 | 10 | 0.7888 | 0.7803 | 0.1205 | 0.4126 | 90.4 |
| transformer | 42 | 12 | 0.7778 | 0.7684 | 0.1063 | 0.4016 | 75.3 |
| transformer | 43 | 10 | 0.7756 | 0.7669 | 0.1079 | 0.3960 | 62.3 |
| transformer | 44 | 13 | 0.7807 | 0.7688 | 0.0983 | 0.3967 | 80.8 |

- gru: test AUC 0.7797 ± 0.0008 over 3 seed(s)
- transformer: test AUC 0.7680 ± 0.0010 over 3 seed(s)

## Ensembles (mean probability), holdout test

| Models | Runs | AUC [95% CI] | PR-AUC | KS |
|---|---|---|---|---|
| gru | 3 | 0.7898 [0.7838, 0.7958] | 0.1292 | 0.4341 |
| transformer | 3 | 0.7777 [0.7716, 0.7836] | 0.1126 | 0.4124 |
| all | 6 | 0.7885 [0.7826, 0.7941] | 0.1271 | 0.4334 |

Probabilities are not calibrated (compare AUC / PR-AUC with notebook 1, not Brier).
Runtime so far: 258.1 min.
