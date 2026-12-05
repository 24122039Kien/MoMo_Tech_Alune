# Spending Analysis: End-of-Month Forecast and Anomalies

Code: `backend/alune/insights/` (`stats.py` handles calculations, `__init__.py` assembles results and explanations).
Endpoint: `GET /api/insights?as_of=YYYY-MM-DD`. `as_of` may be omitted, defaulting to today. If provided, `as_of` cannot be after today; the app then uses only transactions up to that date, allowing replay to compare forecasts against actuals.
Schema: `InsightsResponse` in `schemas.py`. Sample JSON fixtures for web are in `web/tests/fixtures/insights_p_binh_1112.json` (mid-month, with forecast and anomaly) and `insights_p_an_1130.json` (end of month).

## Methodology (Explainable to Students)

| Component | Method | User-Facing Message |
|---|---|---|
| Spent this month | Sum outgoing transactions. Excludes piggy-bank deposits. Friend repayments within 3 days are netted against the shared meal | "Tới hết ngày 12/11 bạn đã chi 1,5 triệu." ("Through the end of 12/11, you have spent 1.5M VND.") |
| Forecast midpoint | Take typical end-of-month spending: median of prior months scaled by remaining days, plus upcoming due bills at their exact amounts | "Cả tháng 11 sẽ khoảng 3,4 triệu" ("Total for November will be around 3.4M VND") |
| "7 out of 10" interval | Randomly sample actual spending weeks from the past 13 weeks to cover the remaining days, repeated 2,000 times. Interval is the 15th to 85th percentile | "7 trên 10 khả năng nằm trong 2,8 triệu đến 4,1 triệu" ("7 out of 10 chance of falling between 2.8M and 4.1M VND") |
| Unusual transaction | Compared against the past 6 months in the same category, a transaction must satisfy all three conditions: ≥ 2.5× the median, > median + 4 × 1.4826 × MAD, and larger than at least 97 out of 100 past transactions. Must also be at least 50k VND | "Gấp 4 lần một khoản ăn uống thường của bạn; 99 trên 100 khoản trước nhỏ hơn nó" ("4× your typical food expense; 99 out of 100 previous ones were smaller") |
| Rising category | Month-to-date, the category is ≥ 1.5× the median of prior months and higher by at least 100k VND | "Giải trí tháng này đã 226 nghìn, thường chỉ 89 nghìn (gấp 2,5 lần)" ("Entertainment this month is already 226k, usually only 89k (2.5×)") |

No LLM calls. Results are deterministic for the same date because the RNG is seeded with that date.

## Backtest (`python scripts/eval_forecast.py`)

Each persona (3), each month from 4 to 11 (8 months), and 5 cutoff days (5, 10, 15, 20, 25) yield 120 forecasts. Each run uses only transactions up to the cutoff day, then compares against the actual monthly total. Full table in `INSIGHTS_backtest.md`.

| | Result |
|---|---|
| Actual falls within the "7 out of 10" interval | 79% (ideal 70%: interval is slightly wide, i.e., conservative) |
| Mean absolute percentage error of midpoint (MAPE) | 8.3% |
| Simple baseline 1: spend-to-date divided by days elapsed, scaled to full month | 23.6% |
| Simple baseline 2: median of prior monthly totals | **5.1%, better than the model** |

**Why baseline 2 wins:** the data generator (`ml/datagen/personas.py`) fixes each category's monthly total (±5%) before distributing transactions across days. As a result, a month with high early spending is guaranteed to have low late spending, making the prior-month median almost a given ground truth. Real spending does not behave this way. We deliberately did not tune the model to fit this synthetic artifact. Tests only require the model to beat baseline 1, and interval coverage to fall between 60% and 85%.

## Limitations, Stated Frankly

- All data is simulated for 3 personas and is very regular. The 8.3% figure does not prove anything for real users.
- The demo sets `DEMO_TODAY = 30/11`, which is the last day of the month, so the forecast only reflects amount already spent. To view a forecast interval, the web app passes `as_of`, e.g., `2026-11-12` (rewinding to the 12th).
- Requires at least 4 weeks of history to forecast, and 3 full months for the midpoint and "typical" baseline.
- Friend repayments are only matched when they arrive within 3 days and are smaller than the original meal.
