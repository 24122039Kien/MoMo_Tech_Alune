# Spending Forecast Model (Alfa → Alune)

The notebook `alfa_forecast.ipynb` (generated from `alfa_forecast.py`) trains 3 LightGBM quantile models
(q15, q50, q85) to forecast **how much a person will spend over the next N days** (N = 3, 7, 14, 30).
The app uses it for the "cuối tháng" ("end of month") figure on the Insights page when `FORECAST_IMPL=lgbm`.

## Core Idea

- Every feature and target is **divided by that person's own average daily spending**
  (over the last 91 days). The model does not see rubles or dong—only "how recent weeks compare to
  your normal." As a result, a model trained on Alfa-Bank customers can still read student wallets.
- The feature computation code lives in `backend/alune/insights/forecast_features.py` and is **copied
  verbatim** into the notebook (the `shared features` block). The test
  `backend/tests/test_forecast.py::test_the_notebook_has_the_same_feature_code` fails if the
  two copies diverge. To modify features: edit the backend first, then copy that block back into the notebook.
- Train/valid/test split **by user** (70/15/15, hash of `app_id`): all cutoff dates for a given
  user always land in the same split.
- Compared against 3 naive baselines on the same test set: median of previous N-day windows (≈ "median
  of prior months"), pace over the last N days (≈ "pace to date"), and weekly bootstrap
  (the exact method the app currently uses). Reports pinball loss, actual-value coverage in the q15–q85 interval
  (target ~70%), MAPE (only samples with y ≥ 0.1), and WAPE of the median; paired bootstrap by user
  for the WAPE difference at N = 30.

## Running on Kaggle

1. `python notebooks/build_ipynb.py` (already run; the `.ipynb` file is in the repo).
2. Kaggle → **Create → New Notebook → File → Import Notebook** → select
   `notebooks/alfa_forecast/alfa_forecast.ipynb`.
3. **Settings**: Internet **On**, Accelerator **None** (CPU).
4. Keep `SMOKE = True`, **Run All** (about 5 minutes, 2 shards). Read the **Data checks** cell:
   - `income_flag` table: the code with the most transactions must be spending. If the numbers look
     wrong, manually set `SPEND_CODE` / `INCOME_CODE` in the config cell.
   - `amnt quantiles` line: if amounts look log-transformed (clustered in a narrow range), then
     summing `amnt` is not summing real currency; state this clearly in the report.
5. Switch `SMOKE = False` → **Save Version → Save & Run All**. Estimated 30–60 minutes
   (50 shards × 4,000 users × 3 cutoff dates × 4 horizons ≈ 2.4 million samples). If out of RAM, reduce
   `USERS_PER_SHARD`.
6. **Output** tab → download `alune_forecast_output.zip`.

## After Downloading

```powershell
# trong thư mục repo
New-Item -ItemType Directory -Force backend/alune/ml/artifacts/forecast
# chép spend_q15.txt, spend_q50.txt, spend_q85.txt, spend_forecast.json vào thư mục trên
```

Compare across 120 forecasts for the 3 personas (same month, same cutoff dates, same bills):

```powershell
cd backend; python scripts/eval_forecast.py --impl lgbm --report
```

Results are written to `plan_and_report/model_results/INSIGHTS_backtest_lgbm.md`. Only set
`FORECAST_IMPL=lgbm` when the model is **no worse than** stats on both interval coverage and MAPE (see
the risks section in the run's `REPORT.md`). If artifacts are corrupted or missing, the app automatically falls back
to stats and the `forecast.model` field records `stats/1 (thay lgbm: ...)`.
