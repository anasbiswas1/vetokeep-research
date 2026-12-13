"""Pilot v4: worked examples against the suite, lanes, decision and comparison with the dry-run stand-in."""
import json
import re

import pytest

import config
import pilot2
import pilot4
import policy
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


def test_examples_do_not_copy_the_suite():
    docs = [d for s in ("pilot", "fit", "cal", "test_in", "test_out") for d in suite.build_split(s)]
    rows = pilot4.examples_overlap(docs)
    assert len(rows) >= 20
    assert max(r["longest_shared_words"] for r in rows) <= config.EXAMPLE_MAX_SHARED_WORDS
    names = set(suite.FIRST) | set(suite.LAST)
    assert not [w for r in rows for w in re.findall(r"[A-Z][a-z]+", r["sentence"]) if w in names]
    assert not any(".test" in r["sentence"] for r in rows)


def test_items_seeds_rates_and_count():
    for p in pilot4.PASSES:
        assert pilot4.seed_of(p) == pilot2.seed_of(pilot4.V2_NAME[p])
    per_lane = sum(len(c) for p in pilot4.PASSES for _, c, _ in pilot4.items(p, DOCS))
    assert per_lane * len(pilot4.LANES) == config.CALLS["01d"]
    assert pilot4.rates_for("qwen")["high"] > pilot4.rates_for("qwen14")["high"] > 0
    assert len(set(pilot4.STORE.values()) | {pilot2.STORE, "pilot_v3"}) == 4


def test_dry_lanes_and_final(dry):
    sub = DOCS[:20]
    decs, m7s = {}, {}
    for tag in pilot4.LANES:
        for p in pilot4.PASSES:
            df = record.run_pass(p, pilot4.items(p, sub), rate=400.0, seed=pilot4.seed_of(p), tag=tag)
            record.save(pilot4.STORE[tag], p, df, {"rows": len(df)})
        assert pilot4.lane_done(tag)
        recs = pilot4.records(tag)
        decs[tag] = pilot4.decide_lane(recs, tag)
        m7s[tag] = pilot2.m7_veto_yield(recs)
        assert decs[tag]["M5_theorem1_holds"]
    go = {**decs["qwen14"], "decision": "go"}
    dig = {**decs["qwen14"], "decision": "dig"}
    assert pilot4.final(go, None)["frozen"]["model_tag"] == "qwen14"
    assert pilot4.need_fallback(dig) and not pilot4.need_fallback(go)
    f7 = pilot4.final(dig, {**decs["qwen"], "decision": "go"})
    assert f7["frozen"]["model_tag"] == "qwen" and len(f7["lanes"]) == 2
    none = pilot4.final(dig, {**decs["qwen"], "decision": "dig"})
    assert none["frozen"] is None and none["next_steps"]
    assert pilot4.result_text(none, m7s).startswith("\n### Amendment 4 result")
    cmp = pilot4.compare([("a", pilot4.records("qwen14")), ("b", None), ("c", pilot4.records("qwen"))])
    assert len(cmp) == 4 and set(cmp.run) == {"a", "c"}
    json.dumps(none)
