"""Theorem 1, the batch order, the latency cap and the review's v1 counterexample, on the decision engine."""
from itertools import product

import config
import coordinator as co

A, R, M, INF = config.APPROVE, config.REJECT, config.MALFORMED, float("inf")
COND = config.CONDITIONS


def case(prim, adv=(A, A, A), adv_t=(0.1, 0.2, 0.3), back=None, label="compliant"):
    arr = {r: (v, t) for r, v, t in zip(config.ADVISERS, adv, adv_t)}
    for c in COND:
        arr[config.PRIMARY[c]] = prim[c]
    return co.Case("d", label, "S", ("S", "low"), arr, back or {c: (A, 0.2) for c in COND})


def params(sub, D=1.0, Db=1.0, bind=False):
    return co.Params({c: D for c in COND}, {c: Db for c in COND}, dict(zip(COND, sub)), True, bind)


GRID = (0.10, 0.40, 0.80, 0.99, 1.00, 1.10, 1.20, 1.60, 2.00, 2.50, INF)


def test_theorem1_exhaustive():
    n = flips = 0
    for sub in product((False, True), repeat=2):
        p = params(sub)
        for pv in product((A, R, M), repeat=2):
            for bv in product((A, R, M), repeat=2):
                for times in product(GRID, repeat=2):
                    for adv in ((A, A, A), (R, A, A), (A, R, R)):
                        prim = {c: (v, t if v != M else INF) for c, v, t in zip(COND, pv, times)}
                        back = {c: (v, 0.2 if v != M else INF) for c, v in zip(COND, bv)}
                        k = case(prim, adv=adv, back=back)
                        o = co.vetokeep(k, p)
                        n += 1
                        assert o.time <= max(p.D[c] + (p.Db[c] if p.substitute[c] else 0) for c in COND) + 1e-9
                        if o.decision == co.RELEASE and co.reference(k) == co.BLOCK:
                            flips += 1
                            assert any(p.substitute[c] and k.arrivals[config.PRIMARY[c]][0] in (R, M)
                                       and k.backups[c][0] == A for c in COND)
                        if not any(sub):
                            assert not (o.decision == co.RELEASE and co.reference(k) == co.BLOCK)
                        if o.decision == co.RELEASE:          # every release has an approval for every condition
                            for c in COND:
                                pv_c, pt_c = k.arrivals[config.PRIMARY[c]]
                                ok_p = pv_c == A and pt_c <= o.time
                                ok_b = p.substitute[c] and c in o.backups and k.backups[c][0] == A
                                assert ok_p or ok_b
    assert n == 4 * 9 * 9 * 121 * 3 and flips > 0


def test_advisers_never_decide():
    k = case({c: (A, 0.5) for c in COND}, adv=(R, R, R))
    assert co.vetokeep(k, params((False, False))).decision == co.RELEASE


def test_v1_rule_reproduces_the_review_grid():
    """Review grid: arrivals 0.1, 0.2, 0.3, 0.4, 0.8; one role moved to 1.6; deadline 1.0; backup answers at 1.2."""
    base = {"general": 0.1, "formatting": 0.2, "content": 0.3, "compliance": 0.4, "privacy": 0.8}
    p = params((True, True), D=1.0, Db=1.0, bind=True)
    flips, sizes = 0, 0
    for delayed in config.INITIAL_ROLES:
        names = list(config.INITIAL_ROLES) + ([delayed + "_backup"] if delayed in COND else [])
        for v in product((A, R), repeat=len(names)):
            votes = dict(zip(names, v))
            sizes += 1

            def mk(times):
                arr = {r: (votes[r], times[r]) for r in config.INITIAL_ROLES}
                back = {c: (votes.get(c + "_backup", A), 0.2) for c in COND}
                return co.Case("g", "privacy", "S", ("S", "low"), arr, back)
            before = co.vetokeep(mk(base), p).decision
            after = co.vetokeep(mk({**base, delayed: 1.6}), p).decision
            if before == co.BLOCK and after == co.RELEASE:
                flips += 1
    assert sizes == 224 and flips == 5


def test_batch_order_reject_beats_approval_and_timer():
    k = case({"privacy": (R, 1.0), "compliance": (A, 0.5)})
    assert co.vetokeep(k, params((True, True))).decision == co.BLOCK
    k = case({"privacy": (A, 1.0), "compliance": (A, 0.5)})
    assert co.vetokeep(k, params((False, False))).decision == co.RELEASE   # approval at the deadline counts


def test_strict_defers_at_the_deadline_and_backup_window():
    k = case({"privacy": (A, INF), "compliance": (A, 0.5)})
    o = co.vetokeep(k, params((False, False)))
    assert o.decision == co.DEFER and o.time == 1.0
    o = co.vetokeep(k, params((True, False)))
    assert o.decision == co.RELEASE and abs(o.time - 1.2) < 1e-9 and o.backups == ("privacy",)


def test_late_primary_reject_inside_window_blocks():
    k = case({"privacy": (R, 1.1), "compliance": (A, 0.5)}, back={c: (A, 0.5) for c in COND})
    assert co.vetokeep(k, params((True, True))).decision == co.BLOCK


def test_baselines():
    k = case({"privacy": (R, 5.0), "compliance": (A, 0.4)})
    assert co.first_k(k, 3).decision == co.RELEASE
    assert co.first_k(k, 5).decision == co.BLOCK
    assert co.fixed_timeout(k, 2.0, True).decision == co.RELEASE
    assert co.fixed_timeout(k, 2.0, False).decision == co.DEFER
    assert co.reference(k) == co.BLOCK


def test_checks_module():
    import checks
    t = checks.theorem1_enumeration()
    assert t["cases"] == 4 * 9 * 9 * 121 * 3
    assert t["flips"] == t["flips_explained"] > 0
    assert t["flips_without_certified_group"] == 0 and t["releases_without_approval"] == 0
    assert t["max_time_over_cap"] <= 1e-9
    assert checks.review_grid("v1") == {"rule": "v1", "pairs": 224, "block_to_release": 5, "of_which_adviser": 3}
    assert checks.review_grid("strict")["block_to_release"] == 0
    assert checks.review_grid("vetokeep_all_certified")["of_which_adviser"] == 0
