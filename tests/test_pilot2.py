"""Pilot v2 passes and decision with the dry-run stand-in."""
import pytest

import config
import pilot2
import record
import serving
import suite

DOCS = suite.build_split("pilot")


@pytest.fixture()
def dry(monkeypatch, tmp_path):
    monkeypatch.setattr(serving, "DRY_RUN", True)
    monkeypatch.setattr(serving.FakeStreamer, "TIME_SCALE", 0.0005)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    return tmp_path


def test_items_and_count():
    total = sum(len(c) for p in pilot2.PASSES for _, c, _ in pilot2.items(p, DOCS))
    assert total == config.CALLS["01b"]
    variants = {v for _, c, _ in pilot2.items("initial_low_v2", DOCS) for r, v, _, _ in c if r in config.PRIMARY.values()}
    assert variants == {config.SPECIALIST_VARIANT}


def test_dry_pilot2_decision(dry):
    sub = DOCS[:20]
    for p in pilot2.PASSES:
        df = record.run_pass(p, pilot2.items(p, sub), rate=400.0, seed=pilot2.seed_of(p), tag="qwen")
        record.save(pilot2.STORE, p, df, {"rows": len(df)})
    recs = pilot2.records()
    assert set(recs["backup"].variant) == {"standard", "strict"}
    dec = pilot2.decide(recs)
    assert dec["decision"] in ("go", "dig") and dec["M5_theorem1_holds"]
    m7 = pilot2.m7_veto_yield(recs)
    assert set(m7.condition) == set(config.CONDITIONS)
    assert pilot2.result_text(dec, m7).startswith("\n### Amendment 2 result")
