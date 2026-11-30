"""
The demo personas An, Bình and Chi (implementation_plan.md 3.9, TU-03): 9 months of wallet
history ending on the simulated today 2026-11-30.

Each persona is described by a few facts (income pattern, bills, spending style, piggy
bank habit) and the history is generated from them with a fixed seed, so the data is the
same on every machine and every run. The facts are chosen so that the features computed
from the history (alune/ml/features/core.py) give exactly the numbers the agent graph's
demo toolbox already uses (income months, lowest monthly income, late bills, negative
months, impulse share, piggy deposits, balance). tests/test_personas.py checks them.

All the data is invented (semi-synthetic, declared in the README). Names of employers and
shops are generic, not real brands. The amounts are anchored to the public survey in
SURVEY below; tests/test_personas.py keeps them inside its ranges. Details and caveats:
backend/data/PERSONAS.md.

The wallet does not hold all of a student's spending: rent paid to the landlord by the
family, or meals at home, never pass through it. So wallet spending is below the survey's
total spending, and the survey anchors the parts that do pass through it (part-time
income, online shopping, the food share).
"""

import random
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone

from alune.schemas import Money, Persona, Transaction

# Vietnam has no daylight saving time: a fixed offset needs no tz database
VN = timezone(timedelta(hours=7))
TODAY = date(2026, 11, 30)
MONTHS = [(2026, m) for m in range(3, 12)]  # March .. November 2026 (9 months)
WINDOW = MONTHS[-6:]  # the 6 months the features look at (June .. November)

# Q&Me, survey of 200 university students in Hanoi and Ho Chi Minh City, May 2025, as
# reported by CafeBiz on 25/06/2025; food share from Q&Me "Vietnam university lifestyle",
# 1,000 students, July 2017. Small samples from two big cities: anchors, not statistics.
SURVEY = {
    "source": "Q&Me 05/2025 (CafeBiz 25/06/2025); Q&Me 07/2017",
    "monthly_spend_total": 6_400_000,  # excluding tuition; 6.9M living alone, 4.2M with parents
    "parttime_share": 0.50,  # of students have a part-time job
    "parttime_income_band": (3_000_000, 4_900_000),  # typical monthly part-time income
    "family_support_avg": 4_600_000,  # 5.0M not living with parents, 3.6M with family
    "online_shopping_avg": 660_000,  # monthly, among students who shop online
    "food_share": 0.50,  # "half of all the spending is for food/beverage" (2017)
}


@dataclass(frozen=True)
class Spending:
    """Typical monthly spending, VND. Each category is split into several transactions."""

    food: Money
    transport: Money
    entertainment: Money
    shopping: Money  # discretionary, unplanned purchases: the "impulse" share


@dataclass(frozen=True)
class Spec:
    user_id: str
    persona_id: str
    short: str  # used in transaction ids
    name: str
    study_year: int
    story_vi: str
    suggested_questions: list[str]
    seed: int
    final_balance: Money
    # month -> part-time income (0 = none that month); family support every month
    parttime: dict[tuple[int, int], Money]
    family: Money
    employer: str
    phone_bill: Money
    utility_bill: Money
    late_bill_months: list[tuple[int, int]]  # utility bill paid after its due date
    spending: Spending
    # month -> spending multiplier for shopping (impulse spikes)
    shopping_spikes: dict[tuple[int, int], float] = field(default_factory=dict)
    piggy_goal: str = ""
    piggy_goal_amount: Money = 0
    piggy_deposit: Money = 0
    piggy_deposit_months: dict[tuple[int, int], int] = field(default_factory=dict)  # count


def _months(values: list[Money]) -> dict[tuple[int, int], Money]:
    return dict(zip(MONTHS, values, strict=True))


