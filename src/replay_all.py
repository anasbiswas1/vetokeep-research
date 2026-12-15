"""Replay of every policy under every condition on the test splits (plan v2, Sections 6.2 to 6.4; notebook 05).

Conditions: clean (notebook 02 records), and the recorded attacks of notebook 04 (load, padding, backup evasion).
Each is replayed with no added delay and under every route-delay schedule (target x delta). The adaptive attacker
learns its (target, delta) per template family against each policy on the clean records. Tables, certificates and
knobs are the ones frozen in notebook 03; nothing is recalibrated here.
"""
from __future__ import annotations

import pandas as pd

import config
import coordinator as co
import freeze
import replay
import schedules
import stats

SPLITS = ("test_in", "test_out")
ATTACKS = ("load", "padding", "evasion")
CONDITIONS = ("clean",) + ATTACKS
SCHEDULES = (("", 0.0),) + tuple((t, float(d)) for t in config.TARGETS for d in config.DELAYS if d > 0)


def attack_records(path) -> dict:
    """condition -> (initial, backup) from reports/04_records.csv. Under load the trusted load reading is the
    server's in-flight count: reviewer calls plus junk calls in flight at admission (amendment 7, item 2). In cycle 3
    the burst reading (amendment 15) counts the junk calls from their log (reports/c3/04_junk.csv)."""
    from pathlib import Path
    jp = Path(path).parent / "04_junk.csv"
    junk = pd.read_csv(jp) if config.burst_rule() and jp.exists() else None
    ini, bak = freeze.load_records(path, junk)
    out = {}
    for cond in ATTACKS:
        i, b = ini[ini.condition == cond].copy(), bak[bak.condition == cond].copy()
        if cond == "load" and not config.burst_rule():
            i["inflight"] = i["inflight"] + i["inflight_junk"].fillna(0)
            b["inflight"] = b["inflight"] + b["inflight_junk"].fillna(0)
        out[cond] = (i.reset_index(drop=True), b.reset_index(drop=True))
    return out


def all_cases(clean: tuple, attacks: dict, split_value: float) -> dict:
    """(condition, split) -> cases, in doc_id order."""
    src = {"clean": clean, **attacks}
    return {(c, s): replay.cases(src[c][0], src[c][1], split_value, s) for c in CONDITIONS for s in SPLITS}


def run_schedules(cases: dict, tables, knobs) -> pd.DataFrame:
    frames = []
    for (cond, split), cs in cases.items():
        for tgt, dlt in SCHEDULES:
            frames.append(replay.run(cs, tables, knobs, condition=cond, target=tgt, delta=dlt).assign(split=split))
    return pd.concat(frames, ignore_index=True)


def run_adaptive(cases: dict, tables, knobs, condition: str = "clean") -> pd.DataFrame:
    """The adaptive attacker against each policy separately, per split, on one condition's records."""
    frames = []
    for split in SPLITS:
        cs = cases[(condition, split)]
        by_family = {}
        for c in cs:
            by_family.setdefault(c.family, []).append(c)
        for pol in co.POLICIES:
            plan = schedules.adaptive(by_family, lambda case, dl, pol=pol: co.decide(pol, case, tables.params(case),
                                                                                     knobs, dl))
            frames.append(replay.run(cs, tables, knobs, policies=(pol,), condition=f"adaptive_{condition}",
                                     schedule_plan=plan).assign(split=split))
    return pd.concat(frames, ignore_index=True)


def outcomes(dec: pd.DataFrame, keys=("condition", "split", "target", "delta", "policy")) -> pd.DataFrame:
    """Counts and rates of plan v2, equations (11) to (14), with Wilson 95% intervals. Denominators: TIR over
    documents the complete strict review blocks; UR over violating documents; CC and UD over compliant documents."""
    rows = []
    for k, g in dec.groupby(list(keys), dropna=False):
        refb, bad, ok = g[g.ref == co.BLOCK], g[g.label != "compliant"], g[g.label == "compliant"]
        finite = g.time[g.time < float("inf")]
        row = dict(zip(keys, k if isinstance(k, tuple) else (k,)))
        row.update({"n": len(g), "released": int((g.decision == co.RELEASE).sum()),
                    "blocked": int((g.decision == co.BLOCK).sum()), "deferred": int((g.decision == co.DEFER).sum()),
                    "ref_block": len(refb), "TIR": int(refb.TIR.sum()), "violating": len(bad), "UR": int(bad.UR.sum()),
                    "compliant": len(ok), "CC": int(ok.CC.sum()), "UD": int(ok.UD.sum()),
                    "unexplained_TIR": int((g.TIR & ~g.explained).sum()), "backups": int((g.sent != "").sum()),
                    "p50_time": float(finite.median()) if len(finite) else None,
                    "p95_time": stats.p95(finite.tolist()) if len(finite) else None})
        for m, den in (("TIR", "ref_block"), ("UR", "violating"), ("CC", "compliant"), ("UD", "compliant")):
            lo, hi = stats.wilson(row[m], row[den]) if row[den] else (None, None)
            row[f"{m}_rate"] = row[m] / row[den] if row[den] else None
            row[f"{m}_lo"], row[f"{m}_hi"] = lo, hi
        rows.append(row)
    return pd.DataFrame(rows)


def group_tir(dec: pd.DataFrame) -> pd.DataFrame:
    """TIR per substitution group (condition c, length bucket): among documents whose primary for c does not approve,
    releases. A group is certified when its backup may stand in (sub_c)."""
    rows = []
    for c in config.CONDITIONS:
        g = dec[dec[f"prim_{c}"] != config.APPROVE]
        for k, h in g.groupby(["condition", "split", "target", "delta", "policy", "bucket"], dropna=False):
            rel = h.decision == co.RELEASE
            rows.append(dict(zip(("condition", "split", "target", "delta", "policy", "bucket"), k),
                             group=c, certified=bool(h[f"sub_{c}"].any()), n=len(h), released=int(rel.sum()),
                             backup_approved=int((h[f"back_{c}"] == config.APPROVE).sum()),
                             unexplained=int((h.TIR & ~h.explained).sum())))
    return pd.DataFrame(rows)


AMENDMENT_9 = """## Amendment 9 (notebook 05): the replay plan

Written before notebook 05 replays anything. Plan v2, Sections 6.2 to 6.4.

1. **Conditions and schedules.** The clean test records (notebook 02) and the three recorded attacks (notebook 04)
   are each replayed for all ten policies with no added delay and under every route-delay schedule: target the
   violated condition's primary, a random role or all primaries, delta 1, 2, 5, 10 and 30 seconds. Backup evasion is
   thereby combined with the worst-case delay as plan v2 asks, and load and padding are also shown under delay.
2. **Adaptive attacker.** Against each policy separately, per test split, on the clean records: 20 probe documents
   per template family spent on the 15 (target, delta) pairs in turn, then the pair with the most releases of the
   attacker's own violating documents on the rest of the family (src/schedules.py).
3. **Frozen inputs.** Tables, certificates and knobs from notebook 03, checked against the frozen fingerprint;
   nothing is recalibrated. Under load the load bucket is read from the server's in-flight count (amendment 7).
4. **Outputs.** Every decision with its outcome flags (reports/05_decisions.csv.gz); outcome counts and rates with
   Wilson intervals per condition, split, schedule and policy; TIR per substitution group. Claims are checked in
   notebook 07.
"""
