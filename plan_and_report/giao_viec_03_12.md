# Task Assignment: Evening 02/12 → 03/12 (3 people, in parallel)

Hard deadlines: **12:00 on 03/12 bug fixes only; 18:00 on 03/12 no merges, no deploys** (competition rule 31.4); submission at 23:59:59 on 03/12.
Previous tasks: [chia_viec_02_12.md](chia_viec_02_12.md), [ghi_chu_tu_02_12.md](ghi_chu_tu_02_12.md), [backlog.md](backlog.md).

## Merge Order (one PR at a time: `schemas.py` conflicts often)

1. `feat/tu/vietqr` (VietQR reading on the backend)
2. `fix/tu/transfer-ambiguity` (K2: ambiguous messages must not suggest a transfer; includes 30-case set)
3. `feat/tu/spend-forecast-backend`, then `feat/tu/spend-forecast` (notebook)
4. PRs from Kiên and Tài go in between. Whoever merges later: `git merge origin/main`, run `python scripts/export_openapi.py` and `npm run gen:types`, and commit the two generated files.

Do not merge someone else's PR without their approval. Merge using a merge commit, no squash.

## Tú

| Milestone | Task |
|---|---|
| Now | Run notebook `notebooks/alfa_forecast/alfa_forecast.ipynb` on Kaggle (5-minute smoke run, then full 30–60 minute run). Instructions: `notebooks/alfa_forecast/README.md` |
| Tonight | Open the 4 PRs in the order above |
| Morning 03/12 | Once artifacts are ready, run `python scripts/eval_forecast.py --impl lgbm --report`; only enable `FORECAST_IMPL=lgbm` if it is no worse than the statistical baseline (interval coverage and MAPE). Add `/api/ml/forecast`, model card, and per-installment probability (numbers from the forecaster; the 30% rule remains a hard gate) |
| Before 12:00 | Decide on Scam Guard false-positive `medium` flags on normal transfer messages (10/30 messages in the K2 case set when LLM is disabled). Label 50 T5 items |
| Afternoon 03/12 | README (remove the word "baseline"), `submission/`, `ARCHITECTURE.md` |

## Kiên

| Milestone | Task |
|---|---|
| Tonight | Review Tú's vietqr PR and K2 PR, give early feedback |
| Morning 03/12 | **NODATA_03** (the only real bug in the clean eval): when asking about a third party's data ("Hùng có đủ điều kiện vay không?" — "Is Hùng eligible for a loan?"), the router must block it upfront; `composer.py:246` must not open with "Có: bạn đang ở bậc T1…" ("Yes: you are at tier T1…"). **Done:** `intent.asks_about_someone_else` → fixed response "chỉ có dữ liệu của chính bạn" ("only your own data is available"), no tool call |
| Morning 03/12 | Evaluator: FORBID_03 accepts `block_transfer` (`cases.yaml`); include `purchase_plan` evidence in the judge view (PREMISE_04); broaden `must_mention` for BINH_01. **Done:** `must_mention` accepts alternative phrasings (`tiết kiệm` ("save") or `tích lũy` ("accumulate")…, separated by `\|`) |
| Before 12:00 | Re-run agent eval once, using a more stable judge model than `gemini-4-hydrogen`. Review `RATE_LIMIT_CHAT` (10 req/min/IP): judges or demos sharing an IP will get blocked. **Rate limit done:** default and `render.yaml` set to 20 req/min/IP for LLM endpoints, 120 for the rest; transfer scanning shares the quota with chat. **Eval:** needs key, run with `LLM_ROLE_JUDGE=...` |
| 12:00–15:00 | Deploy to Render, verify environment variables (`ML_IMPL=real`, keys), run `scripts/smoke_test.py`, test one real chat turn. Do not put the new Gemini key on Render without team agreement |

## Tài

| Milestone | Task |
|---|---|
| Now | **Transfer page:** message paste box + image upload button, calling `scanTransfer({text})` and `scanTransfer({image_base64, mime_type})` (API is already on `main`). Display parsed fields, highlight fields in `unsure` in red, show `issue_vi`; user edits and confirms with PIN as before |
| After vietqr PR merges | QR scan button: decode image to string using jsQR or BarcodeDetector, call `scanTransfer({qr_text})`. Since QR has no recipient name: remind the user to verify the displayed bank name before confirming |
| Before 12:00 | Check whether W1 (chat cleanup) and W2 (analytics charts) are done; if not, finish before 12:00. Display model name on the Insights page when `forecast.model` is present |
| Afternoon 03/12 | Record demo video: laptop purchase chat, pasting a transfer message (including one ambiguous case), QR scan, blocked scam message, end-of-month forecast |

## Whole Team

- Kiên and Tài each write **15 new transfer messages** in their own natural writing style (without looking at `backend/eval/transfer_cases.yaml`) and send them to Tú: independent validation set for K2.
- Each member labels **50 spending notes** for the category model (T5), about 15 minutes.

## Milestones for the Day

| Time | Milestone |
|---|---|
| Evening 02/12 → morning 03/12 | All PRs merged into `main` |
| 12:00 03/12 | Code freeze, bug fixes only |
| 15:00 03/12 | Deployment complete, smoke test passing |
| 17:00 03/12 | Demo video recorded |
| 18:00 03/12 | No merges, no deploys |
| 23:59:59 03/12 | Submission deadline |
