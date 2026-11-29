# Scam Guard: the whole pipeline

LLM verdicts: gemini-3.5-flash-lite, from the benchmark cache (28/11). How the verdict
raises the risk was chosen on a training sample (`scam_policy.md`).

## Test split without near-duplicates (504 messages, 85 scam or spam)

| Situation | High alert: precision / recall / false positive rate | Medium or high: precision / recall / false positive rate |
|---|---|---|
| rules only | 0.963 / 0.306 / 0.0024 | 0.789 / 0.529 / 0.0286 |
| rules + LLM | 0.772 / 0.835 / 0.0501 | 0.577 / 0.835 / 0.1241 |
| rules + small model (LLM down) | 0.963 / 0.306 / 0.0024 | 0.704 / 0.953 / 0.0811 |

## 22 Alune scenarios (13 scams)

| Situation | High alert: precision / recall / false positive rate | Medium or high: precision / recall / false positive rate |
|---|---|---|
| rules only | 1.000 / 0.538 / 0.0 | 0.917 / 0.846 / 0.1111 |
| rules + LLM | 1.000 / 1.000 / 0.0 | 0.929 / 1.000 / 0.1111 |
| rules + small model (LLM down) | 1.000 / 0.538 / 0.0 | 0.800 / 0.923 / 0.3333 |

Limits: label 1 of the dataset is "scam or spam"; the scenarios are few and written by the
team; the test split was looked at before (rules and LLM measured on it separately), so
these are not fully blind numbers; the cached verdicts saw the scenarios' account numbers,
which the app now masks.