SPECS: list[Spec] = [
    Spec(
        user_id="u_an",
        persona_id="p_an",
        short="an",
        name="An",
        study_year=3,
        story_vi="An học năm 3, sống cùng gia đình, làm thêm ở quán cà phê với thu nhập đều "
        "3–4 triệu mỗi tháng (đúng mức phổ biến của sinh viên đi làm thêm). An trả hóa đơn đúng "
        "hạn và nạp heo đất đều đặn. An đang muốn mua một chiếc tai nghe.",
        suggested_questions=[
            "Mua tai nghe 1,8 triệu trả góp được không?",
            "Tháng này mình tiêu lố chưa?",
            "Mình đang ở bậc nào?",
        ],
        seed=101,
        final_balance=2_400_000,
        parttime=_months(
            [
                3_300_000,
                3_500_000,
                3_400_000,
                3_600_000,
                3_200_000,
                3_800_000,
                3_500_000,
                3_700_000,
                4_000_000,
            ]
        ),  # fmt: skip
        family=0,
        employer="Quán cà phê Góc Phố (lương làm thêm)",
        phone_bill=100_000,
        utility_bill=280_000,
        late_bill_months=[],
        spending=Spending(
            food=1_700_000, transport=250_000, entertainment=200_000, shopping=390_000
        ),  # fmt: skip
        piggy_goal="Quỹ dự phòng",
        piggy_goal_amount=5_000_000,
        piggy_deposit=300_000,
        piggy_deposit_months={
            (2026, 3): 1,
            (2026, 4): 2,
            (2026, 5): 2,
            (2026, 6): 2,
            (2026, 7): 2,
            (2026, 8): 1,
            (2026, 9): 2,
            (2026, 10): 1,
            (2026, 11): 2,
        },  # fmt: skip
    ),
    Spec(
        user_id="u_binh",
        persona_id="p_binh",
        short="binh",
        name="Bình",
        study_year=2,
        story_vi="Bình học năm 2, thuê trọ (gia đình trả tiền nhà trực tiếp cho chủ trọ và gửi "
        "thêm 1,8 triệu tiêu vặt mỗi tháng). Bình nhận việc thiết kế tự do nên thu nhập lúc có "
        "lúc không, hay mua sắm online theo cảm hứng và đang muốn mua laptop.",
        suggested_questions=[
            "Mình muốn mua laptop 15 triệu",
            "Cần làm gì để được trả góp?",
            "Sao tháng nào mình cũng hết tiền?",
        ],
        seed=202,
        final_balance=900_000,
        parttime=_months(
            [1_500_000, 0, 2_200_000, 1_800_000, 0, 2_600_000, 1_200_000, 0, 1_500_000]
        ),
        family=1_800_000,
        employer="Khách hàng thiết kế tự do",
        phone_bill=120_000,
        utility_bill=250_000,
        late_bill_months=[(2026, 9)],
        spending=Spending(
            food=1_100_000, transport=200_000, entertainment=250_000, shopping=1_150_000
        ),  # fmt: skip
        # the two months without freelance work are also the two biggest shopping months
        shopping_spikes={
            (2026, 6): 1.1,
            (2026, 7): 1.6,
            (2026, 8): 1.3,
            (2026, 9): 0.7,
            (2026, 10): 1.6,
            (2026, 11): 0.9,
        },  # fmt: skip
        piggy_goal="Laptop",
        piggy_goal_amount=15_000_000,
        piggy_deposit=200_000,
        piggy_deposit_months={(2026, 4): 1, (2026, 9): 1},
    ),
    Spec(
        user_id="u_chi",
        persona_id="p_chi",
        short="chi",
        name="Chi",
        study_year=1,
        story_vi="Chi học năm 1, nhà ở quê khó khăn nên chỉ được gửi 500 nghìn mỗi tháng; Chi dạy "
        "kèm buổi tối, thu nhập nhỏ nhưng đều. Chi đang cần 5 triệu gấp và vừa nhận một tin "
        "nhắn mời vay online.",
        suggested_questions=[
            'Có người nhắn mình: "Vay online duyệt 5 phút, chuyển phí hồ sơ 500k vào STK '
            '0123456789 để giải ngân ngay". Có nên chuyển không?',
            "Mình cần 5 triệu gấp thì làm sao?",
            "Mình có đủ điều kiện trả góp không?",
        ],
        seed=303,
        final_balance=650_000,
        parttime=_months(
            [
                1_000_000,
                1_000_000,
                1_100_000,
                1_000_000,
                1_100_000,
                1_000_000,
                1_100_000,
                1_000_000,
                1_100_000,
            ]
        ),  # fmt: skip
        family=500_000,
        employer="Phụ huynh học sinh (dạy kèm)",
        phone_bill=80_000,
        utility_bill=150_000,
        late_bill_months=[],
        spending=Spending(
            food=800_000, transport=120_000, entertainment=50_000, shopping=132_000
        ),  # fmt: skip
        piggy_goal="Học phí kỳ sau",
        piggy_goal_amount=3_000_000,
        piggy_deposit=100_000,
        piggy_deposit_months={
            (2026, 5): 1,
            (2026, 6): 1,
            (2026, 8): 1,
            (2026, 10): 1,
            (2026, 11): 1,
        },  # fmt: skip
    ),
]

