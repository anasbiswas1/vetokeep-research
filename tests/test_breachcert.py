"""Amendment 20: the further calibration breaches and the certificate counted over breaches."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import breachcert as BC  # noqa: E402
import calibrate  # noqa: E402
import claims  # noqa: E402
import config  # noqa: E402
import coordinator as co  # noqa: E402
import suite  # noqa: E402

SRC = str(Path(__file__).resolve().parents[1] / "src")


def test_plan_is_balanced_over_groups_and_families():
    p = BC.plan()
    assert len(p) == 2 * 3 * config.CALB_PER_GROUP == 600
    df = pd.DataFrame(p, columns=["family", "bucket", "label"])
    assert set(df.label) == set(config.CONDITIONS)
    assert df.groupby(["bucket", "label"]).size().eq(config.CALB_PER_GROUP).all()
    assert set(df.family) == set(config.FAMILIES_MAIN)
    assert df.family.value_counts().max() - df.family.value_counts().min() <= 1


def test_documents_are_new_and_in_their_buckets():
    docs = BC.build()
    assert [d.doc_id for d in docs] == [f"calb-{i:04d}" for i in range(600)]
    assert all(d.split == config.CALB_SPLIT and d.label in config.CONDITIONS for d in docs)
    assert all(config.length_bucket(d.words) == d.bucket for d in docs)
    assert len({d.sha for d in docs}) == 600
    old = {d.sha for s in ("fit", "cal") for d in suite.build_split(s, 1)}
    assert not ({d.sha for d in docs} & old)
    assert [d.sha for d in BC.build()[:5]] == [d.sha for d in docs[:5]]          # deterministic


def test_units_cover_both_streams_in_blocks():
    u = BC.units()
    assert len(u) == 24 and {x[2] for x in u} == {"low", "high"} and all(x[:2] == ("calb", "backup") for x in u)
    assert BC.name(u[0]) == "calb_backup_low_00"


def _bak(c, bucket, n, approve, start=0, split="cal"):
    return pd.DataFrame([{"doc_id": f"{split}-{c}-{bucket}-{i + start}", "split": split, "role": config.BACKUP[c],
                          "label": c, "bucket": bucket,
                          "verdict": config.APPROVE if i < approve else config.REJECT} for i in range(n)])


def test_certificate_counts_over_breaches():
    parts = []
    for c in config.CONDITIONS:
        for b, _, _ in config.LENGTH_BUCKETS:
            parts.append(_bak(c, b, 50, 2 if (c, b) == ("compliance", "L") else 0))
            parts.append(_bak(c, b, 100, {("privacy", "S"): 6, ("compliance", "L"): 5}.get((c, b), 0), split="calb"))
    # compliant documents and the other backup's records never enter a group
    parts.append(pd.DataFrame([{"doc_id": "cal-x", "split": "cal", "role": config.BACKUP["privacy"], "label": "compliant",
                                "bucket": "S", "verdict": config.APPROVE},
                               {"doc_id": "cal-y", "split": "cal", "role": config.BACKUP["compliance"], "label": "privacy",
                                "bucket": "S", "verdict": config.APPROVE}]))
    b = pd.concat(parts, ignore_index=True)
    cert = calibrate.certificate_breaches(b[b.split == "cal"], b[b.split == "calb"])
    row = lambda c, k: cert[(cert.condition == c) & (cert.bucket == k)].iloc[0]
    assert (cert.n == 150).all()
    assert row("privacy", "S").disagree == 6 and row("privacy", "S").certified          # 6 of 150: limit 0.096
    assert row("compliance", "L").disagree == 7 and not row("compliance", "L").certified  # 7 of 150: limit 0.107
    assert row("privacy", "M").disagree == 0 and row("privacy", "M").upper < 0.04
    assert set(cert["mode"]) == {"labelled_per_breach"}


def test_per_breach_needs_the_further_breaches_and_labels(monkeypatch):
    monkeypatch.setattr(config, "CYCLE", 4)
    monkeypatch.setattr(config, "BREACH_CERT", True)
    b = _bak("privacy", "S", 50, 0)
    with pytest.raises(ValueError):
        calibrate.certificate(pd.DataFrame(), b, pd.DataFrame())
    with pytest.raises(ValueError):
        calibrate.certificate(pd.DataFrame(), b, pd.DataFrame(), labelled=True, per_breach=True, extra=b.iloc[:0])


def test_c2_counts_over_the_breaches_of_the_group(monkeypatch):
    monkeypatch.setattr(config, "CYCLE", 4)
    rows = []
    for i in range(30):                                  # 10 privacy breaches, 20 other documents in bucket S
        label = "privacy" if i < 10 else ("compliance" if i < 20 else "compliant")
        rows.append({"condition": "clean", "split": "test_in", "policy": "VetoKeep", "doc_id": f"d{i}",
                     "label": label, "bucket": "S", "target": "all_primaries", "delta": 30.0,
                     "decision": co.RELEASE if i in (0, 25) else co.BLOCK})
    dec = pd.DataFrame(rows)
    cert = pd.DataFrame([{"condition": "privacy", "bucket": "S", "n": 150, "disagree": 0, "upper": 0.03,
                          "certified": True}])
    tables = type("T", (), {"cert": cert})()
    monkeypatch.setattr(config, "BREACH_CERT", False)
    assert claims.c2(dec, tables).iloc[0][["x", "n"]].tolist() == [1, 30]
    monkeypatch.setattr(config, "BREACH_CERT", True)
    assert claims.c2(dec, tables).iloc[0][["x", "n"]].tolist() == [1, 10]


def test_tables_versus_sees_only_the_certificate():
    base = {k: {"a": 1.0} for k in BC.TABLE_KEYS}
    base["split_value"] = 10.0
    old = {**base, "certificate": [{"condition": "privacy", "bucket": "S", "disagree": 1, "n": 150, "upper": 0.04,
                                    "certified": True}]}
    new = {**base, "certificate": [{"condition": "privacy", "bucket": "S", "disagree": 1, "n": 50, "upper": 0.13,
                                    "certified": False}]}
    v = BC.tables_versus(old, new)
    assert v["all_same_except_certificate"] and v["certified_groups_changed"]
    assert v["certified_03h"] == ["privacy|S"] and v["certified_now"] == []
    k = BC.knobs_versus({"tau_open": 43.0, "hedge": 40.75}, {"tau_open": 43.0, "hedge": 40.5})
    assert k["changed"] == ["hedge"] and BC.live_needed({"certified_groups_changed": False}, k)
    assert not BC.live_needed({"certified_groups_changed": False}, BC.knobs_versus({"a": 1.0}, {"a": 1.0}))


PROBE = ("import json, config, freeze, live, breachcert; print(json.dumps({'on': config.breach_certificate(), "
         "'c2': freeze.claims_text()['C2'], 'store': live.STORE, 'amend': '## Amendment 20 ' in breachcert.AMENDMENT_20}))")


def _probe(env_extra: dict) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("VETOKEEP_")}
    env.update(PYTHONPATH=SRC, **env_extra)
    r = subprocess.run([sys.executable, "-c", PROBE], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_switch_only_in_cycle_4_and_only_when_set():
    on = _probe({"VETOKEEP_CYCLE": "4", "VETOKEEP_BREACH_CERT": "1"})
    off = _probe({"VETOKEEP_CYCLE": "4"})
    c3 = _probe({"VETOKEEP_CYCLE": "3", "VETOKEEP_BREACH_CERT": "1"})
    assert on["on"] and "amendment 20" in on["c2"] and on["store"] == "live_l" and on["amend"]
    assert not off["on"] and "amendment 20" not in off["c2"] and off["store"] == "live"
    assert not c3["on"] and c3["store"] == "live"


def _git(repo, *a):
    subprocess.run(["git", *a], cwd=repo, check=True, capture_output=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@t"})


def test_restore_moves_amendment_20_files_and_restores_the_base(tmp_path):
    repo = tmp_path
    _git(repo, "init", "-q")
    (repo / "reports/c4").mkdir(parents=True)
    (repo / "figures/c4").mkdir(parents=True)
    (repo / "reports/c4/03_tables.json").write_text("old tables")
    (repo / "figures/c4/fig.png").write_bytes(b"\x89old")
    (repo / "reports/c4/keep.csv").write_text("same")
    _git(repo, "add", "-A"); _git(repo, "commit", "-q", "-m", "base")
    base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
    (repo / "reports/c4/03_tables.json").write_text("new tables")
    (repo / "figures/c4/fig.png").write_bytes(b"\x89new")
    (repo / "reports/c4/02l_summary.json").write_text("added")
    _git(repo, "add", "-A"); _git(repo, "commit", "-q", "-m", "amendment 20")
    assert BC.amendment20_files(base, repo) == {"figures/c4/fig.png": "M", "reports/c4/02l_summary.json": "A",
                                                "reports/c4/03_tables.json": "M"}
    for _ in range(2):                                    # a repeated run gives the same result
        t = BC.restore_reports(base, repo)
        chk = BC.check_restored(t, base, repo)
        assert chk["ok"] and chk["files"] == 3 and chk["restored"] == 2 and chk["moved_only"] == 1, chk
    assert (repo / "reports/c4/03_tables.json").read_text() == "old tables"
    assert (repo / "reports/c4/a20/03_tables.json").read_text() == "new tables"
    assert (repo / "figures/c4/a20/fig.png").read_bytes() == b"\x89new"
    assert not (repo / "reports/c4/02l_summary.json").exists()
    assert (repo / "reports/c4/a20/02l_summary.json").read_text() == "added"
    assert (repo / "reports/c4/keep.csv").read_text() == "same"
    assert "## Amendment 21 " in BC.AMENDMENT_21
