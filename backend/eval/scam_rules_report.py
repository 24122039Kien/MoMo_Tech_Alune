# ruff: noqa: E501 (Markdown table rows)
"""
How each Scam Guard rule behaves on real messages (SpamAssassin's mass-check idea):
how many scam and legitimate messages of the TRAINING split it fires on. Then the whole
rule layer once on the test split (near-duplicates of train removed) and on the 22 Alune
scenarios. Tune rules on the training table only.

    cd backend
    python -m eval.scam_rules_report

Writes eval/reports/scam_rules.md and .json. Downloads the dataset (CC BY 4.0), keeps
nothing of it.
"""

import json

import httpx

from alune.scam.rules import check, load_rules
from eval.scam_llm_benchmark import (
    DATA,
    REPORTS,
    SETS_FILE,
    near_duplicate_filter,
    read_csv,
    scores,
)


def per_rule(rows: list[tuple[str, int]]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    n_scam = sum(lab for _, lab in rows)
    n_legit = len(rows) - n_scam
    for msg, lab in rows:
        for code in check(msg).codes:
            r = out.setdefault(code, {"scam": 0, "legit": 0})
            r["scam" if lab else "legit"] += 1
    for r in out.values():
        r["scam_rate"] = round(r["scam"] / n_scam, 3)
        r["legit_rate"] = round(r["legit"] / n_legit, 3)
        r["precision"] = round(r["scam"] / (r["scam"] + r["legit"]), 3)
    return dict(sorted(out.items(), key=lambda kv: -kv[1]["scam"]))


def layer(rows: list[tuple[str, int]]) -> dict:
    risks = [(lab, check(msg).risk) for msg, lab in rows]
    return {
        "high": scores([(lab, r == "high") for lab, r in risks]),
        "medium_or_high": scores([(lab, r != "low") for lab, r in risks]),
    }


def main() -> None:
    with httpx.Client(timeout=60) as client:
        train = read_csv(client.get(f"{DATA}/train.csv").raise_for_status().text)
        test = read_csv(client.get(f"{DATA}/test.csv").raise_for_status().text)
    train = list(dict.fromkeys(train))  # exact duplicates once, as in the notebook
    test_clean = near_duplicate_filter([m for m, _ in train], test)
    scenarios = json.loads(SETS_FILE.read_text(encoding="utf-8"))["scenarios"]
    scen_rows = [(s["message"], s["label"]) for s in scenarios]

    rules = per_rule(train)
    result = {
        "rules_in_file": len(load_rules().signals) + len(load_rules().combos) + 1,
        "train_per_rule": rules,
        "train": layer(train),
        "test_clean": layer(test_clean),
        "scenarios": layer(scen_rows),
        "scenario_details": [
            {
                "scenario": s["scenario"],
                "label": s["label"],
                "risk": (r := check(s["message"])).risk,
                "codes": sorted(r.codes),
            }
            for s in scenarios
        ],
    }
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "scam_rules.json").write_text(
        json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8"
    )

    def row(name, d):
        h, m = d["high"], d["medium_or_high"]
        return (
            f"| {name} | {h['n']} | {h['precision']:.3f} / {h['recall']:.3f} / {h['false_positive_rate']} "
            f"| {m['precision']:.3f} / {m['recall']:.3f} / {m['false_positive_rate']} |"
        )

    rule_rows = "\n".join(
        f"| `{c}` | {r['scam']} ({r['scam_rate']:.1%}) | {r['legit']} ({r['legit_rate']:.1%}) | {r['precision']:.2f} |"
        for c, r in rules.items()
    )
    scen = "\n".join(
        f"| {d['scenario']} | {'scam' if d['label'] else 'ordinary'} | {d['risk']} | {', '.join(d['codes']) or '-'} |"
        for d in result["scenario_details"]
    )
    report = f"""# Scam Guard rules: measured

Rule file `alune/scam/rules.yaml`. Train {len(train)} messages (exact duplicates removed),
test {len(test_clean)} (near-duplicates of train removed), 22 Alune scenarios.
Label 1 of the dataset is "scam or spam", so rules aimed at scams only miss pure spam ads.

## Whole rule layer

Precision / recall / false positive rate.

| Set | N | Alert = high | Alert = medium or high |
|---|---|---|---|
{row("train (rules written with it)", result["train"])}
{row("test, clean (not used to write rules)", result["test_clean"])}
{row("Alune scenarios (not used to write rules)", result["scenarios"])}

## Each rule on the training split

| Rule | Scam messages hit | Legitimate messages hit | Precision |
|---|---|---|---|
{rule_rows}

## Scenarios

| Scenario | Truth | Risk | Rules |
|---|---|---|---|
{scen}
"""
    (REPORTS / "scam_rules.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
