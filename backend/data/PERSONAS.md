# Demo Persona Data: Sources and Anchoring Methodology

> Used for the README (Rule 12.4: clearly state sources, scope, and data basis) and for answering judges when asked "where do these numbers come from?".

## 1. What This Data Is

- `personas.json` is a **semi-synthetic** wallet transaction history for 3 fictional students: An, Bình, and Chi. The data spans 9 months (03–11/2026), with about 330 transactions per person.
- Used **for demo purposes only** (wallet screen, evidence chips, 3 scenarios). **Not used to train models**: models are trained on real, public datasets (Home Credit, Kaggle).
- Contains no real personal data. Shop and workplace names are generic, not real brands.
- Generated via `python scripts/build_personas.py` with a fixed seed. Code is in `alune/ml/datagen/personas.py`.

## 2. Sources Used to Anchor Figures

| Source | Sample | Date | Figures Used |
|---|---|---|---|
| Q&Me survey, via [CafeBiz 25/06/2025](https://cafebiz.vn/sinh-vien-dai-hoc-viet-nam-tieu-trung-binh-64-trieu-vnd-thang-nhung-thuong-xuyen-an-mi-goi-176250625135320522.chn) | 200 students, Hanoi and Ho Chi Minh City | 05/2025 | Average spending 6.4M VND/month excluding tuition (living separately: 6.9M, living with parents: 4.2M); 50% have part-time jobs, common income 3–4.9M/month; average family support 4.6M/month (living separately: 5M, living with family: 3.6M); average online shopping 660,000 VND/month |
| [Q&Me, Vietnam university lifestyle](https://qandme.net/en/report/vietnam-university-lifestyle.html) | 1,000 students, Hanoi and Ho Chi Minh City | 07/2017 | Roughly half of spending goes to food |

**Source limitations:** small sample size covering only 2 major cities, so these are **reference anchors, not nationally representative statistics**. The 2025 figures come from a news article; the original report was not accessed. The two sources are from different years and use different methodologies, so they are not combined.

## 3. How Each Persona Is Anchored

A digital wallet **does not capture all** of a student's spending: rent paid directly by family to the landlord or meals eaten at home do not go through the wallet. Therefore, wallet spending is lower than total spending in the survey. The survey is used to anchor the portions that **do** go through the wallet.

| Persona | Situation | Survey Anchor | Monthly Wallet Spending |
|---|---|---|---|
| **An**, Year 3 | Lives with family, works part-time at a coffee shop | Part-time income 3.2–4.0M, **within the common 3–4.9M range**; shopping 390,000 VND, below the 660,000 VND average; food ~63% of wallet spending | ~3.2M (total spending for students living with parents is 4.2M) |
| **Bình**, Year 2 | Rents a room; family pays rent directly and sends 1.8M allowance; freelance designer | Shopping ~1.38M, **~2.1× the average** (impulsive shopper persona); freelance income 0–2.6M, irregular | ~3.6M (total spending for students living separately is 6.9M; the gap is mostly rent) |
| **Chi**, Year 1 | Financially constrained family from the countryside; family sends 500,000 VND; evening tutoring | Income 1.0–1.1M, **below the common range** (intentional: first-year students from low-income families are a group vulnerable to online loan scams); food ~68% | ~1.7M |

The figures in this table are **automatically verified** in `tests/test_personas.py`, test group "anchored to the public survey". If persona parameters are edited outside the survey bounds, the tests fail.

## 4. What Is Assumed (No External Source)

- Monthly phone bills (80,000–120,000 VND) and utility bills (150,000–280,000 VND).
- Monthly transaction counts (~18 food, 6 transport, 3 entertainment, 3 shopping) and transaction timestamps.
- Piggy-bank deposit habits.
- Demo scenario metrics (Table 3.9 in implementation_plan.md): An is eligible, Bình has 2/6 months where spending exceeds income and 1 late bill, Chi has no late bills.

Be transparent about this when presenting: *personas are constructed to illustrate scenarios, with monetary amounts anchored to public surveys; model evaluation metrics come from real data.*
