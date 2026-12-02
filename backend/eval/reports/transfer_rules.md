# Transfer reading: rules on the ground-truth set

Cases: 30 (`eval/transfer_cases.yaml`). Rules only, no model. SURE = 0.6.

## Per-field exact match

| field | correct | accuracy | wrong with conf >= SURE |
|---|---|---|---|
| bank | 30/30 | 100% | 0 |
| account | 30/30 | 100% | 0 |
| name | 30/30 | 100% | 0 |
| amount | 30/30 | 100% | 0 |
| note | 30/30 | 100% | 0 |
| **all** | 150/150 | 100% | **0** |

## By style (all fields)

| style | correct | accuracy |
|---|---|---|
| normal | 95/95 | 100% |
| teencode | 20/20 | 100% |
| no_diacritics | 20/20 | 100% |
| screenshot_text | 15/15 | 100% |

## Ambiguous cases

| id | handled | amount read | account read |
|---|---|---|---|
| t25 | asks the user | 1500000 | 0233445566 |
| t26 | asks the user | 500000 | 0944112233 |
| t27 | asks the user | 300000 | None |

## Wrong values

| field | id | expected | got | conf |
|---|---|---|---|---|
