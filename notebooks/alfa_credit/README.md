# Alfa credit model: Kaggle notebooks

Data: [mllab/alfa_ct](https://huggingface.co/datasets/mllab/alfa_ct): card transaction histories of Alfa-Bank clients before a loan, with a default flag. **CC BY 4.0**, 50 parquet shards, 8.27 GB. Two shards hold 45,643 applications (default rate 2.7%), so the full set is about **1.1 million** applications (the 130,700 on the Hugging Face viewer is only part of it). The data is never committed to this repository; each notebook downloads it.

| Notebook | Runs on | What it trains | Main output |
|---|---|---|---|
| `alfa_lgbm.ipynb` | CPU | Logistic regression and LightGBM on 157 features per application. A second model on the **portable** features only (timing, frequency, regularity: what Alune can compute from a wallet) | `alune_alfa_output.zip` |
| `alfa_sequence.ipynb` | GPU T4 ×2 | BiGRU and Transformer on the last 256 transactions, 3 seeds each queued over the 2 GPUs, early stopping, ensemble | `alune_alfa_sequence_output.zip` |

Both use the same train/test split (app_ids sorted, stratified, seed 42), so their test metrics are comparable. The two notebooks do not depend on each other and can run at the same time.

The feature step also exists as a PySpark job, checked against the numpy version: see [SPARK.md](SPARK.md).

## Run on Kaggle

1. Kaggle → **Create → New Notebook → File → Import Notebook**, choose the `.ipynb`.
2. Right panel → **Settings**:
   - **Internet: On**. The first time, Kaggle asks to verify a phone number.
   - Accelerator: **None** for `alfa_lgbm`, **GPU T4 x2** for `alfa_sequence`.
3. Leave `SMOKE = True` (first code cell) and **Run All**. This runs 2 shards in about 5–10 minutes.
4. Check the **Schema checks** cell (notebook 1) and the log. The asserts stop the run if the data does not look like the dataset card describes.
5. Set `SMOKE = False`, then **Save Version → Save & Run All (Commit)**. The run continues in the background, so you can close the tab.
6. When it finishes: open the version → **Output** tab → download the zip. Send it back to be wired into the app (`backend/alune/ml/artifacts/`).

## Outputs

**Notebook 1**

| File | Content |
|---|---|
| `REPORT.md` | Table for the slides: AUC with 95% CI, PR-AUC, KS, Brier |
| `metrics.json` | Every metric, calibration table, config, library versions |
| `lgbm_portable.txt`, `_calibrator.json`, `_features.json` | **Model the app loads**: LightGBM text model, isotonic calibration thresholds, feature order |
| `lgbm_all.*` | Reference model on every feature |
| `*_feature_importance.csv`, `logreg_*_coefficients.csv` | Mean absolute contribution (SHAP-style, from LightGBM), gain, coefficients |
| `roc_pr.png`, `calibration.png`, `feature_contributions.png` | Plots |
| `test_predictions.parquet`, `oof_predictions.parquet`, `test_app_ids.csv` | Predictions |
| `features.parquet`, `run_log.txt` | Feature table, full log |

**Notebook 2:** `REPORT_seq.md`, `summary.json`, per run `{arch}_seed{n}_metrics.json`, `_val_/_test_predictions.parquet`, `_state.pt`, `_train.log`, and `ensemble_{val,test}_predictions.parquet`.

## Checked before upload

- The feature functions (`featurize_arrays`) and the sequence cutting (`last_transactions`) were run on synthetic data with the same layout, and compared with a pandas groupby: they match.
- Every cell and the embedded training script compile.
- **Not tested on the real data or on Kaggle.** This is why the SMOKE run comes first.

## Rebuild the .ipynb after editing the .py

```
python notebooks/build_ipynb.py
```

The `.py` files are the source; the `.ipynb` files are generated from them.
