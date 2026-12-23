"""Claims and ablations (notebook 07) on stand-in records: the pieces run and keep their definitions."""
import json

import pandas as pd
import pytest

import ablations
import claims
import config
import coordinator as co
import freeze
import recording
import replay
import replay_all as RA
import standin
import suite


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("cl")
    docs = [d for s in ("fit", "cal", "test_in", "test_out") for d in suite.build_split(s)]
    pd.concat([standin.record(docs, pass_name="initial").assign(kind="initial"),
               standin.record(docs, pass_name="backup").assign(kind="backup")]).to_csv(tmp / "r.csv", index=False)
    ini, bak = freeze.load_records(tmp / "r.csv")
    tables, knobs, _ = freeze.freeze(ini, bak)
    cases = {("clean", s): replay.cases(ini, bak, tables.split_value, s) for s in RA.SPLITS}
    dec = RA.run_schedules(cases, tables, knobs)
    dec.to_csv(tmp / "d.csv.gz", index=False)
    return ini, bak, tables, knobs, claims.load_decisions(tmp / "d.csv.gz")


def test_claims_pieces(data):
    ini, bak, tables, knobs, dec = data
    assert (dec.target == "").any() and dec.sent.map(type).eq(str).all()
    groups = RA.group_tir(dec)
    r1 = claims.c1(dec, groups)
    assert r1["vetokeep_unexplained_TIR"] == 0 and r1["vetokeep_releases_in_uncertified_groups"] == 0
    assert set(r1["baselines_targeted_30s"]) == set(claims.BASELINES_C1)
    t2 = claims.c2(dec, tables)
    assert len(t2) == int(tables.cert.certified.sum()) and (t2.x <= t2.n).all()
    r3, cells = claims.c3(ini, tables)
    assert r3["admitted_docs"] >= 0 and 0 <= r3["p_value"] <= 1
    r4 = claims.c4(dec, reps=200)
    assert r4["a"]["compliant"] == 100 and r4["b"]["ci_lo"] <= r4["b"]["diff"] <= r4["b"]["ci_hi"]
    r5 = claims.c5({"omega_timer_lag_max_s": 0.01, "vetokeep_decisions_past_cap_plus_omega": 0,
                    "vetokeep_max_time_past_cap_s": -1.0, "watchdog_firings": 0})
    h = claims.holm_family(t2, r3, r4)
    v = claims.verdicts(r1, t2, r3, r4, r5, h)
    assert set(v) >= {"C1", "C2", "C3", "C4", "C5"} and v["C5"]
    json.dumps(v)
    eb = claims.exclusion_bias(ini, dec)
    assert set(eb.policy) == {"B1", "B2", "B4", "B6", "VetoKeep"}
    st = claims.separate_tests(dec, groups, pd.DataFrame())
    assert "held_out" in st


def test_ablations(data):
    ini, bak, tables, knobs, dec = data
    ab = ablations.run_all(ini, bak, tables, knobs, reps=1)
    assert set(ab.ablation) == {"frozen", "hold_backup", "certificate", "epsilon", "deadline", "privacy_backup",
                                "calibration_size"}
    assert (ab.groupby(["ablation", "setting"]).size() == 3).all()
    fz = ab[(ab.ablation == "frozen") & (ab.schedule == "clean")].iloc[0]
    cases = replay.cases(ini, bak, tables.split_value, "test_in")
    vk = [co.vetokeep(c, tables.params(c)) for c in cases]
    assert fz.deferred == sum(o.decision == co.DEFER for o in vk)
    hold = ab[(ab.ablation == "hold_backup")].set_index("schedule")
    frozen = ab[(ab.ablation == "frozen")].set_index("schedule")
    assert (hold.TIR <= frozen.TIR).all()
    assert ablations.scanner_verdict("call me on 07700 900123") == config.REJECT


def test_cycle_4_latency_claim_is_read_under_the_targeted_delay(data, monkeypatch):
    ini, bak, tables, knobs, dec = data
    before = claims.c4(dec, reps=200)
    assert before["b"]["condition"] == "clean" and "b_clean" not in before
    monkeypatch.setattr(config, "CYCLE", 4)
    r4 = claims.c4(dec, reps=200)
    assert r4["b"]["condition"] == "targeted delay 30 s" and r4["a"] == before["a"]
    assert r4["b_clean"]["vetokeep_p95"] == before["b"]["vetokeep_p95"]
    t = dec[(dec.condition == "clean") & (dec.split == "test_in") & (dec.target == "violated") & (dec.delta == 30.0)]
    assert abs(r4["b"]["B6_max"] - t[t.policy == "B6"].time.max()) < 1e-9
    assert r4["b"]["vetokeep_max"] <= r4["b"]["B6_max"] and r4["b"]["ci_lo"] <= r4["b"]["diff"] <= r4["b"]["ci_hi"]
    v = claims.verdicts(claims.c1(dec, RA.group_tir(dec)), claims.c2(dec, tables), claims.c3(ini, tables)[0], r4,
                        claims.c5({"omega_timer_lag_max_s": 0.0, "vetokeep_decisions_past_cap_plus_omega": 0,
                                   "vetokeep_max_time_past_cap_s": -1.0, "watchdog_firings": 0}),
                        claims.holm_family(claims.c2(dec, tables), claims.c3(ini, tables)[0], r4))
    assert v["C4b"] == r4["b"]["pass"]


def test_descriptions_of_amendment_16(data, monkeypatch):
    ini, bak, tables, knobs, dec = data
    monkeypatch.setattr(config, "CYCLE", 4)                # the labelled count of claim C2 (amendment 12)
    by = claims.c2_by_delay(dec, tables)
    assert set(by.delta) == {float(d) for d in config.DELAYS if d > 0}
    assert (by.x_veto <= by.x).all() and (by.x <= by.breaches).all() and (by.breaches <= by.n).all()
    main = claims.c2(dec, tables).set_index("group").x
    assert (by[by.delta == claims.MAIN_DELTA].set_index("group").x == main).all()
    lv = claims.latency_views(dec)
    assert set(lv.view) == {"all documents", "documents VetoKeep decides"}
    d = lv[(lv.view == "documents VetoKeep decides") & (lv.policy == "VetoKeep")]
    assert (d.deferred == 0).all() and (lv.p95 <= lv["max"] + 1e-9).all()
    own = claims.own_specialist(dec)
    assert own["of_these_vetokeep_releases_under_some_schedule"] <= own["of_these_full_review_blocks"] <= own["own_specialist_approves"] <= own["breaches"]


def test_cycle_4_ablation_adds_the_tight_cap(data, monkeypatch):
    ini, bak, tables, knobs, dec = data
    monkeypatch.setattr(config, "CYCLE", 4)
    monkeypatch.setattr(recording, "docs", lambda split: suite.build_split(split))   # the stand-in records' documents
    ab = ablations.run_all(ini, bak, tables, knobs, reps=1)
    e = ab[ab.ablation == "envelope"]
    assert list(e.setting.unique()) == ["cap 120 s"] and len(e) == 3
    fz = ab[ab.ablation == "frozen"].set_index("schedule")
    assert (e.set_index("schedule").admitted_cells <= fz.admitted_cells).all()
