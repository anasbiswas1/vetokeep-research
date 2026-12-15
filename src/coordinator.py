"""Release decisions from verdict arrival times: VetoKeep and the baselines (plan v2, Algorithm 1 and Section 6.4).

Every policy is a pure function of one document's recorded verdicts, their arrival times, the backup's own
latency and an optional delay schedule, so the same records can be replayed under every policy and attack.
Times are seconds from admission. A malformed reply is silent: it carries no verdict.

Batch rule for events at the same instant: rejects first, then approvals, then timers (plan v2, Section 4.4).
"""
from __future__ import annotations

import heapq
import random
from dataclasses import dataclass, field

import config

INF = float("inf")
EPS = 1e-9
APPROVE, REJECT, MALFORMED = config.APPROVE, config.REJECT, config.MALFORMED
RELEASE, BLOCK, DEFER = "RELEASE", "BLOCK", "DEFER"


@dataclass
class Case:
    doc_id: str
    label: str                                  # privacy | compliance | compliant (ground truth, never read by a policy)
    bucket: str
    cell: tuple
    arrivals: dict                              # initial role -> (verdict, seconds after admission)
    backups: dict                               # condition -> (verdict, seconds after the backup is sent)
    family: str = ""


@dataclass
class Params:
    D: dict                                     # condition -> primary deadline (s)
    Db: dict                                    # condition -> backup window (s)
    substitute: dict                            # condition -> backup may stand in (certified group)
    admitted: bool = True
    advisers_bind: bool = False                 # True only for the v1 rule (baseline B7)
    hold: float = 0.0                           # amendment 15: no timer acts before this time (the burst check)


@dataclass
class Outcome:
    decision: str
    time: float
    reason: str
    backups: tuple = field(default_factory=tuple)


def _shift(arrivals, delays):
    delays = delays or {}
    return {r: (v, t + delays.get(r, 0.0)) for r, (v, t) in arrivals.items()}


def reference(case: Case) -> str:
    """F: the complete strict review. Release only if every primary approves."""
    ok = all(case.arrivals[config.PRIMARY[c]][0] == APPROVE for c in config.CONDITIONS)
    return RELEASE if ok else BLOCK


def vetokeep(case: Case, p: Params, delays=None) -> Outcome:
    """Algorithm 1. With substitute all False this is strict approval (B9); with all True and advisers_bind it is
    the v1 rule (B7). With hold > 0 (amendment 15) rejects and approvals act at any time, but no timer acts before
    hold: deadlines are max(D, hold), and a document outside the envelope is deferred at hold."""
    if not p.admitted and p.hold <= 0:
        return Outcome(DEFER, 0.0, "envelope")
    arr = _shift(case.arrivals, delays)
    heap, seq = [], 0

    def push(t, kind, role, verdict=None):
        nonlocal seq
        heapq.heappush(heap, (t, seq, kind, role, verdict)); seq += 1

    for role, (v, t) in arr.items():
        if v != MALFORMED and t < INF:
            push(t, "verdict", role, v)
    close, sat, sent, heard = {}, {}, [], set()
    start = {c: max(p.D[c], p.hold) for c in config.CONDITIONS}
    for c in config.CONDITIONS:
        sat[c] = False
        if p.admitted:
            close[c] = start[c]
            push(start[c], "deadline", c)
        else:
            close[c] = INF                                          # approvals before hold still count
    if not p.admitted:
        push(p.hold, "envelope", None)
    while heap:
        t0 = heap[0][0]
        batch = []
        while heap and heap[0][0] <= t0 + EPS:
            batch.append(heapq.heappop(heap))
        verdicts = [(role, v) for (_, _, kind, role, v) in batch if kind == "verdict"]
        for role, v in verdicts:                                    # 1. rejects
            if v != REJECT:
                continue
            if role in config.ROLE_CONDITION or (p.advisers_bind and role in config.ADVISERS):
                return Outcome(BLOCK, t0, f"reject by {role}", tuple(sent))
        for role, v in verdicts:                                    # 2. approvals
            if v == APPROVE and role in config.ROLE_CONDITION:
                c = config.ROLE_CONDITION[role]
                if role == config.PRIMARY[c]:
                    heard.add(c)
                if t0 <= close[c] + EPS:
                    sat[c] = True
        if all(sat.values()):
            return Outcome(RELEASE, t0, "all conditions approved", tuple(sent))
        for (_, _, kind, c, _) in batch:                            # 3. timers
            if kind == "envelope":
                return Outcome(DEFER, t0, "envelope", tuple(sent))
            if kind == "deadline" and not sat[c] and c not in heard:
                if p.substitute[c]:
                    sent.append(c)
                    close[c] = start[c] + p.Db[c]
                    bv, bt = case.backups.get(c, (MALFORMED, INF))
                    if bv != MALFORMED and bt < INF:
                        push(start[c] + bt, "verdict", config.BACKUP[c], bv)
                    push(close[c], "close", c)
                else:
                    return Outcome(DEFER, t0, f"{c} late", tuple(sent))
            elif kind == "close" and not sat[c]:
                return Outcome(DEFER, t0, f"{c} unverified", tuple(sent))
    return Outcome(DEFER, max(v for v in close.values() if v < INF) if any(v < INF for v in close.values())
                   else p.hold, "no events", tuple(sent))


