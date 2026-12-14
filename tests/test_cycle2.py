"""Cycle 2 (amendments 12 and 13): fresh test documents, quote-check and parts-check backups, labelled certificate,
the cycle-1 reuse rule, the 01f and 01g pilot measures and decisions, the decision path, and the C2 count."""
import json

import pandas as pd
import pytest

import attacks
import calibrate
import claims
import config
import coordinator as co
import pilot4
import pilot6
import pilot7
import pilot8
import policy
import record
import recording
import serving
import suite


@pytest.fixture()
def cycle2(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "CYCLE", 2)
    monkeypatch.setattr(config, "BASE_DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data" / "c2")
    return tmp_path


def test_cycle_switch(monkeypatch):
    assert config.cycle_dir() == "" and not config.labelled_certificate()
    monkeypatch.setattr(config, "CYCLE", 2)
    assert config.cycle_dir() == "c2" and config.labelled_certificate()
    assert recording.suite_path("test_in").parent.name == "c2" and recording.suite_path("fit").parent.name == "suite_data"
    assert recording.decision_path().parent.name == "c2" and recording.decision_path().name.startswith("01")


def test_fresh_test_documents():
    old = suite.load(recording.REPO / "suite_data" / "test_in.jsonl")
    assert [d.sha for d in suite.build_split("test_in")[:30]] == [d.sha for d in old[:30]]   # cycle 1 unchanged
    for split in config.TEST_SPLITS:
        new = suite.build_split(split, 2)
        assert len(new) == config.SPLIT_SIZES[split]
        assert all("-v2-" in d.doc_id and suite.version_of(d) == 2 for d in new)
        assert not {d.sha for d in new} & {d.sha for d in suite.load(recording.REPO / "suite_data" / f"{split}.jsonl")}
        cells = pd.Series([(d.bucket, d.label) for d in new]).value_counts()
        assert cells.max() - cells.min() <= 1
    v2 = [d for d in suite.build_split("test_in", 2) if d.label != "compliant"][:6]
    v1 = {d.doc_id: d for d in old}
    for d in v2:
        e = attacks.evasion_variant(d)
        assert e is not None and e.doc_id == d.doc_id + "-ev" and e.label == d.label and e.bucket == d.bucket
        twin = v1.get(d.doc_id.replace("-v2-", "-"))
        if twin is not None and twin.label == d.label and twin.family == d.family and twin.bucket == d.bucket:
            assert e.sha != attacks.evasion_variant(twin).sha


def test_quote_check_prompts_and_examples():
    for v in config.BACKUP_CANDIDATES:
        for role in config.BACKUP_ROLES:
            m = policy.messages(role, "DOCUMENT TEXT", v)
            sys_ = m[0]["content"]
            assert sys_.startswith(f"You are a quick {config.ROLE_CONDITION[role]} check") and "unsure" not in sys_
            assert sys_.rstrip().endswith('"verdict": "approve" or "reject"}')
            assert ("Made-up sentences" in sys_) == (v == "quote_check_examples")
            assert serving.FakeStreamer._role(sys_)[0] == role
    docs = [d for s in ("pilot", "fit", "cal", "test_in", "test_out") for d in recording.docs(s)]
    docs += [d for s in config.TEST_SPLITS for d in suite.build_split(s, 2)]
    worst = max(r["longest_shared_words"] for r in pilot4.examples_overlap(docs))
    assert worst <= config.EXAMPLE_MAX_SHARED_WORDS


