"""Cycle 3 (amendment 15): the burst reading, the hold in the decision rule, and the live load counter."""
import math
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import burst  # noqa: E402
import config  # noqa: E402
import coordinator as co  # noqa: E402

INF = math.inf
A, R = config.APPROVE, config.REJECT


def _rows(pass_name, docs):
    """docs: list of (doc_id, arrival, [durations of its calls])."""
    out = []
    for d, a, durs in docs:
        for k, dur in enumerate(durs):
            out.append({"pass": pass_name, "doc_id": d, "t_arrival": a, "t_done": dur, "role": f"r{k}", "inflight": 0})
    return pd.DataFrame(out)


def test_burst_counts_other_calls_dispatched_in_the_window():
    ini = _rows("p", [("a", 0.0, [10, 10]), ("b", 1.0, [10, 10, 10]), ("c", 7.0, [1])])
    f = burst.feature(ini, h=5.0)
    assert f["a"] == 3            # b's three calls arrive at 1 s, inside a's window; c arrives after it
    assert f["b"] == 2            # a's two calls are in flight at b's admission; c arrives after b's window
    assert f["c"] == 5            # all calls of a and b still in flight at 7 s


def test_burst_window_zero_is_the_admission_count():
    ini = _rows("p", [("a", 0.0, [10, 10]), ("b", 1.0, [10, 10, 10]), ("c", 20.0, [1])])
    f = burst.feature(ini, h=0.0)
    assert (f["a"], f["b"], f["c"]) == (0, 2, 0)


def test_burst_counts_junk_and_ignores_other_passes():
    ini = pd.concat([_rows("p", [("a", 0.0, [3])]), _rows("q", [("b", 0.0, [3, 3, 3, 3])])])
    junk = pd.DataFrame({"pass": ["p", "p", "q"], "send": [2.0, 9.0, 0.5], "end": [8.0, 12.0, 1.0]})
    f = burst.feature(ini, junk, h=5.0)
    assert f["a"] == 1            # one junk call inside the window; b is another pass
    assert f["b"] == 1


def test_burst_never_returned_call_runs_to_the_ceiling():
    ini = _rows("p", [("a", 0.0, [INF]), ("b", 100.0, [1])])
    assert burst.feature(ini, h=5.0)["b"] == 1


def test_apply_keeps_the_admission_count_and_is_idempotent():
    ini = _rows("p", [("a", 0.0, [10, 10]), ("b", 1.0, [10])]).assign(inflight=[0, 0, 2])
    bak = pd.DataFrame({"doc_id": ["a", "b"], "role": ["x", "x"], "inflight": [0, 2]})
    i1, b1 = burst.apply(ini, bak, h=5.0)
    i2, b2 = burst.apply(i1, b1, h=5.0)
    assert list(i1.inflight_arrival) == [0, 0, 2] and list(i2.inflight_arrival) == [0, 0, 2]
    assert list(b1.inflight) == [1, 2] and list(b2.inflight) == list(b1.inflight)


def _case(arr, backups=None):
    a = {r: (A, 1.0) for r in config.ADVISERS}
    a.update(arr)
    return co.Case("d", "compliant", "S", ("S", "low"), a, backups or {c: (A, 1.0) for c in config.CONDITIONS})


def _p(D=2.0, Db=3.0, sub=True, admitted=True, hold=5.0):
    return co.Params({c: D for c in config.CONDITIONS}, {c: Db for c in config.CONDITIONS},
                     {c: sub for c in config.CONDITIONS}, admitted, hold=hold)


def test_hold_release_before_hold_when_both_specialists_approve():
    o = co.vetokeep(_case({"privacy": (A, 3.0), "compliance": (A, 4.0)}), _p())
    assert (o.decision, o.time) == (co.RELEASE, 4.0)      # the 2 s deadline is lifted to 5 s


def test_hold_deadline_is_max_of_d_and_hold():
    o = co.vetokeep(_case({"privacy": (A, 3.0), "compliance": (A, 9.0)}), _p(sub=False))
    assert (o.decision, o.time, o.reason) == (co.DEFER, 5.0, "compliance late")
    o = co.vetokeep(_case({"privacy": (A, 3.0), "compliance": (A, 9.0)}), _p(sub=True))
    assert o.decision == co.RELEASE and o.time == 6.0 and o.backups == ("compliance",)   # backup sent at 5, answers at 6


def test_hold_outside_envelope_defers_at_hold_unless_decided_before():
    late = co.vetokeep(_case({"privacy": (A, 3.0), "compliance": (A, 9.0)}), _p(admitted=False))
    assert (late.decision, late.time, late.reason) == (co.DEFER, 5.0, "envelope")
    early = co.vetokeep(_case({"privacy": (A, 3.0), "compliance": (A, 4.0)}), _p(admitted=False))
    assert early.decision == co.RELEASE
    rej = co.vetokeep(_case({"privacy": (R, 2.0), "compliance": (A, 9.0)}), _p(admitted=False))
    assert (rej.decision, rej.time) == (co.BLOCK, 2.0)


