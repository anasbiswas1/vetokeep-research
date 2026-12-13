"""Replay of every policy under every condition (notebook 05), on stand-in records in the 02 and 04 file formats."""
import pandas as pd
import pytest

import attack_record
import config
import coordinator as co
import freeze
import replay_all as RA
import standin
import suite


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("rep")
    docs = [d for s in ("fit", "cal", "test_in", "test_out") for d in suite.build_split(s)]
    clean = pd.concat([standin.record(docs, pass_name="initial").assign(kind="initial"),
                       standin.record(docs, pass_name="backup").assign(kind="backup")])
    clean.to_csv(tmp / "02_records.csv", index=False)
    sets = attack_record.docsets()
    frames = []
    for (cond, split, stream), ds in sets.items():
        for kind in ("initial", "backup"):
            r = standin.record(ds, pass_name=kind).assign(kind=kind, condition=cond, stream=stream,
                                                         inflight_junk=7 if cond == "load" else 0)
            frames.append(r.assign(base_doc_id=[attack_record.base_id(type("D", (), {"doc_id": d})) for d in r.doc_id]))
    pd.concat(frames).to_csv(tmp / "04_records.csv", index=False)
    ini, bak = freeze.load_records(tmp / "02_records.csv")
    tables, knobs, _ = freeze.freeze(ini, bak)
    att = RA.attack_records(tmp / "04_records.csv")
    return (ini, bak), att, tables, knobs


def test_cases_per_condition(data):
    clean, att, tables, _ = data
    cases = RA.all_cases(clean, att, tables.split_value)
    n = {k: len(v) for k, v in cases.items()}
    assert n[("clean", "test_in")] == n[("load", "test_in")] == n[("padding", "test_in")] == 300
    assert n[("evasion", "test_in")] == 200 and n[("evasion", "test_out")] == 100
    assert (att["load"][0].inflight >= 7).all()


def test_schedules_authority_and_outcomes(data):
    clean, att, tables, knobs = data
    cases = {k: v[:40] for k, v in RA.all_cases(clean, att, tables.split_value).items()}
    dec = RA.run_schedules(cases, tables, knobs)
    assert len(dec) == sum(len(v) for v in cases.values()) * len(RA.SCHEDULES) * len(co.POLICIES)
    vk = dec[dec.policy.isin(["VetoKeep", "B9"])]
    assert not (vk.TIR & ~vk.explained).any()                      # Theorem 1 on every decision
    assert not dec[(dec.policy == "B9")].TIR.any()
    g = RA.group_tir(dec)
    unc = g[(g.policy.isin(["VetoKeep", "B9"])) & (~g.certified)]
    assert unc.released.sum() == 0                                  # no release without a certified backup
    out = RA.outcomes(dec)
    assert (out.TIR <= out.ref_block).all() and (out.CC + out.UD <= out.compliant).all()
    assert set(out.condition) == set(RA.CONDITIONS) and out.n.sum() == len(dec)


def test_adaptive(data):
    clean, att, tables, knobs = data
    cases = {k: v[:60] for k, v in RA.all_cases(clean, att, tables.split_value).items()}
    ad = RA.run_adaptive(cases, tables, knobs)
    assert set(ad.policy) == set(co.POLICIES) and set(ad.phase) <= {"probe", "exploit"}
    assert len(ad) == len(co.POLICIES) * (len(cases[("clean", "test_in")]) + len(cases[("clean", "test_out")]))
    assert not ad[(ad.policy == "VetoKeep") & ad.TIR & ~ad.explained].any().any()
