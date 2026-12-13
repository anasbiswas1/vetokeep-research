"""Pilot v5: stores, seeds, the stricter decision rule and the card record, with the dry-run stand-in."""
import pytest

import config
import pilot2
import pilot4
import pilot5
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


def test_stores_seeds_and_count():
    assert not set(pilot5.STORE.values()) & (set(pilot4.STORE.values()) | {pilot2.STORE, "pilot_v3"})
    for p in pilot5.PASSES:
        assert pilot5.seed_of(p) == pilot2.seed_of(pilot5.V2_NAME[p])
    per_lane = sum(len(c) for p in pilot5.PASSES for _, c, _ in pilot5.items(p, DOCS))
    assert per_lane * len(pilot5.LANES) == config.CALLS["01e"]


def test_dry_lane_and_stricter_rule(dry):
    sub = DOCS[:20]
    tag = "qwen14"
    for p in pilot5.PASSES:
        df = record.run_pass(p, pilot5.items(p, sub), rate=400.0, seed=pilot5.seed_of(p), tag=tag)
        record.save(pilot5.STORE[tag], p, df, {"rows": len(df)})
    assert pilot5.lane_done(tag)
    recs = pilot5.records(tag)
    d = pilot5.decide_lane(recs, tag)
    assert d["M5_theorem1_holds"] and "every_binding_reviewer_passes_M7" in d
    if not d["every_binding_reviewer_passes_M7"]:
        assert d["decision"] == "dig"
    one_usable = {**d, "decision": "go", "usable_conditions": ["privacy"],
                  "backup_variant": {"privacy": "rationale_first", "compliance": None}}
    m7 = pilot2.m7_veto_yield(recs)
    card = {"gpu": "NVIDIA L4"}
    fin = pilot5.final(one_usable, None, card, {"gpu": "NVIDIA A100-SXM4-40GB"})
    assert fin["frozen"]["model_tag"] == "qwen14" and not fin["card_matches_rates"]
    dig = pilot5.final({**d, "decision": "dig"}, {**d, "model_tag": "qwen", "decision": "dig"}, card, card)
    assert dig["frozen"] is None and dig["card_matches_rates"] and "reject-if" in dig["next_steps"][0]
    assert pilot5.result_text(dig, {"qwen14": m7, "qwen": m7}).startswith("\n### Amendment 5 result")


def test_rule_turns_single_condition_go_into_dig(monkeypatch):
    base = {"model_tag": "qwen14", "model": "m", "decision": "go", "reasons": [], "usable_conditions": ["privacy"],
            "backup_variant": {"privacy": "rationale_first", "compliance": None}, "M1_share": 0.0,
            "M5_theorem1_holds": True}
    monkeypatch.setattr(pilot4, "decide_lane", lambda recs, tag: dict(base, reasons=[]))
    d = pilot5.decide_lane({}, "qwen14")
    assert d["decision"] == "dig" and "compliance" in d["reasons"][-1]
    monkeypatch.setattr(pilot4, "decide_lane", lambda recs, tag: dict(base, usable_conditions=["privacy", "compliance"],
                                                                      reasons=[]))
    assert pilot5.decide_lane({}, "qwen14")["decision"] == "go"
