# Scam SMS, PhoBERT: Run 1 (29/11/2026)

> Copied from Kaggle logs (https://www.kaggle.com/code/quinmeei/scam-sms-phobert); zip file not yet available.
> vinai/phobert-base-v2, 4 epochs, max 128 tokens, seeds 42/43/44, pyvi word segmentation, 2x T4 GPUs, 6.9 minutes.
> fit 2,154, validation 240, test 597, deduplicated test 496, scenarios 22.

## Best Seed (Selected by Validation F1), Official Test Set of 597 Messages

| Variant | PR-AUC | P@0.5 | R@0.5 | F1@0.5 | P / R at threshold 0.947 | Size MB | ms/msg (CPU, 2 threads) |
|---|---|---|---|---|---|---|---|
| fp32 GPU | 0.909 | 0.787 | 0.937 | 0.855 | 0.851 / 0.905 | | |
| fp32 CPU | 0.908 | 0.787 | 0.937 | 0.855 | 0.851 / 0.905 | 540.1 | 96.2 |
| int8 CPU | 0.890 | 0.931 | 0.766 | 0.840 | 0.000 / 0.000 | 283.6 | 57.4 |

## 3-Seed Average

| Split | PR-AUC | F1@0.5 | Precision / Recall at High Threshold |
|---|---|---|---|
| test | 0.889 ± 0.018 | 0.871 ± 0.030 | 0.862 / 0.897 |
| deduplicated test | 0.773 ± 0.025 | 0.759 ± 0.051 | 0.736 / 0.803 |
| Alune scenarios | 0.926 ± 0.004 | 0.776 ± 0.012 | 0.680 / 0.872 |

## Comparison with the Small Model (`logreg_char_word_fold_aug`, `run3_scam_classic/`)

| Metric | PhoBERT fp32 | TF-IDF + Logistic |
|---|---|---|
| PR-AUC, test | 0.889 ± 0.018 | 0.956 |
| PR-AUC, deduplicated test | 0.773 ± 0.025 | 0.887 |
| Precision / recall at high threshold, clean test | 0.74 / 0.80 | 0.75 / 0.92 |
| Scenarios: precision / recall at high threshold | 0.68 / 0.87 | 0.86 / 0.92 |
| Size | 540 MB (int8 284 MB) | 2.6 MB |
| CPU latency | 96 ms (int8 57 ms) | ~2 ms |

**Proposed decision: do not deploy PhoBERT in the app**; use the small model as layer 2.

## Limitations of This Run

- Comparison **does not use identical preprocessing**: the PhoBERT notebook did not yet include the post-EDA fixes (stripping carrier prefixes, removing duplicates in train, adding chat-style messages). These results do not prove that PhoBERT is worse in general.
- Validation was split from un-deduplicated train: validation F1 is around 0.99 while clean test F1 is around 0.76. Epoch, seed, and threshold were selected on this optimistic validation set.
- int8 (dynamic quantization, Linear layers only, measured on one seed): PR-AUC drops slightly (0.908 → 0.890) but probabilities shift; threshold 0.947 catches zero messages and recall at 0.5 drops from 0.94 to 0.77. Thresholds must be re-tuned on validation after quantization.
