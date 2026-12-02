# Spending-category model: evaluation


## Agreement between the two labellers

Same label on 300/300 notes (100.0%), Cohen's kappa 1.000.

Notes the labellers disagree on:


## Independent set, all notes (300 notes)

| Method | Accuracy (95% CI) | Macro-F1 |
|---|---|---|
| always 'food' | 30.0% (24.7%–35.3%) | 0.051 |
| keyword rules | 46.0% (40.3%–51.7%) | 0.486 |
| model | 89.0% (85.3%–92.3%) | 0.889 |
| model (app) | 89.0% (85.3%–92.3%) | 0.889 |
| model, rules if unsure | 88.3% (84.3%–91.7%) | 0.872 |

## Labellers agree (300 notes)

| Method | Accuracy (95% CI) | Macro-F1 |
|---|---|---|
| always 'food' | 30.0% (24.7%–35.3%) | 0.051 |
| keyword rules | 46.0% (40.3%–51.7%) | 0.486 |
| model | 89.0% (85.3%–92.3%) | 0.889 |
| model (app) | 89.0% (85.3%–92.3%) | 0.889 |
| model, rules if unsure | 88.3% (84.3%–91.7%) | 0.872 |

### Per category (app)

| Category | Precision | Recall | F1 | Notes |
|---|---|---|---|---|
| food | 0.88 | 0.91 | 0.90 | 90 |
| shopping | 0.89 | 0.87 | 0.88 | 45 |
| transport | 0.95 | 0.97 | 0.96 | 36 |
| entertainment | 0.81 | 0.83 | 0.82 | 30 |
| bill_utility | 0.94 | 0.89 | 0.91 | 18 |
| bill_phone | 0.89 | 0.94 | 0.92 | 18 |
| tuition | 1.00 | 0.83 | 0.91 | 12 |
| p2p_out | 0.87 | 0.90 | 0.89 | 30 |
| other | 0.89 | 0.76 | 0.82 | 21 |

### Confusion matrix (rows: true, columns: predicted)

| | food | shoppi | transp | entert | bill_u | bill_p | tuitio | p2p_ou | other |
|---|---|---|---|---|---|---|---|---|---|
| food | 82 | 3 | 0 | 3 | 0 | 0 | 0 | 1 | 1 |
| shopping | 2 | 39 | 0 | 1 | 0 | 0 | 0 | 2 | 1 |
| transport | 1 | 0 | 35 | 0 | 0 | 0 | 0 | 0 | 0 |
| entertainment | 2 | 1 | 0 | 25 | 1 | 1 | 0 | 0 | 0 |
| bill_utility | 2 | 0 | 0 | 0 | 16 | 0 | 0 | 0 | 0 |
| bill_phone | 0 | 0 | 0 | 0 | 0 | 17 | 0 | 1 | 0 |
| tuition | 1 | 0 | 1 | 0 | 0 | 0 | 10 | 0 | 0 |
| p2p_out | 1 | 0 | 0 | 2 | 0 | 0 | 0 | 27 | 0 |
| other | 2 | 1 | 1 | 0 | 0 | 1 | 0 | 0 | 16 |

### Model alone: answered vs. right when it answers

| Min. confidence | Answers | Right when it answers |
|---|---|---|
| 0.0 | 100.0% | 89.0% |
| 0.3 | 99.0% | 89.6% |
| 0.4 | 97.0% | 90.7% |
| 0.5 | 91.0% | 93.4% |
| 0.6 | 87.3% | 95.8% |
| 0.7 | 81.7% | 98.0% |
| 0.8 | 76.0% | 98.7% |
| 0.9 | 65.0% | 100.0% |

### By writing style and difficulty (app vs. rules)

| Group | Notes | App | Rules |
|---|---|---|---|
| labeller says: ambiguous | 30 | 66.7% | 46.7% |
| labeller says: clear | 270 | 91.5% | 45.9% |
| style: accented | 141 | 90.1% | 60.3% |
| style: brand_only | 20 | 75.0% | 20.0% |
| style: english_mix | 20 | 80.0% | 55.0% |
| style: multi_item | 12 | 100.0% | 91.7% |
| style: no_accent | 77 | 92.2% | 24.7% |
| style: teencode_typo | 30 | 86.7% | 26.7% |

### By closeness to the nearest training text

| Nearest cosine | Notes | App | Rules |
|---|---|---|---|
| 0.00–0.60 | 71 | 71.8% | 45.1% |
| 0.60–0.80 | 97 | 91.8% | 42.3% |
| 0.80–0.95 | 105 | 96.2% | 49.5% |
| 0.95–1.00 | 27 | 96.3% | 48.1% |

### Every mistake of the app on notes both labellers agree on (33)

- `mì gói tạp hóa 12k`: food -> shopping
- `Katinat`: food -> other
- `cafe sang voi lop`: food -> p2p_out
- `Mixue`: food -> entertainment
- `dinner pizza với team 120k`: food -> entertainment
- `Circle K`: food -> entertainment
- `mua trai cay ve nha 60k`: food -> shopping
- `mua rau cu cho 40k`: food -> shopping
- `mua máy sấy tóc`: shopping -> other
- `mua quần lót 2 cái`: shopping -> food
- `mua bộ đồ ngủ cho em gái`: shopping -> p2p_out
- `mua đồ skincare the ordinary`: shopping -> entertainment
- `mua sổ tay bìa da`: shopping -> food
- `mua tã cho em bé 180k`: shopping -> p2p_out
- `Vinasun`: transport -> food
- `bar bia nhậu tối thứ 6`: entertainment -> food
- `nap free fire kim cuong 50k`: entertainment -> bill_phone
- `thuê ps5 1 tiếng`: entertainment -> bill_utility
- `mua đồ vẽ tranh hobby 200k`: entertainment -> shopping
- `ca nhạc acoustic quán cà phê 80k`: entertainment -> food
- `trả bn tiền xem phim hôm qua`: p2p_out -> entertainment
- `boi thuong ban lam vo ly 150k`: p2p_out -> entertainment
- `tiền tip shipper, 20k`: p2p_out -> food
- `phạt nguội vượt đèn đỏ 800k`: other -> transport
- `sửa màn hình điện thoại 450k`: other -> bill_phone
- `vitamin C sủi`: other -> food
- `băng cá nhân băng gạc`: other -> food
- `nail 120k`: other -> shopping
- `EVN`: bill_utility -> food
- `bình ga 12kg`: bill_utility -> food
- `ck dt 100k`: bill_phone -> p2p_out
- `gia sư toán cho em 2 buổi 300k`: tuition -> food
- `phí bảo vệ đồ án 200k`: tuition -> transport

## Author's hand-written set (136 notes)

| Method | Accuracy (95% CI) | Macro-F1 |
|---|---|---|
| always 'food' | 14.7% (9.6%–21.3%) | 0.028 |
| keyword rules | 61.0% (52.2%–69.1%) | 0.624 |
| model | 96.3% (92.6%–99.3%) | 0.968 |
| model (app) | 96.3% (92.6%–99.3%) | 0.968 |
| model, rules if unsure | 95.6% (91.9%–98.5%) | 0.961 |
