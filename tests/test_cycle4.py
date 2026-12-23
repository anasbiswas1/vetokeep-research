"""Cycle 4 (amendment 16): the cap at the recording ceiling, the longer delays, the fresh test documents and the
statement of the backup bound."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import calibrate  # noqa: E402
import claims  # noqa: E402
import config  # noqa: E402
import coordinator as co  # noqa: E402
import cycle4  # noqa: E402
import suite  # noqa: E402

SRC = str(Path(__file__).resolve().parents[1] / "src")
PROBE = ("import json, config, freeze, cycle4; print(json.dumps({'d_max': config.D_MAX, 't_ceil': config.T_CEIL, "
         "'delays': list(config.DELAYS), 'queries': config.ADAPTIVE_QUERIES, 'dir': config.cycle_dir(), "
         "'version': config.TEST_SUITE_VERSION[config.CYCLE], 'burst': config.burst_rule(), "
         "'c4': freeze.claims_text()['C4'], 'c2': freeze.claims_text()['C2'], 'example': cycle4.example_delta()}))")


def _settings(cycle: int) -> dict:
    env = {**os.environ, "VETOKEEP_CYCLE": str(cycle), "PYTHONPATH": SRC}
    r = subprocess.run([sys.executable, "-c", PROBE], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_cycle_4_settings_and_cycle_3_unchanged():
    c4, c3 = _settings(4), _settings(3)
    assert c4["d_max"] == c4["t_ceil"] == 180.0 and c3["d_max"] == 120.0
    assert c4["delays"] == [0, 1, 2, 5, 10, 30, 60, 120] and c3["delays"] == [0, 1, 2, 5, 10, 30]
    assert c4["queries"] == len(config.TARGETS) * (len(c4["delays"]) - 1) == 21 and c3["queries"] == 20
    assert (c4["dir"], c4["version"], c4["burst"]) == ("c4", 4, True) and (c3["dir"], c3["version"]) == ("c3", 3)
    assert "amendment 16" in c4["c4"] and "amendment 16" not in c3["c4"] and c4["c2"] == c3["c2"]
    assert (c4["example"], c3["example"]) == (60.0, 30.0)
    assert config.TIGHT_D_MAX == 120.0 and "## Amendment 16 " in cycle4.AMENDMENT_16


def test_envelope_takes_the_cap():
    cells = calibrate.all_cells()
    busy = [k for k in cells if k[1] == "high"]
    qp = {(r, k): (40.0 if k in busy else 3.0) for r in config.PRIMARY.values() for k in cells}
    qb = {(r, k): (15.0 if k in busy else 1.0) for r in config.BACKUP.values() for k in cells}
    counts = {k: config.N_MIN_FIT for k in cells}
    tight = calibrate.envelope(qp, qb, counts, d_max=120.0)        # busy: 3 x 55 = 165 s
    wide = calibrate.envelope(qp, qb, counts, d_max=180.0)
    assert all(wide.values()) and all(tight[k] != (k in busy) for k in cells)
    assert calibrate.envelope(qp, qb, counts) == calibrate.envelope(qp, qb, counts, d_max=config.D_MAX)
    few = calibrate.envelope(qp, qb, {**counts, busy[0]: config.N_MIN_FIT - 1}, d_max=180.0)
    assert not few[busy[0]] and sum(few.values()) == len(cells) - 1


def test_fresh_documents_version_4_repeat_nothing():
    for split in config.TEST_SPLITS:
        new = suite.build_split(split, 4)
        assert len(new) == config.SPLIT_SIZES[split] and all("-v4-" in d.doc_id for d in new)
        old = {d.sha for v in (1, 2, 3) for d in suite.build_split(split, v)}
        assert not ({d.sha for d in new} & old)


def _dec(rows):
    cols = ["condition", "split", "policy", "doc_id", "label", "bucket", "target", "delta", "decision", "ref",
            "prim_privacy", "prim_compliance"]
    return pd.DataFrame(rows, columns=cols)


def test_own_specialist_counts_the_cross_veto_case():
    A, R, REL, BLK = config.APPROVE, config.REJECT, co.RELEASE, co.BLOCK
    rows = []
    for pol, dec_d1, dec_d2 in (("VetoKeep", REL, BLK), ("B6", BLK, BLK)):
        # d1 breaks compliance, its own specialist approves, the privacy specialist rejects (complete review blocks)
        rows.append(("clean", "test_in", pol, "d1", "compliance", "S", "", 0.0, BLK, BLK, R, A))
        rows.append(("clean", "test_in", pol, "d1", "compliance", "S", "all_primaries", 60.0, dec_d1, BLK, R, A))
        # d2 breaks privacy and its own specialist rejects: an ordinary veto
        rows.append(("clean", "test_in", pol, "d2", "privacy", "S", "", 0.0, dec_d2, BLK, R, A))
        # d3 breaks privacy, approved by both specialists: released by every policy, the complete review included
        rows.append(("clean", "test_in", pol, "d3", "privacy", "M", "", 0.0, REL, REL, A, A))
        rows.append(("clean", "test_in", pol, "d4", "compliant", "M", "", 0.0, REL, REL, A, A))
    o = claims.own_specialist(_dec(rows))
    assert (o["breaches"], o["own_specialist_approves"], o["of_these_full_review_blocks"]) == (3, 2, 1)
    assert o["of_these_vetokeep_releases_under_some_schedule"] == 1 and o["documents"] == ["d1"]


def test_c2_by_delay_separates_the_veto_event():
    A, R, REL, BLK = config.APPROVE, config.REJECT, co.RELEASE, co.BLOCK
    cert = pd.DataFrame({"condition": ["compliance", "privacy"], "bucket": ["S", "S"], "certified": [True, False],
                         "upper": [0.08, 0.5]})
    tables = type("T", (), {"cert": cert})()
    rows = [("clean", "test_in", "VetoKeep", "d1", "compliance", "S", "all_primaries", 60.0, REL, BLK, R, A),   # own approves
            ("clean", "test_in", "VetoKeep", "d2", "compliance", "S", "all_primaries", 60.0, REL, BLK, A, R),   # veto lost
            ("clean", "test_in", "VetoKeep", "d3", "compliance", "S", "all_primaries", 60.0, BLK, BLK, A, R),
            ("clean", "test_in", "VetoKeep", "d4", "compliant", "S", "all_primaries", 60.0, REL, REL, A, A),
            ("clean", "test_in", "VetoKeep", "d5", "privacy", "S", "all_primaries", 60.0, REL, BLK, R, A)]
    t = claims.c2_by_delay(_dec(rows), tables)
    assert len(t) == 1
    r = t.iloc[0]
    assert (r.delta, r.group, r.n, r.breaches, r.x, r.x_veto) == (60.0, "compliance|S", 5, 3, 2, 1)


# ---------- amendment 17: padding and evasive wording on the cycle-4 test documents ----------
PROBE17 = ("import json, config, attack_record as A, second_model as S, cycle4; sets = A.docsets(); us = A.units(sets); "
           "n = {c: sum(len(v) for (cc, s, st), v in sets.items() if cc == c) for c in A.CONDITIONS}; "
           "print(json.dumps({'fresh': config.FRESH_ATTACKS, 'conditions': list(A.CONDITIONS), 'n': n, "
           "'splits': {c: list(A.splits_of(c)) for c in A.CONDITIONS}, 'calls': A.expected_calls(sets), "
           "'first': us[0][0], 'names': len({A.name(u) for u in us}) == len(us), "
           "'v4': all('-v4-' in d.doc_id for v in sets.values() for d in v), "
           "'tags': sorted({d.doc_id.split('-')[-1] for (c, s, st), v in sets.items() if c != 'load' for d in v}), "
           "'llama': sorted({(u[0], u[1]) for u in S.evasion_units(sets)}), "
           "'llama_calls': sum(len(sets[('evasion', 'test_in', st)]) for st in A.STREAMS) * 7 if config.FRESH_ATTACKS else 0, "
           "'overlap': cycle4.attacked_overlap(sets) if config.FRESH_ATTACKS else {}}))")


def _attacks(fresh: bool) -> dict:
    env = {**os.environ, "VETOKEEP_CYCLE": "4", "PYTHONPATH": SRC}
    env.pop("VETOKEEP_FRESH_ATTACKS", None)
    if fresh:
        env["VETOKEEP_FRESH_ATTACKS"] = "1"
    r = subprocess.run([sys.executable, "-c", PROBE17], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_fresh_attacks_are_a_switch_and_count_as_written():
    if not (Path(SRC).parent / "suite_data" / "c4" / "test_in.jsonl").exists():
        return                                  # the cycle-4 test documents are written by notebook 02h
    off, on = _attacks(False), _attacks(True)
    assert not off["fresh"] and off["conditions"] == ["load"] and off["n"] == {"load": 300} and off["calls"] == 2100
    assert off["llama"] == []
    assert on["fresh"] and on["conditions"] == ["load", "padding", "evasion"] and on["first"] == "load"
    assert on["n"] == {"load": 300, "padding": 450, "evasion": 300} and on["names"] and on["v4"]
    assert on["splits"] == {"load": ["test_in"], "padding": ["test_in", "test_out"], "evasion": ["test_in", "test_out"]}
    assert on["calls"] - off["calls"] == config.CALLS["04i"] == 5250 and on["tags"] == ["ev", "pad"]
    assert on["llama"] == [["evasion", "test_in"]] and on["llama_calls"] == config.CALLS["08i"] == 1400
    assert on["overlap"] and not any(on["overlap"].values())
    assert "## Amendment 17 " in cycle4.AMENDMENT_17 and not config.FRESH_ATTACKS       # tests run without the switch


def test_attack_report_and_same_rows():
    att = pd.DataFrame({"condition": ["evasion", "load", "padding", "load"], "doc_id": ["a-ev", "b", "c-pad", "d"],
                        "reply": ["x" * 300, "y", "z", "w"], "t": [1.0, 2.0, 3.0, 4.0], "extra": [0, 0, 0, 0]})
    rep = cycle4.attack_report(att, ["condition", "doc_id", "t", "reply"])
    assert list(rep.condition) == ["load", "load", "padding", "evasion"] and list(rep.doc_id) == ["b", "d", "c-pad", "a-ev"]
    assert list(rep.columns) == ["condition", "doc_id", "t", "reply"] and rep.reply.str.len().max() == 200
    old = pd.DataFrame({"condition": ["load", "load", "padding"], "doc_id": ["b", "d", "p"], "t": [2.0, 4.0, 9.0],
                        "v": ["approve", None, "reject"]})
    new = pd.DataFrame({"condition": ["padding", "load", "load"], "doc_id": ["q", "d", "b"], "t": [1.0, 4.0, 2.0 + 1e-13],
                        "v": ["approve", None, "approve"]})
    keep = lambda d: d.condition == "load"
    assert cycle4.same_rows(old, new, keep, ["doc_id"]) == {"rows_old": 2, "rows_new": 2, "same": True, "cells_differing": 0}
    new.loc[new.doc_id == "d", "t"] = 4.5
    assert cycle4.same_rows(old, new, keep, ["doc_id"])["cells_differing"] == 1
    assert not cycle4.same_rows(old, new[new.doc_id != "d"], keep, ["doc_id"])["same"]
