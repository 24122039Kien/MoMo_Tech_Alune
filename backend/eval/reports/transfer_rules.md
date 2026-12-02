# Transfer reading: rules on the ground-truth set

Cases: 30 (`eval/transfer_cases.yaml`). Rules only, no model. SURE = 0.6.

## Per-field exact match

| field | correct | accuracy | wrong with conf >= SURE |
|---|---|---|---|
| bank | 30/30 | 100% | 0 |
| account | 30/30 | 100% | 0 |
| name | 28/30 | 93% | 1 |
| amount | 27/30 | 90% | 2 |
| note | 30/30 | 100% | 0 |
| **all** | 145/150 | 97% | **3** |

## By style (all fields)

| style | correct | accuracy |
|---|---|---|
| normal | 92/95 | 97% |
| teencode | 20/20 | 100% |
| no_diacritics | 19/20 | 95% |
| screenshot_text | 14/15 | 93% |

## Ambiguous cases

| id | handled | amount read | account read |
|---|---|---|---|
| t25 | proposes a transfer | 1500000 | 0233445566 |
| t26 | proposes a transfer | 500000 | 0944112233 |
| t27 | proposes a transfer | 300000 | None |

## Wrong values

| field | id | expected | got | conf |
|---|---|---|---|---|
| name | t10 | Nguyễn Văn Hùng | None | 0.00 |
| name | t22 | VU THI NGA | TEN VU THI NGA | 0.70 |
| amount | t20 | 1200000 | None | 0.00 |
| amount | t25 | None | 1500000 | 0.90 |
| amount | t26 | None | 500000 | 0.90 |
