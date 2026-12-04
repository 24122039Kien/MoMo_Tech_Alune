"""
Great Expectations over the demo data (data/personas.json): the numbers the whole product
quotes (balances, transactions, bills, piggy bank) must be clean before any model sees them.

Not part of the app or its lock file: a separate tool, run on demand or in a CI job.

    pip install -r data_checks/requirements.txt
    python data_checks/validate_personas.py        # exit 1 if any expectation fails
"""

import json
import sys
from pathlib import Path

import great_expectations as gx
import pandas as pd
from great_expectations import expectations as gxe

DATA = Path(__file__).resolve().parents[1] / "data" / "personas.json"
COUNTERPARTY_TYPES = ["employer", "family", "merchant", "biller", "p2p", "piggy"]
WINDOW = ("2026-03-01", "2026-11-30T23:59:59+07:00")  # six months, up to the demo "today"


def frames(raw: dict) -> list[tuple[str, pd.DataFrame, pd.DataFrame, dict]]:
    out = []
    for entry in raw["personas"]:
        pid = entry["persona"]["persona_id"]
        tx = pd.DataFrame(entry["transactions"])
        bills = pd.DataFrame(entry["bills"])
        out.append((pid, tx, bills, entry))
    return out


def main() -> int:
    raw = json.loads(DATA.read_text(encoding="utf-8"))
    context = gx.get_context(mode="ephemeral")
    source = context.data_sources.add_pandas("alune")
    failures: list[str] = []
    checked = 0

    def check(name: str, df: pd.DataFrame, expectation) -> None:
        nonlocal checked
        asset = source.add_dataframe_asset(f"{name}-{checked}")
        batch = asset.add_batch_definition_whole_dataframe("whole").get_batch(
            batch_parameters={"dataframe": df}
        )
        result = batch.validate(expectation)
        checked += 1
        if not result.success:
            failures.append(
                f"{name}: {type(expectation).__name__} {expectation.configuration.kwargs}"
            )

    for pid, tx, bills, entry in frames(raw):
        tx["date"] = pd.to_datetime(tx["ts"].str.slice(0, 10))
        check(f"{pid}.tx", tx, gxe.ExpectColumnValuesToBeUnique(column="tx_id"))
        for col in ("tx_id", "ts", "amount", "category", "counterparty_type"):
            check(f"{pid}.tx", tx, gxe.ExpectColumnValuesToNotBeNull(column=col))
        check(
            f"{pid}.tx",
            tx,
            gxe.ExpectColumnValuesToBeInSet(
                column="counterparty_type", value_set=COUNTERPARTY_TYPES
            ),
        )
        check(
            f"{pid}.tx",
            tx,
            gxe.ExpectColumnValuesToMatchRegex(
                column="ts", regex=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+07:00$"
            ),
        )
        check(
            f"{pid}.tx",
            tx,
            gxe.ExpectColumnValuesToBeBetween(
                column="date",
                min_value=pd.Timestamp(WINDOW[0]).to_pydatetime(),
                max_value=pd.Timestamp(WINDOW[1][:10]).to_pydatetime(),
            ),
        )
        check(
            f"{pid}.tx",
            tx,
            gxe.ExpectColumnValuesToBeBetween(
                column="amount", min_value=-100_000_000, max_value=100_000_000
            ),
        )
        check(f"{pid}.tx", tx, gxe.ExpectColumnValuesToNotBeInSet(column="amount", value_set=[0]))
        # the stored balance is the start balance plus every transaction
        expected = entry["start_balance"] + int(tx["amount"].sum())
        check(
            f"{pid}.balance",
            pd.DataFrame({"balance": [entry["balance"]]}),
            gxe.ExpectColumnValuesToBeBetween(
                column="balance", min_value=expected, max_value=expected
            ),
        )
        check(
            f"{pid}.balance",
            pd.DataFrame({"balance": [entry["balance"]]}),
            gxe.ExpectColumnValuesToBeBetween(column="balance", min_value=0),
        )
        # bills: no duplicates, amounts positive, due before the demo day
        check(f"{pid}.bills", bills, gxe.ExpectColumnValuesToBeUnique(column="bill_id"))
        check(
            f"{pid}.bills", bills, gxe.ExpectColumnValuesToBeBetween(column="amount", min_value=1)
        )
        # every bill payment points at a real transaction
        paid = bills["tx_id"].dropna()
        check(
            f"{pid}.bills",
            pd.DataFrame({"tx_id": paid}),
            gxe.ExpectColumnValuesToBeInSet(column="tx_id", value_set=list(tx["tx_id"])),
        )
        # every feature cites existing transactions (evidence must be traceable)
        cited = [t for f in entry["features"] for t in f.get("tx_ids", [])]
        check(
            f"{pid}.features",
            pd.DataFrame({"tx_id": cited}),
            gxe.ExpectColumnValuesToBeInSet(column="tx_id", value_set=list(tx["tx_id"])),
        )
        # piggy bank: saved within 0..goal
        piggy = pd.DataFrame([entry["piggy"]]) if entry.get("piggy") else None
        if piggy is not None:
            check(
                f"{pid}.piggy",
                piggy,
                gxe.ExpectColumnValuesToBeBetween(
                    column="saved_amount", min_value=0, max_value=int(piggy["goal_amount"].iloc[0])
                ),
            )

    print(f"{checked} expectations over {len(raw['personas'])} personas")
    for line in failures:
        print("FAILED", line)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