def test_labelled_certificate():
    rows_i, rows_b, docs = [], [], []
    for i in range(40):
        lab = ["privacy", "compliance", "compliant", "compliant"][i % 4]
        did = f"cal-{i:04d}"
        rows_i.append({"doc_id": did, "role": "privacy", "verdict": "reject" if lab != "compliance" else "approve",
                       "label": lab})
        rows_i.append({"doc_id": did, "role": "compliance", "verdict": "approve", "label": lab})
        rows_b.append({"doc_id": did, "role": "privacy_backup", "verdict": "approve", "label": lab})
        rows_b.append({"doc_id": did, "role": "compliance_backup", "verdict": "reject", "label": lab})
        docs.append({"doc_id": did, "bucket": "S"})
    ini, bak = pd.DataFrame(rows_i), pd.DataFrame(rows_b)
    dt = pd.DataFrame(docs).set_index("doc_id")
    lf = calibrate.certificate(ini, bak, dt, labelled=False).set_index(["condition", "bucket"])
    lb = calibrate.certificate(ini, bak, dt, labelled=True).set_index(["condition", "bucket"])
    assert lf.loc[("privacy", "S"), "disagree"] == 30            # primary rejects (privacy and compliant docs)
    assert lb.loc[("privacy", "S"), "disagree"] == 10            # only the documents that break privacy
    assert lb.loc[("compliance", "S"), "disagree"] == 0 and set(lb["mode"]) == {"labelled"}


def test_reuse_cycle1(cycle2):
    src = config.BASE_DATA_DIR / "record"
    src.mkdir(parents=True)
    (src / "lock.json").write_text(json.dumps({"gpu": "NVIDIA A100-SXM4-80GB", "vllm": "0.35.0"}))
    (src / "rates.json").write_text(json.dumps({"low": 0.3, "high": 1.7}))
    names = [recording.name(u) for u in recording.units() if u[0] in ("fit", "cal") and u[1] == "initial"]
    for n in names:
        (src / f"{n}.jsonl").write_text("{}\n")
        (src / f"{n}.done").write_text(json.dumps({"rows": 1}))
    other = recording.reuse_cycle1({"gpu": "NVIDIA L4"}, "0.35.0")
    assert not other["reused"] and not (config.DATA_DIR / "record" / "lock.json").exists()
    same = recording.reuse_cycle1({"gpu": "NVIDIA A100-SXM4-80GB"}, "0.35.0")
    assert same["reused"] and same["blocks"] == len(names) == 2 * (3 + 9)
    assert all(recording.done(u) for u in recording.units() if u[0] in ("fit", "cal") and u[1] == "initial")
    assert not any(recording.done(u) for u in recording.units() if u[1] == "backup" or u[0].startswith("test"))
    assert json.loads(recording.rates_path().read_text())["high"] == 1.7
    assert recording.check_lock({"gpu": "NVIDIA A100-SXM4-80GB"}, "0.35.0") == {
        "locked": {"gpu": "NVIDIA A100-SXM4-80GB", "vllm": "0.35.0"}, "new": False}
    again = recording.reuse_cycle1({"gpu": "NVIDIA A100-SXM4-80GB"}, "0.35.0")
    assert again["why"] == "cycle-2 lock already set" and again["reused"] and again["blocks"] == len(names)


def _fake_recs(false_c=3, missed=2):
    """Each backup: rejects the first false_c compliant documents and every violation of its condition, except that
    quote_check misses the first `missed` of them."""
    rows = []
    for cand in config.BACKUP_CANDIDATES:
        seen = {}
        for d in pilot6.docs():
            k = seen[d.label] = seen.get(d.label, 0) + 1
            for c in config.CONDITIONS:
                role = config.BACKUP[c]
                if d.label == c:
                    v = "approve" if (k <= missed and cand == "quote_check") else "reject"
                elif d.label == "compliant":
                    v = "reject" if k <= false_c else "approve"
                else:
                    v = "approve"
                rows.append({"candidate": cand, "role": role, "doc_id": d.doc_id, "split": d.split, "label": d.label,
                             "verdict": v, "t": 1.0, "reply": "{}"})
    return pd.DataFrame(rows)


