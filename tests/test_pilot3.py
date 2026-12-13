"""Pilot v3 passes, rates, decision and comparison with the dry-run stand-in."""
import pytest

import config
import pilot2
import pilot3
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


def test_items_seeds_and_count():
    total = sum(len(c) for p in pilot3.PASSES for _, c, _ in pilot3.items(p, DOCS))
    warm = sum(len(c) for _, c, _ in pilot3.warmup_items(DOCS))
    assert total + warm == config.CALLS["01c"]
    for p in pilot3.PASSES:
        assert pilot3.seed_of(p) == pilot2.seed_of(pilot3.V2_NAME[p])
        assert [d.doc_id for d, _, _ in pilot3.items(p, DOCS)] == [d.doc_id for d, _, _ in pilot2.items(pilot3.V2_NAME[p], DOCS)]
    assert pilot3.STORE != pilot2.STORE
    assert config.MODELS[pilot3.MODEL]["model"] == "Qwen/Qwen2.5-14B-Instruct-AWQ"


def test_no_offload_on_a_24gb_card():
    assert serving.offload_gib(pilot3.MODEL, 22.03) == 0


def test_dry_pilot3_decision_and_compare(dry):
    sub = DOCS[:20]
    alone = record.alone_service_time(pilot3.warmup_items(DOCS), pilot3.MODEL)
    rates = pilot3.rates_from(alone)
    assert rates["high"] > rates["low"] > 0
    for p in pilot3.PASSES:
        df = record.run_pass(p, pilot3.items(p, sub), rate=400.0, seed=pilot3.seed_of(p), tag=pilot3.MODEL)
        record.save(pilot3.STORE, p, df, {"rows": len(df)})
    recs = pilot3.records()
    assert set(recs["backup"].variant) == {"standard", "strict"}
    assert pilot3.records_v2() is None
    dec = pilot3.decide(recs)
    assert dec["decision"] in ("go", "dig") and dec["M5_theorem1_holds"]
    assert dec["frozen"]["model"] == "Qwen/Qwen2.5-14B-Instruct-AWQ"
    m7 = pilot3.m7_veto_yield(recs)
    assert pilot3.result_text(dec, m7, rates).startswith("\n### Amendment 3 result")
    cmp = pilot3.compare(recs, recs)
    assert len(cmp) == 4 and (cmp.disagree_from_primary_false_rejects <= cmp.disagree_standard).all()


def test_suite_fix_report():
    old = {"pilot": suite.build_split("pilot")}
    rep = pilot3.suite_fix_report(old, old)
    assert rep["changed_total"] == 0 and rep["metadata_unchanged"]
