import pytest

from alune.ml.category.model import LOG_ENV, _model, classify, warm_up
from alune.ml.category.text import clean
from mlops import common, gate
from mlops.common import bootstrap_difference, groups
from mlops.drift import from_log, psi
from mlops.gate import passes
from mlops.latency import percentile


def test_psi_is_zero_for_the_same_shares_and_large_for_a_shift():
    assert psi(["a", "b"] * 50, ["a", "b"] * 10) == 0
    assert psi(["a", "b"] * 50, ["a"] * 95 + ["b"] * 5) > 0.25


def test_gate_allows_noise_and_blocks_a_worse_model():
    assert passes(0.88, 0.89)
    assert passes(0.95, 0.89)
    assert not passes(0.87, 0.89)


def test_gate_blocks_a_text_change_that_hurts_the_shipped_model(monkeypatch):
    """The candidate is judged on the same damaged notes, so comparing the two is not enough."""
    monkeypatch.setattr("sys.argv", ["gate"])
    with pytest.raises(SystemExit) as result:
        gate.main()
    assert result.value.code == 0
    monkeypatch.setattr(common, "clean", lambda note: clean(note).replace("d", ""))
    with pytest.raises(SystemExit) as result:
        gate.main()
    assert result.value.code == 1


def test_percentile():
    values = [float(i) for i in range(1, 101)]
    assert percentile(values, 0.0) == 1
    assert percentile(values, 1.0) == 100


def test_wordings_of_one_item_share_a_group():
    grouped = groups(["tra sua", "mua tra sua", "xyz abc"])
    assert grouped[0] == grouped[1]
    assert grouped[2] == "xyz abc"


def test_bootstrap_interval_contains_zero_only_for_a_small_difference():
    low, high = bootstrap_difference([True] * 100, [True] * 100)
    assert low == high == 0
    low, _ = bootstrap_difference([False] * 100, [True] * 60 + [False] * 40)
    assert low > 0


def test_prediction_log_keeps_the_answer_and_never_the_note(tmp_path, monkeypatch):
    log = tmp_path / "predictions.jsonl"
    monkeypatch.setenv(LOG_ENV, str(log))
    classify("tra sua tran chau 35k")
    classify("12345")  # no words: still recorded, as "none"
    text = log.read_text(encoding="utf-8")
    assert "tra sua" not in text and "chau" not in text and "35k" not in text
    labels, confidence = from_log(log)
    assert labels[1] == confidence[1] == "none"
    assert len(labels) == 2


def test_warm_up_loads_the_model_and_logs_nothing(tmp_path, monkeypatch):
    log = tmp_path / "predictions.jsonl"
    monkeypatch.setenv(LOG_ENV, str(log))
    _model.cache_clear()
    warm_up()
    assert _model.cache_info().currsize == 1
    assert not log.exists()


def test_nothing_is_logged_unless_asked(tmp_path, monkeypatch):
    monkeypatch.delenv(LOG_ENV, raising=False)
    monkeypatch.chdir(tmp_path)
    classify("tra sua")
    assert not list(tmp_path.iterdir())
