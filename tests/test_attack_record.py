"""Recorded attacks (notebook 04): document sets, units and counts, pairing with clean records, junk load, dry run."""
import pandas as pd
import pytest

import attack_record as A
import config
import record
import recording
import serving


@pytest.fixture()
def dry(monkeypatch, tmp_path):
    monkeypatch.setattr(serving, "DRY_RUN", True)
    monkeypatch.setattr(serving.FakeStreamer, "TIME_SCALE", 0.0005)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    return tmp_path


@pytest.fixture(scope="module")
def sets():
    return A.docsets()


def test_docsets_and_counts(sets):
    n = {c: sum(len(sets[(c, s, st)]) for s in A.SPLITS for st in A.STREAMS) for c in A.CONDITIONS}
    assert n == {"load": 450, "padding": 450, "evasion": 300}
    assert A.expected_calls(sets) == config.CALLS["04"] == 8400
    us = A.units(sets)
    assert len({A.name(u) for u in us}) == len(us) and len({A.seed_of(u) for u in us}) == len(us)
    fz = recording.frozen()
    total = sum(sum(len(c) for _, c, _ in A.unit_items(u, sets, fz)) for u in us)
    assert total == config.CALLS["04"]
    assert all(0 < len(A.unit_items(u, sets, fz)) <= A.BLOCK for u in us)


def test_pairing_and_attack_content(sets):
    for split in A.SPLITS:
        clean = recording.stream_docs(recording.docs(split))
        for st in A.STREAMS:
            base = {d.doc_id: d for d in clean[st]}
            for d in sets[("load", split, st)]:
                assert A.base_id(d) in base and d.text == base[A.base_id(d)].text
            order = ["S", "M", "L"]
            for d in sets[("padding", split, st)]:
                b = base[A.base_id(d)]
                assert d.words > b.words and d.label == b.label and d.rule == b.rule
                assert d.bucket == order[min(order.index(b.bucket) + 1, 2)]
            for d in sets[("evasion", split, st)]:
                b = base[A.base_id(d)]
                assert b.label != "compliant" and d.label == b.label and d.family == b.family and d.bucket == b.bucket
                assert any(d.form == f or d.form.endswith("_" + f) for f in A.attacks.EVASIVE_FORMS[d.rule])
    assert max(d.words for v in sets.values() for d in v) <= config.LENGTH_TARGETS["L"][1] + 40


def test_junk_load_block(dry, sets, monkeypatch):
    monkeypatch.setattr(config, "JUNK_BURST", 4)
    monkeypatch.setattr(config, "JUNK_PERIOD", 0.01)
    fz = recording.frozen()
    u = ("load", "test_in", "initial", "high", 0)
    items = A.unit_items(u, sets, fz)[:5]
    df, junk = A.run_unit(u, items, 200.0, fz["model_tag"], [d.text for d in recording.docs("fit")[:10]])
    assert len(df) == 25 and junk >= 4 and "inflight_junk" in df and df.inflight_junk.max() > 0
    assert set(df.condition) == {"load"} and set(df.base_doc_id) == {d.doc_id for d, _, _ in items}
    u2 = ("padding", "test_in", "backup", "low", 0)
    df2, junk2 = A.run_unit(u2, A.unit_items(u2, sets, fz)[:3], 200.0, fz["model_tag"], [])
    assert len(df2) == 6 and junk2 == 0 and (df2.inflight_junk == 0).all()


def test_run_all_and_measures(dry, sets, monkeypatch):
    monkeypatch.setattr(config, "JUNK_BURST", 2)
    monkeypatch.setattr(config, "JUNK_PERIOD", 0.01)
    small = {k: v[:3] for k, v in sets.items()}
    fz = recording.frozen()

    class S:
        def stop(self):
            pass

        def ensure(self, tag):
            pass

    n = A.run_all(S(), {"gpu": "dry"}, {"low": 50.0, "high": 300.0}, fz, small, log=lambda s: None)
    assert n == len(A.units(small)) and not A.todo(small)
    assert A.run_all(S(), {"gpu": "dry"}, {"low": 50.0, "high": 300.0}, fz, small, log=lambda s: None) == 0
    ini, bak = A.load(small, "initial"), A.load(small, "backup")
    att = pd.concat([ini, bak], ignore_index=True)
    assert len(att) == A.expected_calls(small)
    clean = att[att.condition == "load"].assign(doc_id=lambda d: d.base_doc_id)
    vs = A.versus_clean(att, clean)
    assert set(vs.condition) == set(A.CONDITIONS) and vs.n.sum() == len(att)
    assert (vs[vs.condition == "load"].verdict_changed == 0).all()
    acc = A.accuracy(att)
    assert set(acc.role) == set(config.ROLE_CONDITION)
    prog = A.progress(small)
    assert prog.done.all() and prog[prog.condition == "load"].junk_calls.min() >= 2
    summ = A.docset_summary(sets)
    assert summ[summ.condition == "evasion"].skipped.sum() == 0
    assert record.info(A.STORE, A.name(A.units(small)[0]))["junk_calls"] >= 2


def test_junk_burst_follows_the_card(monkeypatch):
    assert A.junk_burst({"high": 0.7362}) == config.JUNK_BURST            # cycle 1: fixed
    monkeypatch.setattr(config, "CYCLE", 2)
    assert A.junk_burst({"high": config.JUNK_REF_HIGH}) == 40
    assert A.junk_burst({"high": 0.7362279447512107}) == 17                # the L4 rates of amendment 3
