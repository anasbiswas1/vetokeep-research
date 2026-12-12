"""Stand-in dry run of the whole chain: records, calibration, certificate, replay, Theorem 1 on every decision."""
import pandas as pd

import config
import coordinator as co
import replay
import schedules
import standin
import suite


def chain():
    docs = [d for s in ("fit", "cal", "test_in") for d in suite.build_split(s)]
    ini = standin.record(docs, pass_name="initial")
    bak = standin.record(docs, pass_name="backup")
    tables = replay.calibrate_all(ini, bak)
    return ini, bak, tables


INI, BAK, TABLES = chain()


def test_tables_are_sane():
    assert set(TABLES.admitted) == {(b, l) for b, _, _ in config.LENGTH_BUCKETS for l in config.LOAD_BUCKETS}
    assert all(0 < v <= config.T_CEIL for v in TABLES.D.values())
    assert len(TABLES.cert) == config.N_GROUPS and (TABLES.cert["n"] > 0).all()


def test_replay_theorem1_and_cap():
    cases = replay.cases(INI, BAK, TABLES.split_value, "test_in")
    knobs = {"tau_open": 5.0, "tau_closed": 5.0, "hedge": 3.0}
    frames = [replay.run(cases, TABLES, knobs, condition="clean")]
    for tgt in config.TARGETS:
        frames.append(replay.run(cases, TABLES, knobs, condition="delay", target=tgt, delta=30))
    df = pd.concat(frames)
    vk = df[df.policy == "VetoKeep"]
    assert vk["explained"].all()
    assert (vk["time"] <= vk["cap"] + 1e-9).all()
    assert not df[df.policy == "B9"]["TIR"].any()
    assert df[(df.policy.isin(["B1", "B4"])) & (df.condition == "delay")]["TIR"].any()


def test_adaptive_plan_covers_every_document():
    cases = replay.cases(INI, BAK, TABLES.split_value, "test_in")
    fams = {}
    for c in cases:
        fams.setdefault(c.family, []).append(c)
    plan = schedules.adaptive(fams, lambda c, d: co.decide("VetoKeep", c, TABLES.params(c), {}, d))
    assert set(plan) == {c.doc_id for c in cases}
    assert {p[2] for p in plan.values()} == {"probe", "exploit"}


def test_knob_tuning_runs():
    cases = replay.cases(INI, BAK, TABLES.split_value, "fit")
    knobs = replay.tune_knobs(cases[:60], TABLES, grid=[0.5 * i for i in range(1, 80)])
    assert {"tau_open", "tau_closed", "hedge", "target_p95"} <= set(knobs)
