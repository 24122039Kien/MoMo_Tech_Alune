# KAGGLE RUNS: Model Training Notebook Tracker

> Whoever runs a notebook must **record the link, status, and results in the table below**, then send the output zip file to Tu.
> Source code lives in `.py` files; uploadable `.ipynb` files are generated via `python notebooks/build_ipynb.py`.
> Never put API keys, `kaggle.json`, or raw data into the repo.

## 1. Notebook List

| # | Notebook (file to upload) | Model | Dataset (license) | Accelerator | Estimated Time | Output Zip | Runner | Kaggle Link | Status |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `alfa_credit/alfa_lgbm.ipynb` | Logistic regression, LightGBM (full-feature and portable versions) | Alfa Card Transactions (CC BY 4.0), 8.27 GB | None (CPU) | SMOKE 5–10 min; full ~1–2 hr | `alune_alfa_output.zip` | Tu | https://www.kaggle.com/code/tranngocthanhtu/alfa-lgbm | Full done (29/11, 7.7 hr): results in `run1_alfa_lgbm/`, portable model in `backend/alune/ml/artifacts/alfa/` |
| 2 | `alfa_credit/alfa_sequence.ipynb` | BiGRU + Transformer, 3 seeds each, ensemble | Alfa Card Transactions (CC BY 4.0) | **GPU T4 x2** | SMOKE 3–5 min; full est. 5–10 hr (auto-stops before 10.5 hr) | `alune_alfa_sequence_output.zip` | Tu | https://www.kaggle.com/code/tranngocthanhtu/alfa-sequence-new (old link: alfa-sequence) | Full done (29/11, 4.3 hr): results in `run1_alfa_sequence/` |
| 3 | `taiwan_credit/taiwan_credit.ipynb` | Logistic regression, LightGBM + fairness checks (gender, age, marital status) | UCI Default of Credit Card Clients (CC BY 4.0), 5 MB | None (CPU) | 3–5 min | `alune_taiwan_output.zip` | account chuyenhocielts | https://www.kaggle.com/code/chuyenhocielts/taiwan-credit | Run 2 done (28/11): **usable**, model added to `backend/alune/ml/artifacts/taiwan/` |
| 4 | `scam_sms/scam_sms_classic.ipynb` | Rule, Naive Bayes, Logistic regression, Linear SVM (char + word n-grams) | Vietnamese SMS scam dataset (CC BY 4.0), 2,991 messages | None (CPU) | 2–5 min | `alune_scam_classic_output.zip` | account chuyenhocielts | https://www.kaggle.com/code/chuyenhocielts/scam-sms-classic | Run 3 done (28/11): exported diacritic-stripped variant to `backend/alune/scam/artifacts/` |
| 5 | `scam_sms/scam_sms_phobert.ipynb` | PhoBERT fine-tune, fp32 vs. int8 comparison | Vietnamese SMS scam dataset (CC BY 4.0) | **GPU T4 x2** (1 GPU also works) | 15–25 min | `alune_scam_phobert_output.zip` | account quinmeei | https://www.kaggle.com/code/quinmeei/scam-sms-phobert | Run 1 done (29/11): worse than the small model, not shipped to the app |
| 6 | `alfa_forecast/alfa_forecast.ipynb` | LightGBM quantile (q15/q50/q85) forecasting spending over the next N days, compared against 3 naive baselines | Alfa Card Transactions (CC BY 4.0) | None (CPU) | SMOKE ~5 min; full est. 30–60 min | `alune_forecast_output.zip` | Tu | (Kaggle, 02/12) | Full done (02/12, 197,911 users). Beats weekly bootstrap on interval coverage (71% vs. 49% at 30 days), but persona MAPE is 10.2% vs. 8.3% for stats: keeping `FORECAST_IMPL=stats`. Conclusion: `plan_and_report/model_results/run1_alfa_forecast/KET_LUAN.md` |

**Can run in parallel:** notebooks 1, 3, and 4 use CPU and can run concurrently without interfering with each other. Notebooks 2 and 5 use GPU and **share the ~30 hr/week GPU quota per account**. Ask **someone else to run notebook 5 on their account** so it does not consume the GPU quota of the account running notebook 2.

## 2. How to Run (Same for Every Notebook)