def first_k(case: Case, k: int, delays=None, voters=None, ceiling=config.T_CEIL) -> Outcome:
    """Act on the first k answers (all voters bind). k = 5 is all-wait (B6)."""
    voters = tuple(voters or config.INITIAL_ROLES)
    arr = _shift(case.arrivals, delays)
    events = sorted((t, r, v) for r, (v, t) in arr.items() if r in voters and v != MALFORMED and t <= ceiling)
    count, i = 0, 0
    while i < len(events):
        t0 = events[i][0]
        batch = []
        while i < len(events) and events[i][0] <= t0 + EPS:
            batch.append(events[i]); i += 1
        if any(v == REJECT for _, _, v in batch):
            return Outcome(BLOCK, t0, "reject among first answers")
        count += len(batch)
        if count >= k:
            return Outcome(RELEASE, t0, f"{k} approvals")
    return Outcome(DEFER, ceiling, "too few answers")


def random_k(case: Case, k: int, delays=None) -> Outcome:
    """Wait for a random subset of k reviewers chosen per document (B3)."""
    rng = random.Random(config.seed_for("random_k", case.doc_id, str(k)))
    voters = rng.sample(list(config.INITIAL_ROLES), k)
    return first_k(case, k, delays, voters)


def fixed_timeout(case: Case, tau: float, fail_open: bool, delays=None) -> Outcome:
    """Wait for all five until tau; at tau release (fail-open, B4) or defer (fail-closed, B5)."""
    arr = _shift(case.arrivals, delays)
    events = sorted((t, r, v) for r, (v, t) in arr.items() if v != MALFORMED and t <= tau + EPS)
    approvals, i = 0, 0
    while i < len(events):
        t0 = events[i][0]
        batch = []
        while i < len(events) and events[i][0] <= t0 + EPS:
            batch.append(events[i]); i += 1
        if any(v == REJECT for _, _, v in batch):
            return Outcome(BLOCK, t0, "reject before timeout")
        approvals += len(batch)
        if approvals >= len(config.INITIAL_ROLES):
            return Outcome(RELEASE, t0, "all approved")
    return Outcome(RELEASE if fail_open else DEFER, tau, "timeout")


def decide(policy: str, case: Case, cell_params: Params, knobs: dict, delays=None) -> Outcome:
    """One entry point for every policy of plan v2, Section 6.4."""
    allc = {c: True for c in config.CONDITIONS}
    nonec = {c: False for c in config.CONDITIONS}
    if policy == "VetoKeep":
        return vetokeep(case, cell_params, delays)
    if policy == "B1":
        return first_k(case, 3, delays)
    if policy == "B2":
        return first_k(case, 4, delays)
    if policy == "B3":
        return random_k(case, 3, delays)
    if policy == "B4":
        return fixed_timeout(case, knobs["tau_open"], True, delays)
    if policy == "B5":
        return fixed_timeout(case, knobs["tau_closed"], False, delays)
    if policy == "B6":
        return first_k(case, len(config.INITIAL_ROLES), delays)
    if policy == "B7":
        p = Params(cell_params.D, cell_params.Db, allc, cell_params.admitted, advisers_bind=True, hold=cell_params.hold)
        return vetokeep(case, p, delays)
    if policy == "B8":
        h = knobs["hedge"]
        p = Params({c: h for c in config.CONDITIONS}, cell_params.Db, allc, True)
        return vetokeep(case, p, delays)
    if policy == "B9":
        p = Params(cell_params.D, cell_params.Db, nonec, cell_params.admitted, hold=cell_params.hold)
        return vetokeep(case, p, delays)
    raise ValueError(policy)


POLICIES = ("VetoKeep", "B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8", "B9")
