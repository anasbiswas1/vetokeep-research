"""Main recording: units, calls, seeds, frozen settings, the card lock and failed blocks, with the dry-run stand-in."""
import json

import pandas as pd
import pytest

import config
import record
import recording
import serving
import suite


@pytest.fixture()
def dry(monkeypatch, tmp_path):
    monkeypatch.setattr(serving, "DRY_RUN", True)
    monkeypatch.setattr(serving.FakeStreamer, "TIME_SCALE", 0.0005)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    return tmp_path


def _by_split():
    return {s: suite.build_split(s) for s in recording.SPLITS}


def test_units_cover_every_document_once_and_count():
    by = _by_split()
    fz = recording.frozen()
    seen = {k: [] for k in recording.KINDS}
    total = 0
    for u in recording.units():
        items = recording.unit_items(u, by, fz)
        assert 0 < len(items) <= recording.BLOCK
        seen[u[1]] += [d.doc_id for d, _, _ in items]
        total += sum(len(c) for _, c, _ in items)
    for k in recording.KINDS:
        assert sorted(seen[k]) == sorted(d.doc_id for s in recording.SPLITS for d in by[s])
    assert total == config.CALLS["02"]
    assert len({recording.seed_of(u) for u in recording.units()}) == len(recording.units())
    assert len({recording.name(u) for u in recording.units()}) == len(recording.units())


def test_frozen_settings_and_calls():
    fz = recording.frozen()
    assert fz["model_tag"] == "qwen14" and fz["prompt_version"] == config.PROMPT_VERSION
    d = suite.build_split("fit")[0]
    ini = recording.calls("initial", d, fz)
    bak = recording.calls("backup", d, fz)
    assert [r for r, _, _, _ in ini] == list(config.INITIAL_ROLES) and len(bak) == 2
    assert all(v == fz["backup_variant"][config.ROLE_CONDITION[r]] for r, v, _, _ in bak)
    assert recording.rates("qwen14")["high"] > recording.rates("qwen14")["low"]


def test_card_lock(dry):
    assert recording.check_lock({"gpu": "NVIDIA L4"}, "0.35.0")["new"]
    assert not recording.check_lock({"gpu": "NVIDIA L4"}, "0.35.0")["new"]
    with pytest.raises(RuntimeError):
        recording.check_lock({"gpu": "NVIDIA A100-SXM4-40GB"}, "0.35.0")


def test_failed_blocks():
    ok = pd.DataFrame({"error": [None] * 40 + ["ceiling"] * 10})
    bad = pd.DataFrame({"error": [None] * 40 + ["APIConnectionError: x"] * 10})
    assert not recording.failed(ok) and recording.failed(bad) and recording.server_failures(bad) == 10


def test_dry_units_and_measures(dry):
    by = _by_split()
    fz = recording.frozen()
    first = [u for u in recording.units() if u[0] == "fit"][:4]
    for u in first:
        df = record.run_pass(recording.name(u), recording.unit_items(u, by, fz), rate=400.0,
                             seed=recording.seed_of(u), tag=fz["model_tag"])
        record.save(recording.STORE, recording.name(u), df, {"rows": len(df)})
    assert sum(recording.done(u) for u in recording.units()) == 4
    ini = recording.load("initial")
    assert set(ini.role) == set(config.INITIAL_ROLES) and set(ini.stream) == {"low", "high"}
    assert len(recording.m1(ini)) and len(recording.accuracy(ini)) and len(recording.latency(ini))
    prog = recording.progress()
    assert int(prog.done.sum()) == 4 and len(prog) == len(recording.units())


def test_rates_follow_the_card(dry):
    fz = recording.frozen()
    base = recording.rates("qwen14")
    l4 = recording.settle_rates({"gpu": base["card"]["gpu"]}, "qwen14", lambda: 1 / 0)      # never measured on the L4
    assert l4["low"] == base["low"] and l4["source"].startswith("amendment 3")
    assert recording.settle_rates({"gpu": "other"}, "qwen14", lambda: 1 / 0) == l4          # fixed once
    recording.rates_path().unlink()
    a100 = recording.settle_rates({"gpu": "NVIDIA A100-SXM4-40GB"}, "qwen14", lambda: [2.0, 2.0])
    assert a100["low"] == 0.25 and a100["high"] == 1.5 and a100["source"].startswith("measured")
    items = recording.warmup_items(fz)
    assert [d.doc_id for d, _, _ in items] == list(config.WARMUP_DOCS) and all(len(c) == 5 for _, c, _ in items)
