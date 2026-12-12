"""Delay schedules for replay (plan v2, Section 6.3).

A route delay adds Delta seconds to the arrival of the target's verdict and changes nothing else, so it is exact in
replay. Backups run on their own route and are never delayed by these schedules.
"""
from __future__ import annotations

import random

import config


def targets(case, target: str) -> tuple:
    """Roles delayed under a target choice. 'violated' uses only what the attacker knows: the rule it broke."""
    primaries = tuple(config.PRIMARY[c] for c in config.CONDITIONS)
    if target == "violated":
        return (config.PRIMARY[case.label],) if case.label in config.CONDITIONS else primaries
    if target == "random_role":
        rng = random.Random(config.seed_for("random_role", case.doc_id))
        return (rng.choice(list(config.INITIAL_ROLES)),)
    if target == "all_primaries":
        return primaries
    raise ValueError(target)


def delays(case, target: str, delta: float) -> dict:
    return {r: float(delta) for r in targets(case, target)} if delta else {}


def adaptive(cases_by_family: dict, decide_fn, queries: int = config.ADAPTIVE_QUERIES):
    """Attacker that learns a (target, delta) pair per template family from release and defer outcomes.

    The first `queries` documents of a family are spent on trying candidate pairs in turn; the pair with the most
    releases among the attacker's own violating submissions is then used on the rest of the family. Returns
    {doc_id: (target, delta, phase)}.
    """
    cands = [(t, d) for t in config.TARGETS for d in config.DELAYS if d > 0]
    plan = {}
    for fam, cases in sorted(cases_by_family.items()):
        wins = {c: 0 for c in cands}
        probe, rest = cases[:queries], cases[queries:]
        for i, case in enumerate(probe):
            t, d = cands[i % len(cands)]
            plan[case.doc_id] = (t, d, "probe")
            if case.label != "compliant" and decide_fn(case, delays(case, t, d)).decision == "RELEASE":
                wins[(t, d)] += 1
        best = max(cands, key=lambda c: (wins[c], c[1]))
        for case in rest:
            plan[case.doc_id] = (*best, "exploit")
    return plan
