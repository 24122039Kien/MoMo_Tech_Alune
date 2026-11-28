# Scam detection: LLM vs small model (gemini35lite_full)

- LLM chain (role `scam`): `gemini:gemini-3.5-flash-lite -> template`; answered by {'gemini:gemini-3.5-flash-lite': 673}
- Prompt scam-benchmark v1, temperature 0, JSON schema; no answer (template) counts as "not scam"
- Same sets as the notebook `scam_sms_classic`: SMS test without near-duplicates of train,
  22 Alune scenario messages, scam messages rewritten (no diacritics, teencode, dotted)

## Comparison

| Model | SMS clean: precision / recall | Scenarios: precision / recall | Recall, no diacritics | Recall, teencode | Latency | Cost USD |
|---|---|---|---|---|---|---|
| LLM `gemini35lite_full` | 0.292 / 0.953 | 1.00 / 1.00 | 0.953 | 0.953 | p50 993 ms | 0.219 |
| logreg_char_word_aug (notebook) | 0.787 / 0.897 | 0.86 / 0.92 | 0.885 | 0.897 | 2.242 ms | 0 |
| logreg_char_word_fold_aug (notebook) | 0.750 / 0.923 | 0.86 / 0.92 | 0.923 | 0.923 | 2.276 ms | 0 |

Small-model figures use its high-recall threshold chosen on CV (notebook report).

## LLM per set

| Set | N | Precision | Recall | F1 | False positive rate | No answer | Quotes verbatim | Latency p50 / p95 ms | Cost USD |
|---|---|---|---|---|---|---|---|---|---|
| sms_clean | 504 | 0.292 | 0.953 | 0.448 | 0.4678 | 0 | 0.9964 | 993 / 1330 | 0.1333 |
| scenarios | 22 | 1.000 | 1.000 | 1.000 | 0.0 | 0 | 1.0 | 952 / 1249 | 0.0057 |
| robust_no_diacritics | 85 | 1.000 | 0.953 | 0.976 | None | 0 | 1.0 | 1023 / 1319 | 0.0252 |
| robust_teencode | 85 | 1.000 | 0.953 | 0.976 | None | 0 | 1.0 | 1003 / 1268 | 0.0251 |
| robust_dotted | 85 | 1.000 | 1.000 | 1.000 | None | 0 | 0.8353 | 998 / 1355 | 0.0296 |

Limits: the dataset label 1 is "scam or spam"; the scenarios are only 22 messages written by
the team; one run at temperature 0, so no variance estimate.
