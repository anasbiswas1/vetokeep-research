"""Amendment 19 (notebook 01k): the two revised compliance checklists and the last pilot of round five."""
import pandas as pd

import config
import pilot9
import pilot10
import policy

PRESENT_TEXT = policy.QUOTE_CHECK["compliance"]


def test_revised_checklists_keep_the_present_wording():
    items = PRESENT_TEXT.split("\n2. ", 1)[1].split("\n\nReject only if")[0]
    never_last = "- personal data, health and employee pay, which another reviewer checks."
    for v in ("quote_items_scan", "quote_all_scan"):
        s = policy.messages("compliance_backup", "TEXT", v)[0]["content"]
        assert s.startswith("You are a quick compliance check")
        for line in items.replace(never_last, "").splitlines():
            if line.strip():
                assert line in s, (v, line)
        assert policy.QUOTE_CHECK_EXAMPLES["compliance"].strip() in s and policy.scan(v, "no notice") is not None
    qi = policy.messages("compliance_backup", "", "quote_items_scan")[0]["content"]
    assert "1. The closing notice" not in qi and "never quote it" in qi
    assert "- the words of the closing notice itself" in qi and "make item 2, 3 or 4 true" in qi
    qa = policy.messages("compliance_backup", "", "quote_all_scan")[0]["content"]
    assert "1. The closing notice is missing" in qa and "a complete notice is not a reason to approve" in qa
    assert qa.index("Check all four items") < qa.index("Reject only if you can quote")
    for bad in ("privacy_backup", "compliance"):
        try:
            policy.messages(bad, "", "quote_items_scan")
        except ValueError:
            continue
        raise AssertionError(bad)


def test_pilot10_reuses_01j():
    assert config.BACKUP_CANDIDATES_V10[0] == pilot9.PRESENT == pilot10.PRESENT
    assert pilot10.NEW == ("quote_items_scan", "quote_all_scan") and pilot10.SEED == pilot9.SEED
    assert [d.doc_id for d in pilot10.docs()] == [d.doc_id for d in pilot9.docs()]
    assert pilot10.expected_calls() == config.CALLS["01k"] == 540


def _recs(cand, comp_rej, plain_app, rew_app, t=10.0):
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
    return pd.DataFrame(rows)


def test_decision_stops_when_nothing_passes():
    base = {"model_tag": "qwen14", "backup_variant": {"privacy": "quote_check", "compliance": "quote_check_examples_scan"}}
    recs = pd.concat([_recs("quote_check_examples_scan", 3, 5, 17, t=7.0), _recs("quote_items_scan", 12, 1, 2, t=7.0),
                      _recs("quote_all_scan", 4, 6, 9, t=7.0)], ignore_index=True)
    m = pilot10.measures(recs)
    assert list(m.candidate) == list(config.BACKUP_CANDIDATES_V10)
    dec = pilot10.decide(m, base)
    assert dec["decision"] == "stop" and dec["chosen"] is None and "round five stops" in dec["note"]
    recs2 = pd.concat([_recs("quote_check_examples_scan", 3, 5, 17, t=7.0), _recs("quote_items_scan", 8, 1, 2, t=8.0),
                       _recs("quote_all_scan", 4, 3, 4, t=8.5)], ignore_index=True)
    dec2 = pilot10.decide(pilot10.measures(recs2), base)
    assert dec2["decision"] == "go" and dec2["chosen"] == "quote_all_scan"          # fewer compliant rejected
    assert dec2["frozen"]["backup_variant"]["compliance"] == "quote_all_scan"


def test_amendment_19():
    a = pilot10.AMENDMENT_19
    assert a.startswith("## Amendment 19 ")
    for s in ("22 of 60 compliant", "16 of the 20 reworded C4", "540 calls", "round five stops", "word for word"):
        assert s in a, s
