"""Cycle 2 (amendment 12): fresh test documents, quote-check backups, labelled certificate, the cycle-1 reuse rule,
the 01f pilot measures and decision, and the C2 count."""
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
    assert recording.decision_path().name == "01f_decision.json"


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