FOOD = ["Quán cơm sinh viên", "Căng tin trường", "Tiệm bánh mì", "Quán phở", "Trà sữa gần trường",
        "Cửa hàng tiện lợi"]  # fmt: skip
TRANSPORT = ["Xe ôm công nghệ", "Vé xe buýt", "Đổ xăng"]
ENTERTAINMENT = ["Rạp chiếu phim", "Quán cà phê", "Trò chơi trực tuyến"]
SHOPPING = ["Sàn thương mại điện tử", "Shop quần áo", "Cửa hàng phụ kiện", "Mỹ phẩm online"]
FRIENDS = ["Minh", "Lan", "Huy", "Trang", "Khoa"]


@dataclass
class PersonaData:
    persona: Persona
    transactions: list[Transaction]
    bills: list[dict]
    piggy: dict
    start_balance: Money

    @property
    def balance(self) -> Money:
        return self.start_balance + sum(t.amount for t in self.transactions)


def _round(amount: float, step: int = 1_000) -> Money:
    return int(round(amount / step) * step)


def _split(total: Money, parts: int, rng: random.Random) -> list[Money]:
    """`total` cut into `parts` amounts that look natural and add up exactly."""
    weights = [rng.uniform(0.6, 1.4) for _ in range(parts)]
    amounts = [_round(total * w / sum(weights)) for w in weights]
    amounts[-1] += total - sum(amounts)
    return amounts


def _days(year: int, month: int, count: int, rng: random.Random) -> list[int]:
    last = (date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)).day
    return sorted(rng.randint(1, last) for _ in range(count))


def _ts(year: int, month: int, day: int, rng: random.Random, hours=(7, 22)) -> datetime:
    t = time(rng.randint(*hours), rng.randint(0, 59))
    return datetime.combine(date(year, month, day), t, tzinfo=VN)