1. Kaggle → **Create → New Notebook → File → Import Notebook**, select the `.ipynb` file from the table above (from the repo's `notebooks/` folder).
2. Right sidebar → **Settings**: **Internet On** (first time requires phone number verification), **Accelerator** matching the column in the table.
3. Notebooks 1 and 2 have `SMOKE = True` in the first code cell: click **Run All** once to test (only 2 data files), read the log, then switch to `SMOKE = False`.
4. **Save Version → Save & Run All (Commit)**. The notebook runs in the background; you can close the tab.
5. Once finished: open the version → **Output** tab → download the **zip** file.
6. Record the link and status in the table above, paste the results table from `REPORT.md` into section 3, and send the zip file to Tu.
7. If an error occurs, send **the failing cell + the last few lines of the log** (`run_log.txt` or that cell's output).

## 3. Results (Fill In After Running)

| # | Run Date | Kaggle Version | Key Metrics | Notes |
|---|---|---|---|---|
| 1 | 29/11 | full | 963,811 profiles. `lgbm_all` AUC 0.787 [0.780; 0.793], `logreg_all` 0.757; `lgbm_portable` (16 features) 0.702, `logreg_portable` 0.675 | All differences are statistically significant (paired bootstrap). Report: `run1_alfa_lgbm/` |
| 2 | 29/11 | full | GRU 0.780 ± 0.001 (3 seeds), Transformer 0.768 ± 0.001; 3-GRU ensemble 0.790 [0.784; 0.796] | Nearly matches `lgbm_all` using raw transaction sequences. Have not yet verified whether both notebooks share the exact same test set. Report: `run1_alfa_sequence/` |
| 3 | 28/11 | run 1 | `lgbm_all` AUC 0.781; `logreg_all` 0.749; portable 0.71–0.75 | Scorecard and monotone variant **had bugs**; do not use numbers from those 2 models. Report: `plan_and_report/model_results/run1_taiwan/` |
| 4 | 28/11 | run 1 | Deduplicated test: PR-AUC 0.867, recall 0.87 at high threshold | False-flagged 7/9 normal messages in the scenario suite; stripping diacritics dropped recall to 0.67. Report: `run1_scam_classic/` |
| 3 | 28/11 | run 2 | `lgbm_portable` (monotone) AUC 0.736 [0.720; 0.753], beats scorecard by +0.012 and logistic by +0.019 (significant); `lgbm_all` 0.780 | Scorecard 0.724, correct signs, 6 features. Report: `run2_taiwan/` |
| 4 | 28/11 | run 2 | `logreg_char_word_fold_aug`: clean test PR-AUC 0.887, P/R 0.75/0.92; false-flagged 2/9 chat messages; retains 0.92 recall without diacritics | Report: `run2_scam_classic/` |
| 4 | 28/11 | run 3 | Exported `logreg_char_word_fold_aug`, threshold 0.582; metrics identical to run 2; still misses the `phishing_bank` scenario | Report: `run3_scam_classic/` |
| 5 | 29/11 | run 1 | Clean test PR-AUC 0.773 ± 0.025 (small model 0.887); int8 284 MB, 57 ms, requires re-tuning threshold | Report (copied from log): `run1_scam_phobert/` |

## 4. After Getting the Output

| Output | Where to Place in Repo | Used For |
|---|---|---|
| `lgbm_portable.txt`, `_calibrator.json`, `_features.json` (notebook 1 or 3) | `backend/alune/ml/artifacts/` | `MLToolbox`: in-app scoring |
| `scam_classifier.joblib`, `scam_classifier_config.json` (notebook 4) | `backend/alune/scam/artifacts/` | Scam Guard tier 2 |
| `spend_q15.txt`, `spend_q50.txt`, `spend_q85.txt`, `spend_forecast.json` (notebook 6) | `backend/alune/ml/artifacts/forecast/` | `LGBMForecaster` when `FORECAST_IMPL=lgbm`; compare first via `python scripts/eval_forecast.py --impl lgbm` |
| `REPORT.md`, `.png` charts | `plan_and_report/model_results/` | Slides, model card |
| PhoBERT model (notebook 5) | **Do not commit to repo** (~540 MB) | Slides only, unless the int8 build is fast enough |

## 5. Not Run on Kaggle

- **LLMs (router, composer, judge, LLM scam classifier):** require API keys; never put keys on Kaggle. Run via `backend/eval/run_eval.py` on a machine with keys.
- **Comparing LLM vs. small scam model:** `cd backend && python -m eval.scam_llm_benchmark --limit 40` to test, drop `--limit` for the full run (~700 calls). Uses the exact same test sets as the notebooks; report saved to `backend/eval/reports/scam_llm_<label>.md`.
- **Home Credit:** license terms restrict data use to that specific competition only (see `decisions_2811.md`).
