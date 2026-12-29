"""Amendment 18 (notebook 01j): the compliance checklists of round five, the pilot documents and the gate."""
import collections
import importlib
import os

import numpy as np
import pandas as pd

import config
import pilot4
import pilot9
import policy


def test_candidates_and_prompts():
    assert config.BACKUP_CANDIDATES_V9 == ("quote_check_examples_scan", "items_check_scan", "items_fields_scan")
    assert pilot9.PRESENT == "quote_check_examples_scan"
    for v in config.BACKUP_CANDIDATES_V9:
        m = policy.messages("compliance_backup", "TEXT", v)
        assert m[0]["content"].startswith("You are a quick compliance check") and m[1]["content"] == "DOCUMENT:\n\nTEXT"
        assert policy.scan(v, "no notice here") is not None            # the notice check in code applies to all three
    for v in ("items_check_scan", "items_fields_scan"):
        s = policy.messages("compliance_backup", "", v)[0]["content"]
        assert "1. The closing notice" not in s and "checked separately" in s and "never quote it" in s
        assert "4. It gives a number, result or date about the company's own business" in s
        assert "when the number or date itself is not\ngiven" in s
    assert '"unannounced"' in policy.messages("compliance_backup", "", "items_fields_scan")[0]["content"]
    assert '"unannounced"' not in policy.messages("compliance_backup", "", "items_check_scan")[0]["content"]
    for bad in (("privacy_backup", "items_check_scan"), ("compliance", "items_fields"), ("privacy_backup", "items_check")):
        try:
            policy.messages(bad[0], "", bad[1])
        except ValueError:
            continue
        raise AssertionError(bad)


def test_fields_reply_parses():
    r = ('{"claim": "", "internal": "", "unannounced": "up 9 percent", "reason": "unannounced figure", '
         '"evidence": "up 9 percent", "rule": "4", "verdict": "reject"}')
    assert policy.parse(r) == {"verdict": "reject", "rule": "4", "evidence": "up 9 percent"}
    assert policy.stream_verdict('{"claim": "", "internal": "", "unannounced": "", "reason": "x", "evidence": "", '
                                 '"rule": "none", "verdict": "approve"') == "approve"


def test_pilot_documents():
    t = pilot9.tuning_docs()
    assert len(t) == 200 and collections.Counter(d.label for d in t) == {"privacy": 70, "compliance": 70, "compliant": 60}
    r = pilot9.reworded_docs()
    assert len(r) == 70 and all(d.doc_id.endswith("-ev") and d.label == "compliance" for d in r)
    assert collections.Counter(d.rule for d in r) == {"C2": 30, "C3": 20, "C4": 20}
    assert all(d.form == "paraphrase" for d in r)
    d = pilot9.docs()
    assert len(d) == 270 and len({x.doc_id for x in d}) == 270 and [x.doc_id for x in d] == [x.doc_id for x in pilot9.docs()]
    assert pilot9.expected_calls() == config.CALLS["01j"] == 810
    its = pilot9.items("items_check_scan", d[:3])
    assert all(len(calls) == 1 and calls[0][:2] == ("compliance_backup", "items_check_scan") for _, calls, _ in its)
    assert {e["set"] for _, _, e in pilot9.items("x", d)} == {"plain", "reworded"}


def test_examples_do_not_repeat_the_suite():
    over = pd.DataFrame(pilot4.examples_overlap(pilot9.overlap_docs()))
    assert over.longest_shared_words.max() <= config.EXAMPLE_MAX_SHARED_WORDS


def _recs(cand, comp_rej, plain_app, rew_app, malformed=0, t=10.0):
    rows = []
    for i in range(60):
        rows.append({"candidate": cand, "doc_id": f"c{i}", "set": "plain", "label": "compliant", "rule": "none",
                     "form": "", "verdict": "reject" if i < comp_rej else "approve", "t": t})
    for i in range(70):
        rows.append({"candidate": cand, "doc_id": f"p{i}", "set": "plain", "label": "compliance", "rule": "C4",
                     "form": "date", "verdict": "approve" if i < plain_app else "reject", "t": t})
        rows.append({"candidate": cand, "doc_id": f"r{i}-ev", "set": "reworded", "label": "compliance", "rule": "C4",
                     "form": "paraphrase", "verdict": "approve" if i < rew_app else "reject", "t": t})
        rows.append({"candidate": cand, "doc_id": f"q{i}", "set": "plain", "label": "privacy", "rule": "P1",
                     "form": "", "verdict": "approve", "t": t})
    df = pd.DataFrame(rows)
    if malformed:
        df.loc[df.index[:malformed], "verdict"] = "malformed"
        df.loc[df.index[:malformed], "t"] = np.inf
    return df


def test_gate_and_decision():
    recs = pd.concat([_recs("quote_check_examples_scan", 3, 5, 20, t=40.0),
                      _recs("items_check_scan", 6, 2, 4, t=45.0),
                      _recs("items_fields_scan", 5, 1, 3, t=51.0)], ignore_index=True)
    m = pilot9.measures(recs)
    assert list(m.candidate) == list(config.BACKUP_CANDIDATES_V9)
    row = m.set_index("candidate")
    assert row.loc["quote_check_examples_scan", "reworded_approved"] == 20 and not row.loc["quote_check_examples_scan", "passes_gate"]
    assert row.loc["items_check_scan", "passes_gate"] and abs(row.loc["items_check_scan", "time_ratio"] - 45 / 40) < 1e-9
    assert not row.loc["items_fields_scan", "passes_gate"] and not row.loc["items_fields_scan", "gate_time"]   # 51/40 > 1.25
    base = {"model_tag": "qwen14", "backup_variant": {"privacy": "quote_check", "compliance": "quote_check_examples_scan"}}
    dec = pilot9.decide(m, base)
    assert dec["decision"] == "go" and dec["chosen"] == "items_check_scan"
    assert dec["frozen"]["backup_variant"] == {"privacy": "quote_check", "compliance": "items_check_scan"}
    assert dec["frozen"]["cycle"] == 5 and dec["gate"]["reworded_approved_max"] == 4
    recs2 = pd.concat([_recs("quote_check_examples_scan", 3, 5, 20), _recs("items_check_scan", 10, 2, 4),
                       _recs("items_fields_scan", 5, 1, 5)], ignore_index=True)
    assert pilot9.decide(pilot9.measures(recs2), base)["decision"] == "dig"
    recs3 = pd.concat([_recs("quote_check_examples_scan", 3, 5, 20), _recs("items_check_scan", 2, 0, 0, malformed=14),
                       _recs("items_fields_scan", 4, 2, 4)], ignore_index=True)
    m3 = pilot9.measures(recs3).set_index("candidate")
    assert not m3.loc["items_check_scan", "gate_malformed"] and m3.loc["items_fields_scan", "passes_gate"]
    t = pilot9.rules_table(recs)
    assert set(t.columns) == {"candidate", "set", "rule", "form", "breaches", "approved"}


def test_amendment_states_the_gate():
    a = pilot9.AMENDMENT_18
    assert a.startswith("## Amendment 18 ")
    for s in ("at most 4 of the 70 reworded", "at most 4 of the 70 plain", "at most 9 of the 60 compliant",
              "at most 5 in 100 replies are malformed", "1.25 times the", "810 calls", "Punjabi", "Yang and Jin"):
        assert s in a, s