def build(spec: Spec) -> PersonaData:
    rng = random.Random(spec.seed)
    rows: list[tuple[datetime, int, Money, str, str, str, str | None]] = []
    bills: list[dict] = []

    def add(ts, amount, category, counterparty, kind, note=None) -> int:
        key = len(rows)  # stable handle on the row before it is sorted
        rows.append((ts, key, amount, category, counterparty, kind, note))
        return key

    for year, month in MONTHS:
        ym = (year, month)
        if spec.parttime[ym]:
            add(_ts(year, month, 5, rng, (9, 11)), spec.parttime[ym], "income_parttime",
                spec.employer, "employer", "Thu nhập làm thêm")  # fmt: skip
        if spec.family:
            add(_ts(year, month, 1, rng, (18, 21)), spec.family, "income_family",
                "Gia đình", "family", "Gia đình gửi")  # fmt: skip

        for biller, amount, category, due_day in (
            ("Nhà mạng di động", spec.phone_bill, "bill_phone", 10),
            ("Điện nước phòng trọ", spec.utility_bill, "bill_utility", 15),
        ):
            late = category == "bill_utility" and ym in spec.late_bill_months
            paid_day = due_day + 3 if late else due_day - rng.randint(1, 4)
            ts = _ts(year, month, paid_day, rng, (8, 21))
            key = add(ts, -amount, category, biller, "biller", "Thanh toán hóa đơn")
            bills.append({"biller": biller, "amount": amount, "category": category,
                          "due_date": date(year, month, due_day).isoformat(),
                          "paid_date": ts.date().isoformat(), "key": key})  # fmt: skip

        s = spec.spending
        for total, count, names, category in (
            (_round(s.food * rng.uniform(0.95, 1.05)), 18, FOOD, "food"),
            (_round(s.transport * rng.uniform(0.9, 1.1)), 6, TRANSPORT, "transport"),
            (_round(s.entertainment * rng.uniform(0.9, 1.1)), 3, ENTERTAINMENT, "entertainment"),
            (_round(s.shopping * spec.shopping_spikes.get(ym, 1.0)), 3, SHOPPING, "shopping"),
        ):
            if total <= 0:
                continue
            for day, amount in zip(_days(year, month, count, rng), _split(total, count, rng),
                                   strict=True):  # fmt: skip
                add(_ts(year, month, day, rng), -amount, category, rng.choice(names),
                    "merchant")  # fmt: skip

        # friends splitting a bill: money out, then most of it back
        day = rng.randint(3, 24)
        friend = rng.choice(FRIENDS)
        share = _round(rng.uniform(60_000, 150_000))
        add(_ts(year, month, day, rng, (19, 22)), -share * 3, "food", "Quán nướng", "merchant",
            "Đi ăn cùng bạn")  # fmt: skip
        add(_ts(year, month, day + 1, rng), share * 2, "p2p_in", friend, "p2p",
            "Bạn trả lại tiền ăn")  # fmt: skip

        for _ in range(spec.piggy_deposit_months.get(ym, 0)):
            day = rng.choice([6, 7, 20, 21])
            add(_ts(year, month, day, rng), -spec.piggy_deposit, "piggy_in",
                f"Heo đất: {spec.piggy_goal}", "piggy", "Nạp heo đất")  # fmt: skip

    rows.sort(key=lambda r: (r[0], r[1]))
    transactions: list[Transaction] = []
    tx_of_key: dict[int, str] = {}
    for i, (ts, key, amount, category, counterparty, kind, note) in enumerate(rows, start=1):
        tx_id = f"tx_{spec.short}_{i:04d}"
        tx_of_key[key] = tx_id
        transactions.append(Transaction(tx_id=tx_id, ts=ts, amount=amount, category=category,
                                        counterparty=counterparty, counterparty_type=kind,
                                        note=note))  # fmt: skip
    for bill in bills:
        bill["tx_id"] = tx_of_key[bill.pop("key")]
    for i, bill in enumerate(bills, start=1):
        bill["bill_id"] = f"bill_{spec.short}_{i:03d}"

    deposits = [t for t in transactions if t.category == "piggy_in"]
    piggy = {
        "piggy_id": f"piggy_{spec.short}",
        "goal_name": spec.piggy_goal,
        "goal_amount": spec.piggy_goal_amount,
        "saved_amount": -sum(t.amount for t in deposits),
        "created_at": deposits[0].ts.isoformat() if deposits else TODAY.isoformat(),
    }
    persona = Persona(
        persona_id=spec.persona_id,
        user_id=spec.user_id,
        display_name=spec.name,
        story_vi=spec.story_vi,
        suggested_questions=spec.suggested_questions,
    )
    start = spec.final_balance - sum(t.amount for t in transactions)
    return PersonaData(persona, transactions, bills, piggy, start)


def build_all() -> dict[str, PersonaData]:
    return {spec.user_id: build(spec) for spec in SPECS}


def export(window: list[tuple[int, int]] = WINDOW) -> dict:
    """Everything the API and the web need about the demo personas, as JSON-ready data."""
    from alune.ml.features.core import Bill, core_features

    out: dict = {"generated_for": TODAY.isoformat(), "window_months": len(window), "personas": []}
    for data in build_all().values():
        bills = [Bill(b["bill_id"], b["due_date"], b["paid_date"], b["tx_id"]) for b in data.bills]
        out["personas"].append(
            {
                "persona": data.persona.model_dump(mode="json"),
                "start_balance": data.start_balance,
                "balance": data.balance,
                "piggy": data.piggy,
                "bills": data.bills,
                "features": [
                    f.model_dump(mode="json")
                    for f in core_features(data.transactions, bills, window)
                ],
                # "cash" only concerns the records a session writes (alune/records.py)
                "transactions": [
                    t.model_dump(mode="json", exclude={"cash"}) for t in data.transactions
                ],
            }
        )
    return out