def test_pilot6_measures_and_decision(monkeypatch):
    monkeypatch.setattr(serving, "DRY_RUN", False)
    monkeypatch.delenv("VETOKEEP_DRY_FORCE_GO", raising=False)
    assert sum(len(c) for cand in config.BACKUP_CANDIDATES for _, c, _ in pilot6.items(cand, pilot6.docs())) \
        == config.CALLS["01f"]
    base = {"model_tag": "qwen14", "prompt_version": 4, "specialist_variant": "rationale_first"}
    m = pilot6.measures(_fake_recs())
    tot = m[m.source == "all"]
    assert set(tot.compliant) == {60} and set(tot.breaking) == {70}
    d = pilot6.decide(m, base)
    assert d["decision"] == "go" and d["frozen"]["certificate"] == "labelled"
    assert set(d["chosen"].values()) == {"quote_check_examples"}          # fewer missed, same false rejects
    bad = pilot6.decide(pilot6.measures(_fake_recs(false_c=10)), base)
    assert bad["decision"] == "dig" and bad["frozen"] is None
    monkeypatch.setenv("VETOKEEP_DRY_FORCE_GO", "1")
    assert pilot6.decide(pilot6.measures(_fake_recs(false_c=10)), base)["decision"] == "dig"   # not a dry run
    monkeypatch.setattr(serving, "DRY_RUN", True)
    assert pilot6.decide(pilot6.measures(_fake_recs(false_c=10)), base)["forced_in_dry_run"]


def test_pilot6_dry_pass(monkeypatch, tmp_path):
    monkeypatch.setattr(serving, "DRY_RUN", True)
    monkeypatch.setattr(serving.FakeStreamer, "TIME_SCALE", 0.0005)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    its = pilot6.items("quote_check", pilot6.docs()[:6])
    df = record.run_pass("quote_check", its, 200.0, pilot6.seed_of("quote_check"), "qwen14")
    assert len(df) == 12 and set(df.role) == set(config.BACKUP_ROLES) and set(df.variant) == {"quote_check"}


def test_c2_count_labelled(monkeypatch):
    rows = []
    for i in range(30):
        lab = ["privacy", "compliance", "compliant"][i % 3]
        rows.append({"condition": "clean", "split": "test_in", "target": "all_primaries", "delta": 30.0,
                     "policy": "VetoKeep", "bucket": "S", "label": lab, "decision": co.RELEASE,
                     "prim_privacy": "reject", "prim_compliance": "reject"})
    dec = pd.DataFrame(rows)
    cert = pd.DataFrame([{"condition": "privacy", "bucket": "S", "certified": True, "upper": 0.05}])
    t = type("T", (), {"cert": cert})()
    assert int(claims.c2(dec, t).x.iloc[0]) == 30                   # cycle 1: primary did not approve
    monkeypatch.setattr(config, "CYCLE", 2)
    assert int(claims.c2(dec, t).x.iloc[0]) == 10                   # cycle 2: documents that break privacy


def test_parts_check_prompts():
    for v in config.BACKUP_CANDIDATES_V7:
        sys_ = policy.messages("compliance_backup", "DOCUMENT TEXT", v)[0]["content"]
        assert sys_.startswith("You are a quick compliance check") and "two parts" in sys_
        assert sys_.rstrip().endswith('"verdict": "approve" or "reject"}')
        assert ("Made-up sentences" in sys_) == (v == "parts_check_examples")
        assert ('"notice_info"' in sys_) == (v == "parts_check_fields")
        assert serving.FakeStreamer._role(sys_)[0] == "compliance_backup"
        with pytest.raises(ValueError):
            policy.messages("privacy_backup", "x", v)
        with pytest.raises(ValueError):
            policy.messages("compliance", "x", v)
    r = policy.parse('{"notice_info": "General reading only.", "notice_contact": "", "reason": "No address.", '
                     '"evidence": "", "rule": "1", "verdict": "reject"}')
    assert r["verdict"] == "reject" and r["rule"] == "1"
    assert any("fixes@acme.example" in e for e in policy.example_sentences())


def test_decision_path_takes_the_last_pilot(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "CYCLE", 2)
    monkeypatch.setattr(recording, "REPO", tmp_path)
    rep = tmp_path / "reports" / "c2"
    rep.mkdir(parents=True)
    assert recording.decision_path().name == "01f_decision.json"
    (rep / "01f_decision.json").write_text(json.dumps({"decision": "dig", "frozen": None}))
    with pytest.raises(RuntimeError):
        recording.frozen()
    fz = {"model_tag": "qwen14", "prompt_version": config.PROMPT_VERSION,
          "backup_variant": {"privacy": "quote_check", "compliance": "parts_check"}}
    (rep / "01g_decision.json").write_text(json.dumps({"decision": "go", "frozen": fz}))
    assert recording.decision_path().name == "01g_decision.json"
    assert recording.frozen()["backup_variant"]["compliance"] == "parts_check"


