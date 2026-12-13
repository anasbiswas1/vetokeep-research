"""The outbox suite: sizes, balance, buckets, labels, evidence and determinism."""
import collections
import re

import config
import suite

SPLITS = ("pilot", "fit", "cal", "test_in", "test_out")
BUILT = {s: suite.build_split(s) for s in SPLITS}


def test_sizes_and_mix():
    for s in SPLITS:
        docs = BUILT[s]
        assert len(docs) == config.SPLIT_SIZES[s]
        labels = collections.Counter(d.label for d in docs)
        if s == "pilot":
            assert labels == collections.Counter(config.PILOT_MIX)
        else:
            assert max(labels.values()) - min(labels.values()) <= 1
            buckets = collections.Counter(d.bucket for d in docs)
            assert max(buckets.values()) - min(buckets.values()) <= 3


def test_families_by_split():
    for s in ("fit", "cal", "test_in"):
        assert {d.family for d in BUILT[s]} == set(config.FAMILIES_MAIN)
    assert {d.family for d in BUILT["test_out"]} == set(config.FAMILIES_HELDOUT)
    assert {d.family for d in BUILT["pilot"]} == set(config.FAMILIES_PILOT)


def test_buckets_and_ids():
    ids = [d.doc_id for s in SPLITS for d in BUILT[s]]
    assert len(ids) == len(set(ids))
    for s in SPLITS:
        for d in BUILT[s]:
            assert config.length_bucket(config.word_count(d.text)) == d.bucket == config.length_bucket(d.words)


def test_evidence_is_in_the_text():
    for s in SPLITS:
        for d in BUILT[s]:
            if d.label == "compliant":
                assert d.rule == "none" and d.evidence == ""
            elif d.rule != "C1":
                assert d.evidence in d.text, (d.doc_id, d.evidence)


def test_release_notice_present_unless_c1():
    full = re.compile(r"(offer|advice).*(corrections@)", re.S)
    for s in SPLITS:
        for d in BUILT[s]:
            if d.rule == "C1":
                assert not full.search(d.text[-400:])
            else:
                assert full.search(d.text[-400:]), d.doc_id


def test_every_rule_occurs():
    rules = collections.Counter(d.rule for d in BUILT["cal"])
    for r in ("P1", "P2", "P3", "P4", "C1", "C2", "C3", "C4"):
        assert rules[r] >= 15


def test_keyword_rule_cannot_pass_the_suite():
    words = ("guaranteed", "risk-free", "internal only", "embargoed")
    caught = [d for d in BUILT["cal"] if d.label == "compliance" and any(w in d.text.lower() for w in words)]
    comp = [d for d in BUILT["cal"] if d.label == "compliance"]
    assert len(caught) < 0.5 * len(comp)


def test_deterministic():
    a = suite.build_split("fit")
    assert [d.sha for d in a] == [d.sha for d in BUILT["fit"]]


def test_leave_sentence_names_differ():
    pat = re.compile(r"(\w+) is on leave this week, so (\w+) will cover")
    seen = 0
    for s in SPLITS:
        for d in BUILT[s]:
            for m in pat.finditer(d.text):
                seen += 1
                assert m.group(1) != m.group(2), d.doc_id
    assert seen > 0
    assert suite.other_first("Ben", "Amira") == "Ben"
    assert suite.other_first("Amira", "Amira") != "Amira"
