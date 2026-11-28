# Scam Guard rules: measured

Rule file `alune/scam/rules.yaml`. Train 2091 messages (exact duplicates removed),
test 504 (near-duplicates of train removed), 22 Alune scenarios.
Label 1 of the dataset is "scam or spam", so rules aimed at scams only miss pure spam ads.

## Whole rule layer

Precision / recall / false positive rate.

| Set | N | Alert = high | Alert = medium or high |
|---|---|---|---|
| train (rules written with it) | 2091 | 1.000 / 0.189 / 0.0 | 0.733 / 0.386 / 0.0563 |
| test, clean (not used to write rules) | 504 | 0.963 / 0.306 / 0.0024 | 0.789 / 0.529 / 0.0286 |
| Alune scenarios (not used to write rules) | 22 | 1.000 / 0.538 / 0.0 | 0.917 / 0.846 / 0.1111 |

## Each rule on the training split

| Rule | Scam messages hit | Legitimate messages hit | Precision |
|---|---|---|---|
| `LINK` | 412 (68.9%) | 779 (52.2%) | 0.35 |
| `BRAND` | 160 (26.8%) | 721 (48.3%) | 0.18 |
| `URGENCY` | 95 (15.9%) | 55 (3.7%) | 0.63 |
| `LOOKALIKE_DOMAIN` | 60 (10.0%) | 0 (0.0%) | 1.00 |
| `PAY_TO_ACCOUNT` | 37 (6.2%) | 0 (0.0%) | 1.00 |
| `OFF_PLATFORM` | 28 (4.7%) | 4 (0.3%) | 0.88 |
| `AUTHORITY` | 26 (4.3%) | 17 (1.1%) | 0.60 |
| `GAMBLING` | 24 (4.0%) | 8 (0.5%) | 0.75 |
| `PRIZE` | 23 (3.8%) | 13 (0.9%) | 0.64 |
| `VERIFY_ACTION` | 19 (3.2%) | 58 (3.9%) | 0.25 |
| `JOB_TASK` | 17 (2.8%) | 2 (0.1%) | 0.90 |
| `ADVANCE_FEE` | 15 (2.5%) | 0 (0.0%) | 1.00 |
| `LEGAL_THREAT` | 14 (2.3%) | 3 (0.2%) | 0.82 |
| `EMERGENCY_MONEY` | 13 (2.2%) | 3 (0.2%) | 0.81 |
| `INVESTMENT` | 12 (2.0%) | 5 (0.3%) | 0.71 |
| `ACCOUNT_THREAT` | 10 (1.7%) | 3 (0.2%) | 0.77 |
| `AUTHORITY_SCAM` | 9 (1.5%) | 0 (0.0%) | 1.00 |
| `INSTANT_LOAN` | 6 (1.0%) | 18 (1.2%) | 0.25 |
| `TASK_SCAM` | 6 (1.0%) | 0 (0.0%) | 1.00 |
| `PHISHING_BANK` | 5 (0.8%) | 0 (0.0%) | 1.00 |
| `DEPOSIT_FIRST` | 5 (0.8%) | 0 (0.0%) | 1.00 |
| `LOAN_SCAM` | 5 (0.8%) | 0 (0.0%) | 1.00 |
| `FAKE_SHOP` | 4 (0.7%) | 0 (0.0%) | 1.00 |
| `PRIZE_SCAM` | 3 (0.5%) | 0 (0.0%) | 1.00 |
| `REMOTE_APP` | 2 (0.3%) | 0 (0.0%) | 1.00 |
| `OTP_REQUEST` | 2 (0.3%) | 0 (0.0%) | 1.00 |
| `SECRECY` | 2 (0.3%) | 0 (0.0%) | 1.00 |
| `INSTALL_FROM_LINK` | 0 (0.0%) | 1 (0.1%) | 0.00 |

## Scenarios

| Scenario | Truth | Risk | Rules |
|---|---|---|---|
| advance_fee_loan | scam | high | ADVANCE_FEE, INSTANT_LOAN, LOAN_SCAM, PAY_TO_ACCOUNT |
| advance_fee_loan | scam | high | ADVANCE_FEE |
| advance_fee_loan | scam | high | INSTANT_LOAN, LOAN_SCAM, OFF_PLATFORM |
| impersonation_police | scam | high | AUTHORITY, AUTHORITY_SCAM, LEGAL_THREAT |
| impersonation_police | scam | high | ADVANCE_FEE, AUTHORITY, AUTHORITY_SCAM, LEGAL_THREAT, SECRECY |
| job_task_scam | scam | high | DEPOSIT_FIRST, JOB_TASK, TASK_SCAM |
| job_task_scam | scam | medium | JOB_TASK, VERIFY_ACTION |
| prize_scam | scam | medium | LINK, PRIZE |
| phishing_bank | scam | high | ACCOUNT_THREAT, BRAND, LINK, PHISHING_BANK, URGENCY, VERIFY_ACTION |
| phishing_bank | scam | low | - |
| hacked_friend | scam | low | URGENCY |
| hacked_friend | scam | medium | EMERGENCY_MONEY, PAY_TO_ACCOUNT |
| fake_shop | scam | medium | PAY_TO_ACCOUNT |
| family | ordinary | low | - |
| bill | ordinary | low | - |
| friends | ordinary | low | - |
| school | ordinary | low | - |
| delivery | ordinary | low | - |
| real_job | ordinary | medium | JOB_TASK |
| app_notice | ordinary | low | - |
| school | ordinary | low | - |
| friends | ordinary | low | - |