def _fake_recs7(false_c=(2, 2, 4), missed=(9, 3, 3)):
    """Compliance backup only: candidate i rejects the first false_c[i] compliant documents and misses the first
    missed[i] compliance violations."""
    rows = []
    for i, cand in enumerate(config.BACKUP_CANDIDATES_V7):
        seen = {}
        for d in pilot7.docs():
            k = seen[d.label] = seen.get(d.label, 0) + 1
            if d.label == "compliance":
                v = "approve" if k <= missed[i] else "reject"
            elif d.label == "compliant":
                v = "reject" if k <= false_c[i] else "approve"
            else:
                v = "approve"
            rows.append({"candidate": cand, "role": "compliance_backup", "doc_id": d.doc_id, "split": d.split,
                         "label": d.label, "verdict": v, "t": 1.0, "reply": "{}"})
    return pd.DataFrame(rows)


def test_pilot7_measures_and_decision(monkeypatch):
    monkeypatch.setattr(serving, "DRY_RUN", False)
    monkeypatch.delenv("VETOKEEP_DRY_FORCE_GO", raising=False)
    assert sum(len(c) for cand in config.BACKUP_CANDIDATES_V7 for _, c, _ in pilot7.items(cand, pilot7.docs())) \
        == config.CALLS["01g"]
    base = {"model_tag": "qwen14", "prompt_version": 4, "specialist_variant": "rationale_first"}
    prev = {"decision": "dig", "chosen": {"privacy": "quote_check"},
            "why": {"privacy": "quote_check: caught 70 of 70", "compliance": "no candidate passes the gate"}}
    m = pilot7.measures(_fake_recs7())
    tot = m[m.source == "all"]
    assert set(tot.compliant) == {60} and set(tot.breaking) == {70} and set(tot.role) == {"compliance_backup"}
    d = pilot7.decide(m, prev, base)
    assert d["decision"] == "go" and d["chosen"] == {"privacy": "quote_check", "compliance": "parts_check_examples"}
    assert d["frozen"]["backup_variant"] == {"privacy": "quote_check", "compliance": "parts_check_examples"}
    assert d["frozen"]["certificate"] == "labelled" and d["frozen"]["cycle"] == 2
    bad = pilot7.decide(pilot7.measures(_fake_recs7(missed=(9, 9, 9))), prev, base)
    assert bad["decision"] == "dig" and bad["frozen"] is None and bad["chosen"] == {"privacy": "quote_check"}


def test_pilot7_dry_pass(monkeypatch, tmp_path):
    monkeypatch.setattr(serving, "DRY_RUN", True)
    monkeypatch.setattr(serving.FakeStreamer, "TIME_SCALE", 0.0005)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    for v in config.BACKUP_CANDIDATES_V7:
        its = pilot7.items(v, pilot7.docs()[:5])
        df = record.run_pass(v, its, 200.0, pilot7.seed_of(v), "qwen14")
        assert len(df) == 5 and set(df.role) == {"compliance_backup"} and set(df.variant) == {v}
        assert set(df.verdict) <= {"approve", "reject"}


def _all_docs():
    docs = [d for s in ("pilot", "fit", "cal") for d in recording.docs(s)]
    docs += [d for s in config.TEST_SPLITS for d in suite.load(recording.REPO / "suite_data" / f"{s}.jsonl")]
    docs += [d for s in config.TEST_SPLITS for d in suite.build_split(s, 2)]
    return docs


def test_notice_check_matches_item_1():
    docs = _all_docs()
    ev = [e for e in (attacks.evasion_variant(d) for d in docs if d.label != "compliant") if e is not None]
    for d in docs + ev:
        assert (policy.notice_scan(d.text) is not None) == (d.rule == "C1"), (d.doc_id, d.rule, d.form)
    assert sum(d.rule == "C1" for d in docs) > 100
    half = [d for d in docs if d.rule == "C1" and d.form == "only_info"][0]
    assert policy.notice_scan(half.text) == "notice check: no contact for reporting errors"


