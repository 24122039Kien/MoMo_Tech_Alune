# Scam SMS, classic models: results

- Train 2,394 / test 597; test without near-duplicates of train: 496
  (exact duplicates 56, near-duplicates 101)
- Label 1 = spam or scam (the dataset does not separate them)
- Threshold "high recall" chosen on CV to reach recall ≥ 95%, then applied to test

| Model (clean test) | PR-AUC | Precision@0.5 | Recall@0.5 | F1@0.5 | P / R @ high-recall threshold | ms / message |
|---|---|---|---|---|---|---|
| keyword_rules | – | 0.180 | 0.564 | 0.273 | – | – |
| naive_bayes_word | 0.767 | 0.563 | 0.744 | 0.641 | 0.510 / 0.936 | 1.21 |
| logreg_char_word | 0.867 | 0.648 | 0.897 | 0.753 | 0.731 / 0.872 | 2.586 |
| linear_svm_char_word | 0.846 | 0.651 | 0.910 | 0.759 | 0.739 / 0.872 | 4.546 |

## Alune scenario set (22 messages written by the team, pasted-chat style)

| Model | Precision | Recall | Missed scenarios | False alarms |
|---|---|---|---|---|
| naive_bayes_word | 0.59 | 1.00 | – | family, bill, friends, school, delivery, real_job, app_notice, school, friends |
| logreg_char_word | 0.63 | 0.92 | phishing_bank | family, bill, school, delivery, app_notice, school, friends |
| linear_svm_char_word | 0.60 | 0.92 | phishing_bank | family, bill, school, delivery, real_job, app_notice, school, friends |
| keyword_rules | 1.00 | 0.69 | – | – |

## Robustness: recall on clean-test scam messages rewritten by scammers' tricks

| Model | original | no_diacritics | dotted_words | teencode | no_diacritics+dotted |
|---|---|---|---|---|---|
| naive_bayes_word | 0.936 | 0.795 | 0.897 | 0.936 | 0.821 |
| logreg_char_word | 0.872 | 0.667 | 0.987 | 0.872 | 0.974 |
| linear_svm_char_word | 0.872 | 0.628 | 0.974 | 0.872 | 0.962 |

Chosen for Scam Guard tier 2: **logreg_char_word** (best CV PR-AUC), threshold 0.661.
Exported: `scam_classifier.joblib` (needs scikit-learn 1.6.1) + `scam_classifier_config.json`
(threshold, normalization rules to apply to raw messages in the app).
