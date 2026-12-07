from mlops.drift import psi
from mlops.gate import passes
from mlops.latency import percentile


def test_psi_is_zero_for_the_same_shares_and_large_for_a_shift():
    assert psi(["a", "b"] * 50, ["a", "b"] * 10) == 0
    assert psi(["a", "b"] * 50, ["a"] * 95 + ["b"] * 5) > 0.25


def test_gate_allows_noise_and_blocks_a_worse_model():
    assert passes(0.88, 0.89)
    assert passes(0.95, 0.89)
    assert not passes(0.87, 0.89)


def test_percentile():
    values = [float(i) for i in range(1, 101)]
    assert percentile(values, 0.0) == 1
    assert percentile(values, 1.0) == 100
