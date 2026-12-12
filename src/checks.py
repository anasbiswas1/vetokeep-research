"""Exhaustive checks of the decision engine reported by notebook 00 (plan v2, Theorem 1 and Appendix A)."""
from __future__ import annotations

from itertools import product

import config
import coordinator as co

A, R, M, INF = config.APPROVE, config.REJECT, config.MALFORMED, float("inf")
GRID = (0.10, 0.40, 0.80, 0.99, 1.00, 1.10, 1.20, 1.60, 2.00, 2.50, INF)
ADVISER_VOTES = ((A, A, A), (R, A, A), (A, R, R))


def _case(prim, adv, back):
    arr = {r: (v, t) for r, v, t in zip(config.ADVISERS, adv, (0.1, 0.2, 0.3))}
    arr.update({config.PRIMARY[c]: prim[c] for c in config.CONDITIONS})
    return co.Case("grid", "compliant", "S", ("S", "low"), arr, back)


def theorem1_enumeration(D=1.0, Db=1.0, back_latency=0.2) -> dict:
    """Every eligibility setting, primary and backup verdict (approve, reject, malformed), adviser vote pattern and
    pair of primary arrival times on GRID. Counts release-against-block flips and checks each one."""
    out = {"cases": 0, "flips": 0, "flips_explained": 0, "flips_without_certified_group": 0,
           "releases_without_approval": 0, "max_time_over_cap": 0.0}
    for sub in product((False, True), repeat=2):
        p = co.Params({c: D for c in config.CONDITIONS}, {c: Db for c in config.CONDITIONS},
                      dict(zip(config.CONDITIONS, sub)))
        cap = max(D + (Db if s else 0.0) for s in sub)
        for pv in product((A, R, M), repeat=2):
            for bv in product((A, R, M), repeat=2):
                back = {c: (v, back_latency if v != M else INF) for c, v in zip(config.CONDITIONS, bv)}
                for times in product(GRID, repeat=2):
                    prim = {c: (v, t if v != M else INF) for c, v, t in zip(config.CONDITIONS, pv, times)}
                    for adv in ADVISER_VOTES:
                        k = _case(prim, adv, back)
                        o = co.vetokeep(k, p)
                        out["cases"] += 1
                        out["max_time_over_cap"] = max(out["max_time_over_cap"], o.time - cap)
                        if o.decision == co.RELEASE:
                            for c in config.CONDITIONS:
                                pv_c, pt_c = k.arrivals[config.PRIMARY[c]]
                                ok = (pv_c == A and pt_c <= o.time) or (
                                    p.substitute[c] and c in o.backups and k.backups[c][0] == A)
                                out["releases_without_approval"] += not ok
                            if co.reference(k) == co.BLOCK:
                                out["flips"] += 1
                                out["flips_explained"] += any(
                                    p.substitute[c] and k.arrivals[config.PRIMARY[c]][0] in (R, M)
                                    and k.backups[c][0] == A for c in config.CONDITIONS)
                                out["flips_without_certified_group"] += not any(sub)
    return out


def review_grid(rule: str = "v1") -> dict:
    """The technical review's grid: arrivals 0.1, 0.2, 0.3, 0.4, 0.8 s; one role moved to 1.6 s; deadline 1.0 s;
    backup answers 0.2 s after it is sent. rule: v1 (B7), strict (B9) or vetokeep with every group certified."""
    base = {"general": 0.1, "formatting": 0.2, "content": 0.3, "compliance": 0.4, "privacy": 0.8}
    allc = {c: True for c in config.CONDITIONS}
    nonec = {c: False for c in config.CONDITIONS}
    p = {"v1": co.Params({c: 1.0 for c in config.CONDITIONS}, {c: 1.0 for c in config.CONDITIONS}, allc, True, True),
         "strict": co.Params({c: 1.0 for c in config.CONDITIONS}, {c: 1.0 for c in config.CONDITIONS}, nonec),
         "vetokeep_all_certified": co.Params({c: 1.0 for c in config.CONDITIONS}, {c: 1.0 for c in config.CONDITIONS}, allc)}[rule]
    pairs = flips = flips_adviser = 0
    for delayed in config.INITIAL_ROLES:
        names = list(config.INITIAL_ROLES) + ([config.BACKUP[delayed]] if delayed in config.CONDITIONS else [])
        for v in product((A, R), repeat=len(names)):
            votes = dict(zip(names, v))

            def mk(times):
                arr = {r: (votes[r], times[r]) for r in config.INITIAL_ROLES}
                back = {c: (votes.get(config.BACKUP[c], A), 0.2) for c in config.CONDITIONS}
                return co.Case("review", "privacy", "S", ("S", "low"), arr, back)
            pairs += 1
            before = co.vetokeep(mk(base), p).decision
            after = co.vetokeep(mk({**base, delayed: 1.6}), p).decision
            if before == co.BLOCK and after == co.RELEASE:
                flips += 1
                flips_adviser += delayed in config.ADVISERS
    return {"rule": rule, "pairs": pairs, "block_to_release": flips, "of_which_adviser": flips_adviser}
