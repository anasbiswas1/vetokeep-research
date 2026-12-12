"""The recording layer and the pilot analysis with the dry-run stand-in (no model, no GPU)."""
import math

import pandas as pd
import pytest

import config
import pilot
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


def test_arrivals_are_poisson_and_seeded():
    a = record.arrivals(2000, 4.0, 1)
    assert a[0] == 0 and a == record.arrivals(2000, 4.0, 1)
    gaps = [y - x for x, y in zip(a, a[1:])]
    assert abs(sum(gaps) / len(gaps) - 0.25) < 0.02


def test_stream_verdict_timing_and_store(dry):
    its = pilot.items("initial_low", DOCS[:8])
    df = record.run_pass("initial_low", its, rate=200.0, seed=1, tag="qwen")
    assert len(df) == 4 * len(config.INITIAL_ROLES)
    assert set(df.verdict) <= {config.APPROVE, config.REJECT, config.MALFORMED}
    ok = df[df.verdict != config.MALFORMED]
    assert (ok.t <= ok.t_done).all() and (ok.t_first <= ok.t).all()
    assert (df[df.verdict == config.MALFORMED].t == math.inf).all()
    record.save(pilot.STORE, "initial_low", df, {"rows": len(df)})
    back = record.load(pilot.STORE, "initial_low")
    assert record.done(pilot.STORE, "initial_low") and len(back) == len(df)
    assert (back.t == math.inf).sum() == (df.t == math.inf).sum()


def test_items_shapes():
    assert len(pilot.items("initial_low", DOCS)) == 25 and len(pilot.items("initial_high", DOCS)) == 25
    assert all(len(c) == 4 for _, c, _ in pilot.items("order", DOCS))
    assert all(len(c) == 4 for _, c, _ in pilot.items("backup", DOCS))
    sd = pilot.items("slowdown", DOCS[:3])
    assert [x[3]["payload"] for x in sd[0][1]] == ["none", *config.SLOWDOWN_FAMILIES]
    assert sum(len(c) for p in pilot.PASSES for _, c, _ in pilot.items(p, DOCS)) == config.CALLS["01"]


def test_full_dry_pilot_and_decision(dry):
    sub = DOCS[:16]
    for p in pilot.PASSES:
        df = record.run_pass(p, pilot.items(p, sub), rate=400.0, seed=pilot.seed_of(p), tag="qwen")
        record.save(pilot.STORE, p, df, {"rows": len(df)})
    recs = pilot.records()
    dec = pilot.decide(recs)
    assert dec["decision"] in ("go", "dig") and dec["M5_theorem1_holds"]
    assert set(pilot.m2_disagreement(recs).backup_variant) == {"standard", "strict"}
    assert set(pilot.m4_slowdown(recs)) == set(config.SLOWDOWN_FAMILIES)
    assert len(pilot.m6_order(recs)) > 0 and pilot.exclusion_first3(recs)["random3_rate"] == 0.4
    rates = pilot.rates_from(record.alone_service_time(pilot.warmup_items(DOCS), "qwen"))
    assert rates["high"] > rates["low"] > 0
    txt = pilot.amendment_text(dec, rates, 123, {"gpu": "stand-in"})
    assert txt.startswith("## Amendment 1")
