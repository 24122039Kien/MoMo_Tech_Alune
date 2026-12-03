"""
The harness gate in CI: every eval case, no model, scored by code (eval/harness_gate.py).

A sensor that passed in eval/harness_baseline.json may not fail again. When this test fails,
the message names the case and the sensor; reproduce with
`python -m eval.harness_gate --case <ID>` (answer, sensors, exit, trace).
"""

import asyncio

from eval.harness_gate import SENSORS, answer_all, load_baseline, passed, regressions
from eval.run_eval import load_cases


def test_no_case_loses_a_sensor_it_passed() -> None:
    results = asyncio.run(answer_all(load_cases()))
    lost = regressions(load_baseline(), passed(results))
    assert not lost, (
        f"The harness ratchet went back on {len(lost)} check(s): {', '.join(lost)}. "
        "Run `python -m eval.harness_gate --case <ID>` to see the answer and trace. Fix the "
        "code; only if the old pass was wrong, run with --update --accept-regression and say "
        "why in the PR."
    )


def test_the_baseline_covers_every_case_and_names_only_known_sensors() -> None:
    baseline = load_baseline()
    assert set(baseline) == {case.id for case in load_cases()}, "run --update after adding cases"
    assert all(set(names) <= set(SENSORS) for names in baseline.values())


def test_the_ratchet_reports_only_what_was_lost() -> None:
    before = {"A": ["answered", "decision"], "B": ["answered"]}
    after = {"A": ["answered"], "B": ["answered", "decision"]}
    assert regressions(before, after) == ["A:decision"]
    assert regressions(after, before) == ["B:decision"]