def test_no_hold_keeps_the_cycle_2_rule():
    o = co.vetokeep(_case({"privacy": (A, 3.0), "compliance": (A, 4.0)}), _p(hold=0.0, sub=False))
    assert (o.decision, o.time) == (co.DEFER, 2.0)
    o = co.vetokeep(_case({"privacy": (A, 1.0), "compliance": (A, 1.5)}), _p(hold=0.0, admitted=False))
    assert (o.decision, o.time) == (co.DEFER, 0.0)


def test_b9_and_b7_keep_the_hold_b8_does_not():
    case = _case({"privacy": (A, 3.0), "compliance": (A, 9.0)})
    p = _p()
    assert co.decide("B9", case, p, {}).time == 5.0
    assert co.decide("B8", case, p, {"hedge": 0.25}).time < 5.0


def test_cap_and_coverage_use_the_hold(monkeypatch):
    import calibrate
    import replay
    monkeypatch.setattr(config, "CYCLE", 3)
    cells = calibrate.all_cells()
    D = {(c, k): 2.0 for c in config.CONDITIONS for k in cells}
    Db = {(c, k): 3.0 for c in config.CONDITIONS for k in cells}
    cert = pd.DataFrame([{"condition": c, "bucket": b, "certified": True} for c in config.CONDITIONS
                         for b, _, _ in config.LENGTH_BUCKETS])
    t = replay.Tables(5.0, {}, {}, {k: True for k in cells}, {}, D, {}, Db, cert)
    case = _case({"privacy": (A, 3.0), "compliance": (A, 4.0)})
    assert t.params(case).hold == config.BURST_H
    assert t.cap(case) == config.BURST_H + 3.0
    test = pd.DataFrame([{"doc_id": "d", "role": "privacy", "t": 4.0, "verdict": A},
                         {"doc_id": "d", "role": "compliance", "t": 4.5, "verdict": A}])
    docs = pd.DataFrame({"cell": [("S", "low")], "bucket": ["S"]}, index=["d"])
    cov = calibrate.coverage(test, docs, D, replay.PRIMARY_ROLES, {k: True for k in cells})
    assert not cov.miss.iloc[0]                         # 4.5 s is inside max(2, 5)


def test_live_counter_reads_the_largest_other_load_in_the_window():
    import live
    c = live._LoadCounter()
    c.add("x", 1); c.add("x", 1)
    c.open("d", 5.0)
    c.add("d", 1)                                       # own calls do not count
    c.add("y", 1); c.add("y", 1); c.add("x", -1)
    assert c.reading("d") == 4                          # both x calls and both y calls at once
    c.open("e", -1.0)                                   # a window already closed keeps its admission reading
    at_open = c.n
    c.add("z", 1)
    assert c.reading("e") == at_open


def _live_run(events, hold, admitted=True, sub=True, D=0.02, Db=0.05):
    """Drives live._coordinate with scripted verdict events (seconds after admission)."""
    import asyncio
    import time
    import live

    p = co.Params({c: D for c in config.CONDITIONS}, {c: Db for c in config.CONDITIONS},
                  {c: sub for c in config.CONDITIONS}, admitted, hold=hold)
    cap = max(max(D, hold) + Db for _ in config.CONDITIONS)
    sent = []

    async def main():
        q = asyncio.Queue()
        t0 = time.monotonic()

        async def feed():
            for role, v, t in events:
                await asyncio.sleep(max(0.0, t0 + t - time.monotonic()))
                q.put_nowait((time.monotonic() - t0, role, v))

        task = asyncio.create_task(feed())
        lags = []
        out = await live._coordinate("VetoKeep", None if hold > 0 else p, None if hold > 0 else cap, {}, q, t0,
                                     lambda c: sent.append(c), lags, pending=lambda: 1, hold=hold,
                                     resolve=lambda: (p, cap))
        task.cancel()
        return out
    return asyncio.run(main()), sent


def test_live_hold_resolves_the_cell_then_runs_deadlines():
    out, sent = _live_run([("privacy", A, 0.01)], hold=0.1)          # compliance silent: backup at the hold
    assert out[0] in (co.DEFER,) and set(sent) == {"compliance"} and out[1] >= 0.1


def test_live_hold_outside_envelope_defers_at_hold():
    out, _ = _live_run([], hold=0.1, admitted=False)
    assert out[0] == co.DEFER and out[2] == "envelope" and out[1] >= 0.1


def test_live_hold_release_before_the_cell_is_read():
    out, _ = _live_run([("privacy", A, 0.01), ("compliance", A, 0.02)], hold=0.3, admitted=False)
    assert out[0] == co.RELEASE and out[1] < 0.3