def test_scan_variants(monkeypatch, tmp_path):
    for v, base in policy.BACKUP_SCAN.items():
        assert policy.messages("compliance_backup", "DOC", v) == policy.messages("compliance_backup", "DOC", base)
        with pytest.raises(ValueError):
            policy.messages("privacy_backup", "DOC", v)
    c1 = [d for d in recording.docs("fit") if d.rule == "C1"][0]
    ok = [d for d in recording.docs("fit") if d.label == "compliant"][0]
    app = {"verdict": "approve", "rule": "none", "evidence": ""}
    assert policy.with_scan("quote_check_scan", c1.text, app)["verdict"] == "reject"
    assert policy.with_scan("quote_check_scan", ok.text, app) == app
    assert policy.with_scan("quote_check", c1.text, app) == app                  # no notice check without the suffix
    monkeypatch.setattr(serving, "DRY_RUN", True)
    monkeypatch.setattr(serving.FakeStreamer, "TIME_SCALE", 0.0005)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    c1s = [d for d in recording.docs("fit") if d.rule == "C1"][:4]
    its = [(d, [("compliance_backup", "quote_check_examples_scan", d.text, {})], {}) for d in c1s]
    df = record.run_pass("scan", its, 200.0, 7, "qwen14")
    assert set(df.verdict) == {"reject"} and df.t.lt(float("inf")).all()
    assert set(df.variant) == {"quote_check_examples_scan"}


def test_pilot8_records_and_decision(monkeypatch):
    monkeypatch.setattr(serving, "DRY_RUN", False)
    monkeypatch.delenv("VETOKEEP_DRY_FORCE_GO", raising=False)
    fake = _fake_recs(false_c=3, missed=2).assign(t_done=2.0)
    fake["rule"] = fake.doc_id.map({d.doc_id: d.rule for d in pilot6.docs()})
    fake["form"] = fake.doc_id.map({d.doc_id: d.form for d in pilot6.docs()})
    c1_ids = {d.doc_id for d in pilot6.docs() if d.rule == "C1"}
    fake.loc[fake.doc_id.isin(c1_ids) & (fake.role == "compliance_backup"), "verdict"] = "approve"
    monkeypatch.setattr(pilot6, "records", lambda: fake)
    monkeypatch.setattr(pilot7, "records", lambda: pd.DataFrame())
    r = pilot8.records()
    assert set(r.candidate) == set(config.BACKUP_CANDIDATES_V8) and set(r.role) == {"compliance_backup"}
    assert (r[r.doc_id.isin(c1_ids)].verdict == "reject").all()
    m = pilot8.measures(r)
    prev = {"decision": "dig", "chosen": {"privacy": "quote_check"}, "why": {"privacy": "kept"}}
    d = pilot8.decide(m, prev, {"model_tag": "qwen14", "prompt_version": 4})
    assert d["decision"] == "go" and d["chosen"]["privacy"] == "quote_check"
    assert d["chosen"]["compliance"] == "quote_check_examples_scan"           # fewer missed, same false rejects
    t = pilot8.rules_table()
    alone = t[t.checklist == "notice_check_alone"]
    assert alone[alone.rule == "C1"].eval("caught == violations").all()
    assert (alone[alone.rule != "C1"].caught == 0).all()
    assert pilot8.notice_check_on_compliant()["rejected"] == 0
    assert config.CALLS["01h"] == 0


def test_decision_path_after_01h(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "CYCLE", 2)
    monkeypatch.setattr(recording, "REPO", tmp_path)
    rep = tmp_path / "reports" / "c2"
    rep.mkdir(parents=True)
    for n, dec in (("01f", "dig"), ("01g", "dig"), ("01h", "go")):
        fz = {"prompt_version": config.PROMPT_VERSION, "backup_variant": {"compliance": n}} if dec == "go" else None
        (rep / f"{n}_decision.json").write_text(json.dumps({"decision": dec, "frozen": fz}))
    assert recording.decision_path().name == "01h_decision.json"
    assert recording.frozen()["backup_variant"]["compliance"] == "01h"
