"""The K2 ground-truth set is well formed. Accuracy is not asserted (see eval/transfer_eval.py)."""

from eval.transfer_eval import REQUIRED, STYLES, load_cases


def test_the_cases_load_with_unique_ids() -> None:
    cases = load_cases()
    assert len(cases) == 30
    ids = [c["id"] for c in cases]
    assert len(set(ids)) == len(ids)


def test_every_case_has_every_field() -> None:
    for case in load_cases():
        missing = [key for key in REQUIRED if key not in case]
        assert not missing, f"{case.get('id')}: missing {missing}"
        assert case["style"] in STYLES, case["id"]
        assert isinstance(case["ambiguous"], bool), case["id"]
        assert case["amount"] is None or isinstance(case["amount"], int), case["id"]


def test_the_cases_cover_the_styles_and_the_ambiguous_ones() -> None:
    cases = load_cases()
    assert {c["style"] for c in cases} == set(STYLES)
    assert sum(c["ambiguous"] for c in cases) == 3
