"""Live validation (notebook 06): the live coordinator against replay, units, and a dry run end to end."""
import asyncio
import random
import time

import pandas as pd
import pytest

import config
import coordinator as co
import live
import record
import recording
import replay
import serving

A, R, M = config.APPROVE, config.REJECT, config.MALFORMED
CELLS = [(b, l) for b, _, _ in config.LENGTH_BUCKETS for l in ("low", "high")]


@pytest.fixture()
def dry(monkeypatch, tmp_path):
    monkeypatch.setattr(serving, "DRY_RUN", True)
    monkeypatch.setattr(serving.FakeStreamer, "TIME_SCALE", 0.0005)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    return tmp_path


def _tables(D=0.03, Db=0.05, certified=("privacy",), split_value=10.0):
    cert = pd.DataFrame([{"condition": c, "bucket": b, "certified": c in certified, "n": 100, "disagreements": 0,
                          "upper": 0.03} for c in config.CONDITIONS for b, _, _ in config.LENGTH_BUCKETS])
    return replay.Tables(split_value, {}, {}, {k: True for k in CELLS}, {k: 1.0 for k in CELLS},
                         {(c, k): D for c in config.CONDITIONS for k in CELLS}, {k: 1.0 for k in CELLS},
                         {(c, k): Db for c in config.CONDITIONS for k in CELLS}, cert)


def _live_decide(pol, case, tables, knobs):
    """Runs the live coordinator on a recorded case: each verdict is delivered at its time, backups when sent."""
    async def go():
        q, t0 = asyncio.Queue(), time.monotonic()
        tasks = []

        async def deliver(at, role, v):
            await asyncio.sleep(max(0.0, at - (time.monotonic() - t0)))
            q.put_nowait((time.monotonic() - t0, role, v))

        for r, (v, t) in case.arrivals.items():
            if v != M and t < float("inf"):
                tasks.append(asyncio.create_task(deliver(t, r, v)))

        def send_backup(c):
            v, bt = case.backups[c]
            if v != M and bt < float("inf"):
                tasks.append(asyncio.create_task(deliver(time.monotonic() - t0 + bt, config.BACKUP[c], v)))

        p = live.params_for(pol, tables, case)
        if pol != "B4" and not p.admitted:
            return co.DEFER, 0.0
        out = await live._coordinate(pol, p, tables.cap(case), knobs, q, t0, send_backup, [],
                                     pending=lambda: sum(not t.done() for t in tasks))
        for t in tasks:
            t.cancel()
        return out[0], out[1]
    return asyncio.run(go())


def test_units_pair_the_policies():
    us = live.units()
    assert len(us) == 2 * 2 * 3
    for s in live.STREAMS:
        for b in range(2):
            assert len({live.seed_of((p, s, b)) for p in live.POLICIES}) == 1
    docs = live.live_docs()
    assert {k: len(v) for k, v in docs.items()} == {(p, s): 50 for p in live.POLICIES for s in live.STREAMS}
    assert all(d.split == "test_in" for v in docs.values() for d in v)
    assert len({d.doc_id for v in docs.values() for d in v}) == 100            # cycle 1: the policies share documents


def test_cycle2_live_documents_are_disjoint(monkeypatch):
    monkeypatch.setattr(config, "CYCLE", 2)
    monkeypatch.setattr(live.recording, "docs", lambda split: live.recording.suite.build_split(split, 2))
    docs = live.live_docs()
    ids = [d.doc_id for v in docs.values() for d in v]
    assert len(ids) == 300 and len(set(ids)) == 300 and all("-v2-" in i for i in ids)


@pytest.mark.parametrize("seed", range(3))
def test_live_coordinator_matches_replay(seed):
    rng = random.Random(seed)
    tables = _tables()
    knobs = {"tau_open": 0.11}
    grid = [0.02 + 0.04 * i for i in range(5)]           # deadlines and timeout sit 10 ms off every verdict time
    agree = n = 0
    for i in range(12):
        arr = {r: (rng.choice([A, A, A, R, M]), rng.choice(grid)) for r in config.INITIAL_ROLES}
        backs = {c: (rng.choice([A, R]), rng.choice([0.02, 0.06])) for c in config.CONDITIONS}
        case = co.Case(f"d{i}", "compliant", "S", ("S", "low"), arr, backs)
        for pol in live.POLICIES:
            want = co.decide(pol, case, tables.params(case), knobs)
            got = _live_decide(pol, case, tables, knobs)
            n += 1
            agree += got[0] == want.decision and abs(got[1] - want.time) < 0.03
    assert agree >= n - 1


def test_dry_run_end_to_end(dry):
    tables = _tables(D=0.004, Db=0.02)
    knobs = {"tau_open": 0.02}
    fz = recording.frozen()

    class S:
        def stop(self):
            pass

        def ensure(self, tag):
            pass

    n = live.run_all(S(), {"gpu": "dry"}, {"low": 200.0, "high": 1000.0}, fz, tables, knobs, log=lambda s: None)
    assert n == len(live.units()) and not live.todo()
    calls, decs, infos = live.load()
    assert len(decs) == 3 * 100 and set(decs.policy) == set(live.POLICIES)
    assert (calls[calls.kind == "initial"].groupby(["policy", "doc_id"]).size() == 5).all()
    assert set(calls[calls.kind == "backup"].policy) <= {"VetoKeep"}
    assert not decs[decs.policy == "B9"].backups.str.len().any()
    clean_ini = calls[(calls.policy == "B4") & (calls.kind == "initial")].assign(split="test_in")
    clean_bak = calls[calls.kind == "backup"].drop_duplicates(["doc_id", "role"]).assign(split="test_in")
    t, summ = live.agreement(calls, decs, clean_ini, clean_bak, tables, knobs)
    assert len(t) == 300 and set(summ.policy) == set(live.POLICIES)
    assert (summ.same_as_replay_live >= 0.9 * summ.documents).all()
    vc = live.verdict_changes(calls, clean_ini)
    assert vc[vc.policy == "B4"].changed.sum() == 0
    assert infos.timer_lag_max.max() < 1.0
    assert record.info(live.STORE, live.name(live.units()[0]))["timers"] > 0
