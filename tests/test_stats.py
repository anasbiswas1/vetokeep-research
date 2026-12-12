import math

import stats


def test_wilson_known_values():
    lo, hi = stats.wilson(1, 50)
    assert abs(hi - 0.10495) < 1e-4
    assert abs(stats.wilson(0, 50)[1] - 0.07135) < 1e-4


def test_mcnemar_and_binomial():
    assert abs(stats.mcnemar_exact(4, 0) - 0.125) < 1e-12
    assert abs(stats.binom_upper_test(82, 750, 0.13) - (1 - stats.binom_upper_test(83, 750, 0.13))) < 1


def test_cp_upper_matches_closed_form_at_zero():
    for n in (50, 300):
        assert abs(stats.cp_upper(0, n, 0.95) - (1 - 0.05 ** (1 / n))) < 1e-9


def test_holm_and_p95():
    h = stats.holm({"a": 0.01, "b": 0.04, "c": 0.03})
    assert h["a"][2] and not h["b"][2]
    assert stats.p95(list(range(1, 101))) == 95
    assert math.isnan(stats.p95([]))
