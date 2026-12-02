"""
Offline score of the K2 rules (alune/transfer_read.py read_rules) on eval/transfer_cases.yaml.

    cd backend
    python -m eval.transfer_eval

No model and no network: the rules only. Prints per-field exact-match accuracy, how often a
wrong value came with confidence >= SURE (the dangerous case: the web would not ask the user
to check it), and what happened to the ambiguous cases. Writes eval/reports/transfer_rules.md.
"""

from pathlib import Path

import yaml

from alune import transfer_scan
from alune.transfer_read import TransferReading, read_rules

CASES = Path(__file__).with_name("transfer_cases.yaml")
REPORT = Path(__file__).with_name("reports") / "transfer_rules.md"
STYLES = ("normal", "teencode", "no_diacritics", "screenshot_text")
REQUIRED = ("id", "style", "text", "bank", "account", "name", "amount", "note", "ambiguous")
# (field in TransferReading, key in the ground truth)
FIELDS = (
    ("bank", "bank"),
    ("recipient_account", "account"),
    ("recipient_name", "name"),
    ("amount", "amount"),
    ("note", "note"),
)


def load_cases(path: Path = CASES) -> list[dict]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def gate(reading: TransferReading) -> str | None:
    """The same check as transfer_scan.scan: None means a transfer would be proposed."""
    missing = []
    if reading.amount is None:
        missing.append("amount")
    if not (reading.recipient_account or reading.recipient_name):
        missing.append("recipient")
    return transfer_scan._issue(reading, missing, transfer_scan.unsure_fields(reading))


def score(cases: list[dict]) -> dict:
    per_field = {key: {"ok": 0, "total": 0, "wrong_sure": 0, "wrong": []} for _, key in FIELDS}
    per_style = {s: {"ok": 0, "total": 0} for s in STYLES}
    ambiguous = []
    for case in cases:
        reading = read_rules(case["text"])
        wrong_here = 0
        for attr, key in FIELDS:
            got = getattr(reading, attr)
            want = case[key]
            stats = per_field[key]
            stats["total"] += 1
            per_style[case["style"]]["total"] += 1
            # a value the message gives two answers for is handed to the user: right to leave open
            asked = attr in reading.conflicts and want is None
            if got == want or asked:
                stats["ok"] += 1
                per_style[case["style"]]["ok"] += 1
                continue
            wrong_here += 1
            conf = reading.confidence.get(attr, 0.0) if got is not None else 0.0
            if got is not None and conf >= transfer_scan.SURE:
                stats["wrong_sure"] += 1
            stats["wrong"].append((case["id"], want, got, conf))
        if case["ambiguous"]:
            issue = gate(reading)
            ambiguous.append(
                {
                    "id": case["id"],
                    "handled": "asks the user" if issue else "proposes a transfer",
                    "wrong_fields": wrong_here,
                    "amount": reading.amount,
                    "account": reading.recipient_account,
                }
            )
    return {"fields": per_field, "styles": per_style, "ambiguous": ambiguous}


def render(cases: list[dict], result: dict) -> str:
    n = len(cases)
    lines = [
        "# Transfer reading: rules on the ground-truth set",
        "",
        f"Cases: {n} (`eval/transfer_cases.yaml`). Rules only, no model. "
        f"SURE = {transfer_scan.SURE}.",
        "",
        "## Per-field exact match",
        "",
        "| field | correct | accuracy | wrong with conf >= SURE |",
        "|---|---|---|---|",
    ]
    total_ok = total = total_sure = 0
    for _, key in FIELDS:
        s = result["fields"][key]
        total_ok += s["ok"]
        total += s["total"]
        total_sure += s["wrong_sure"]
        acc = s["ok"] / s["total"]
        lines.append(f"| {key} | {s['ok']}/{s['total']} | {acc:.0%} | {s['wrong_sure']} |")
    lines.append(f"| **all** | {total_ok}/{total} | {total_ok / total:.0%} | **{total_sure}** |")

    lines += ["", "## By style (all fields)", "", "| style | correct | accuracy |", "|---|---|---|"]
    for style in STYLES:
        s = result["styles"][style]
        if s["total"]:
            lines.append(f"| {style} | {s['ok']}/{s['total']} | {s['ok'] / s['total']:.0%} |")

    lines += ["", "## Ambiguous cases", "", "| id | handled | amount read | account read |"]
    lines.append("|---|---|---|---|")
    for a in result["ambiguous"]:
        lines.append(f"| {a['id']} | {a['handled']} | {a['amount']} | {a['account']} |")

    lines += [
        "",
        "## Wrong values",
        "",
        "| field | id | expected | got | conf |",
        "|---|---|---|---|---|",
    ]
    for _, key in FIELDS:
        for case_id, want, got, conf in result["fields"][key]["wrong"]:
            lines.append(f"| {key} | {case_id} | {want} | {got} | {conf:.2f} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    cases = load_cases()
    result = score(cases)
    text = render(cases, result)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(text, encoding="utf-8")
    print(text)
    print(f"Report: {REPORT}")


if __name__ == "__main__":
    main()
