# Scam SMS, classic models: results

- Train 2,091 / test 597; test without near-duplicates of train: 495
  (exact duplicates 59, near-duplicates 102)
- Label 1 = spam or scam (the dataset does not separate them)
- Threshold "high recall" chosen on CV to reach recall ≥ 95%, then applied to test

| Model (clean test) | PR-AUC | Precision@0.5 | Recall@0.5 | F1@0.5 | P / R @ high-recall threshold | ms / message |
|---|---|---|---|---|---|---|
| keyword_rules | – | 0.180 | 0.564 | 0.273 | – | – |
| naive_bayes_word | 0.777 | 0.594 | 0.769 | 0.670 | 0.497 / 0.949 | 0.831 |
| logreg_char_word | 0.869 | 0.657 | 0.910 | 0.763 | 0.732 / 0.910 | 1.742 |
| linear_svm_char_word | 0.859 | 0.696 | 0.910 | 0.789 | 0.717 / 0.910 | 3.176 |
| logreg_char_word_aug | 0.886 | 0.688 | 0.962 | 0.802 | 0.787 / 0.897 | 1.776 |
| linear_svm_char_word_aug | 0.864 | 0.800 | 0.923 | 0.857 | 0.807 / 0.910 | 3.247 |
| logreg_char_word_fold | 0.855 | 0.701 | 0.962 | 0.811 | 0.720 / 0.923 | 1.764 |
| logreg_char_word_fold_aug | 0.887 | 0.743 | 0.962 | 0.838 | 0.750 / 0.923 | 1.652 |

## Alune scenario set (22 messages written by the team, pasted-chat style)

| Model | Precision | Recall | Missed scenarios | False alarms |
|---|---|---|---|---|
| naive_bayes_word | 0.59 | 1.00 | – | family, bill, friends, school, delivery, real_job, app_notice, school, friends |
| logreg_char_word | 0.60 | 0.92 | phishing_bank | family, bill, school, delivery, real_job, app_notice, school, friends |
| linear_svm_char_word | 0.60 | 0.92 | phishing_bank | family, bill, school, delivery, real_job, app_notice, school, friends |
| logreg_char_word_aug | 0.86 | 0.92 | phishing_bank | delivery, school |
| linear_svm_char_word_aug | 0.80 | 0.92 | phishing_bank | delivery, school, friends |
| logreg_char_word_fold | 0.67 | 0.92 | phishing_bank | family, school, delivery, app_notice, school, friends |
| logreg_char_word_fold_aug | 0.86 | 0.92 | phishing_bank | delivery, school |
| keyword_rules | 1.00 | 0.69 | – | – |

## Robustness: recall on clean-test scam messages rewritten by scammers' tricks

| Model | original | no_diacritics | dotted_words | teencode | no_diacritics+dotted |
|---|---|---|---|---|---|
| naive_bayes_word | 0.949 | 0.808 | 0.936 | 0.949 | 0.872 |
| logreg_char_word | 0.910 | 0.731 | 0.987 | 0.910 | 0.974 |
| linear_svm_char_word | 0.910 | 0.692 | 0.987 | 0.910 | 0.987 |
| logreg_char_word_aug | 0.897 | 0.885 | 0.987 | 0.897 | 0.987 |
| linear_svm_char_word_aug | 0.910 | 0.897 | 0.987 | 0.910 | 0.974 |
| logreg_char_word_fold | 0.923 | 0.923 | 0.987 | 0.923 | 0.987 |
| logreg_char_word_fold_aug | 0.923 | 0.923 | 0.987 | 0.923 | 0.987 |

Chosen for Scam Guard tier 2: **logreg_char_word_fold_aug** (CV PR-AUC within 0.002 of the best, diacritic-free preferred), threshold 0.582.
Exported: `scam_classifier.joblib` (needs scikit-learn 1.6.1) + `scam_classifier_config.json`
(threshold, normalization rules to apply to raw messages in the app).
