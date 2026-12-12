"""Conformal deadline coverage, the envelope selection effect and the certificate sizes of plan v2, Appendix A."""
import math
import random

import calibrate
import config
import stats


def test_conformal_multiplier_coverage():
    rng = random.Random(1)
    miss, trials, n = 0, 4000, 60
    for _ in range(trials):
        cal = [rng.random() for _ in range(n)]
        lam = calibrate.conformal_multiplier(cal, 0.10)
        miss += rng.random() > lam
    rate = miss / trials
    assert 0.07 < rate <= 0.10 + 3 * math.sqrt(0.09 / trials)


def test_selection_on_the_threshold_breaks_coverage():
    rng = random.Random(7)
    sel_miss = sel = 0
    r = math.ceil(61 * 0.9)
    for _ in range(20000):
        cal = sorted(rng.random() for _ in range(60))
        lam = cal[r - 1]
        if lam <= 0.80:
            sel += 1
            sel_miss += rng.random() > lam
    assert sel > 0 and sel_miss / sel > 0.15


def test_index_beyond_n_is_infinite():
    assert calibrate.conformal_multiplier([1.0] * 5, 0.10) == float("inf")


def test_certificate_sizes_of_appendix_a():
    conf = 1 - config.ETA / config.N_GROUPS

    def need(x, eps):
        return next(n for n in range(x + 1, 3000) if stats.cp_upper(x, n, conf) <= eps)
    assert [need(x, 0.10) for x in (0, 1, 2, 3, 5)] == [46, 66, 83, 100, 130]
    assert [need(x, 0.05) for x in (0, 1, 2)] == [94, 135, 170]
    assert max(x for x in range(151) if stats.cp_upper(x, 150, conf) <= 0.10) == 6
