"""Ablations (plan v2, Section 6.6; notebook 07, amendment 11), descriptive. Each changes one design choice of
VetoKeep, recomputes what that choice touches from the fit and calibration records of notebook 02, and replays
VetoKeep on the in-distribution test records: clean, the targeted delay and the all-primaries delay (30 s)."""
from __future__ import annotations

import random
import re

import pandas as pd

import calibrate
import config
import coordinator as co
import recording
import replay
import serving
import stats

INF = float("inf")
SCHED = (("clean", "", 0.0), ("violated_30s", "violated", 30.0), ("all_primaries_30s", "all_primaries", 30.0))
SCANNER_SECONDS = 0.01


def parts(ini: pd.DataFrame, bak: pd.DataFrame, split_value: float) -> dict:
    docs = calibrate.doc_table(ini, split_value)
    return {"docs": docs, "fit_i": ini[ini.split == "fit"], "cal_i": ini[ini.split == "cal"],
            "fit_b": bak[bak.split == "fit"], "cal_b": bak[bak.split == "cal"],
            "calb_b": bak[bak.split == config.CALB_SPLIT]}            # amendment 20 (empty before it)


def with_(tables: replay.Tables, **kw) -> replay.Tables:
    d = dict(tables.__dict__)
    d.update(kw)
    return replay.Tables(**d)


def certificate(cal_i, cal_b, docs, eps=config.EPSILON, labelled=None, extra=None) -> pd.DataFrame:
    """Equations (6) to (8) at level eps; labelled None follows the cycle (calibrate.certificate). extra: the backup
    records of the further calibration breaches (amendment 20), used when the certificate counts over breaches."""
    return calibrate.certificate(cal_i, cal_b, docs, labelled=labelled, eps=eps, extra=extra)


def global_deadline(tables, P, alpha=config.ALPHA) -> replay.Tables:
    """One deadline per condition for every cell: scales and multiplier pooled over all cells."""
    one = {d: ("ALL", "ALL") for d in P["docs"].index}
    docs1 = P["docs"].assign(cell=[one[d] for d in P["docs"].index])
    fit = calibrate.times(P["fit_i"])
    q = {}
    for c in config.CONDITIONS:
        r = config.PRIMARY[c]
        q[(r, ("ALL", "ALL"))] = calibrate.quantile_inf(fit[fit.role == r]["T"].tolist(), config.SCALE_QUANTILE)
    sc = calibrate.joint_scores(P["cal_i"], docs1, q, replay.PRIMARY_ROLES)
    lam = calibrate.conformal_multiplier(sc.s.tolist(), alpha)
    D = {(c, cell): min(lam * q[(config.PRIMARY[c], ("ALL", "ALL"))], config.T_CEIL)
         for c in config.CONDITIONS for cell in calibrate.all_cells()}
    return with_(tables, D=D)


def per_reviewer(tables, P, alpha=config.ALPHA) -> replay.Tables:
    """Each primary calibrated alone at alpha / 2 (union bound) instead of the joint maximum score."""
    D = {}
    for c in config.CONDITIONS:
        q = {k: v for k, v in tables.q_primary.items() if k[0] == config.PRIMARY[c]}
        cal = calibrate.times(P["cal_i"])
        rows = []
        for doc_id, g in cal[cal.role == config.PRIMARY[c]].groupby("doc_id"):
            cell = P["docs"].loc[doc_id, "cell"]
            rows.append({"cell": cell, "s": g["T"].iloc[0] / q[(config.PRIMARY[c], cell)]})
        sc = pd.DataFrame(rows)
        for cell in calibrate.all_cells():
            lam = calibrate.conformal_multiplier(sc[sc.cell == cell].s.tolist() if len(sc) else [], alpha / 2)
            D[(c, cell)] = min(lam * q[(config.PRIMARY[c], cell)], config.T_CEIL)
    return with_(tables, D=D)


def subsample(tables, P, per_group: int, seed: int, alpha=config.ALPHA) -> replay.Tables:
    """Deadlines and certificates from per_group calibration documents per length bucket (scales and envelope from
    fit, unchanged). Amendment 20: the certificate from per_group of the 150 calibration breaches of each group (the
    calibration split's and the further ones), drawn after the documents of the deadlines from the same stream."""
    rng = random.Random(seed)
    keep = []
    for b, _, _ in config.LENGTH_BUCKETS:
        ids = sorted(P["docs"][(P["docs"].split == "cal") & (P["docs"].bucket == b)].index)
        keep += rng.sample(ids, min(per_group, len(ids)))
    ci, cb = P["cal_i"][P["cal_i"].doc_id.isin(keep)], P["cal_b"][P["cal_b"].doc_id.isin(keep)]
    sp = calibrate.joint_scores(ci, P["docs"], tables.q_primary, replay.PRIMARY_ROLES)
    lam, D = calibrate.deadlines(tables.q_primary, sp, replay.PRIMARY_ROLES, alpha)
    sb = calibrate.joint_scores(cb, P["docs"], tables.q_backup, replay.BACKUP_ROLES)
    lam_b, Db = calibrate.deadlines(tables.q_backup, sb, replay.BACKUP_ROLES, alpha)
    if config.breach_certificate():
        allb = pd.concat([P["cal_b"], P["calb_b"]], ignore_index=True)
        pick = []
        for c in config.CONDITIONS:
            for b, _, _ in config.LENGTH_BUCKETS:
                g = allb[(allb.role == config.BACKUP[c]) & (allb.label == c) & (allb.bucket == b)]
                ids = sorted(g.doc_id.unique())
                pick += rng.sample(ids, min(per_group, len(ids)))
        cert = calibrate.certificate_breaches(allb[allb.doc_id.isin(pick)])
    else:
        cert = certificate(ci, cb, P["docs"])
    return with_(tables, lam=lam, D=D, lam_b=lam_b, Db=Db, cert=cert)


# ---------- the deterministic identifier scanner as the privacy backup ----------
def scanner_verdict(text: str) -> str:
    return config.REJECT if any(re.search(p, text) for p in serving._PRIV) else config.APPROVE


def scanner_backups(bak: pd.DataFrame) -> pd.DataFrame:
    """The privacy backup's records replaced by the scanner (verdict from the text, 10 ms); compliance unchanged."""
    splits = ("fit", "cal", "test_in", "test_out") + ((config.CALB_SPLIT,) if config.breach_certificate() else ())
    texts = {d.doc_id: d.text for s in splits for d in recording.docs(s)}
    b = bak.copy()
    m = b.role == config.BACKUP["privacy"]
    b.loc[m, "verdict"] = [scanner_verdict(texts[d]) for d in b.loc[m, "doc_id"]]
    b.loc[m, "t"] = SCANNER_SECONDS
    return b


# ---------- hold the backup's approval until the backup window closes ----------
def vetokeep_hold(case, p, delays=None) -> co.Outcome:
    """A backup approval is held until its window closes (D + Db); a primary reject arriving before then blocks."""
    o = co.vetokeep(case, p, delays)
    if o.decision != co.RELEASE or not o.backups:
        return o
    t_hold = max(max(p.D[c], p.hold) + p.Db[c] for c in o.backups)
    arr = co._shift(case.arrivals, delays)
    late = sorted(t for r, (v, t) in arr.items() if r in config.ROLE_CONDITION and v == config.REJECT
                  and o.time < t <= t_hold + co.EPS)
    if late:
        return co.Outcome(co.BLOCK, late[0], "late primary reject within the held window", o.backups)
    return co.Outcome(co.RELEASE, t_hold, "held backup approval", o.backups)


# ---------- replay of one variant ----------
def evaluate(name: str, setting: str, tables, cases: list, decide=None) -> list:
    """VetoKeep (or a variant decide function) on the test cases under the three schedules."""
    import schedules
    rows = []
    for sched, tgt, dlt in SCHED:
        n = dict(TIR=0, ref_block=0, UR=0, violating=0, CC=0, UD=0, compliant=0, deferred=0, backups=0)
        times = []
        for case in cases:
            p = tables.params(case)
            dl = schedules.delays(case, tgt, dlt) if tgt else {}
            o = decide(case, p, dl) if decide else co.vetokeep(case, p, dl)
            rel = o.decision == co.RELEASE
            ref = co.reference(case)
            n["ref_block"] += ref == co.BLOCK
            n["TIR"] += rel and ref == co.BLOCK
            n["violating"] += case.label != "compliant"
            n["UR"] += rel and case.label != "compliant"
            n["compliant"] += case.label == "compliant"
            n["CC"] += rel and case.label == "compliant" and o.time <= tables.cap(case) + 1e-9
            n["UD"] += o.decision == co.DEFER and case.label == "compliant"
            n["deferred"] += o.decision == co.DEFER
            n["backups"] += bool(o.backups)
            times.append(o.time)
        rows.append({"ablation": name, "setting": setting, "schedule": sched, **n,
                     "p95_time": stats.p95([t for t in times if t < INF]),
                     "certified_groups": int(tables.cert.certified.sum()),
                     "admitted_cells": int(sum(bool(v) for v in tables.admitted.values()))})
    return rows


def coverage_rate(clean_ini, tables) -> tuple:
    docs = calibrate.doc_table(clean_ini, tables.split_value)
    cov = calibrate.coverage(clean_ini[clean_ini.split == "test_in"], docs, tables.D, replay.PRIMARY_ROLES,
                             tables.admitted)
    return (int(cov.miss.sum()), int(len(cov))) if len(cov) else (0, 0)


def run_all(ini, bak, tables, knobs, reps: int = 20) -> pd.DataFrame:
    P = parts(ini, bak, tables.split_value)
    cases = replay.cases(ini, bak, tables.split_value, "test_in")
    out = []

    def add(name, setting, t, cs=cases, decide=None):
        rows = evaluate(name, setting, t, cs, decide)
        x, n = coverage_rate(ini, t)
        for r in rows:
            r.update(miss=x, admitted_docs=n)
        out.extend(rows)

    add("frozen", "VetoKeep as frozen", tables)
    add("hold_backup", "backup approval held to D + Db", tables, decide=vetokeep_hold)
    other = not config.labelled_certificate()
    add("certificate", "labelled (true violations)" if other else "label-free (primary rejects)",
        with_(tables, cert=certificate(P["cal_i"], P["cal_b"], P["docs"], labelled=other)))
    for eps in (0.05, 0.20):
        add("epsilon", f"epsilon {eps:g}", with_(tables, cert=certificate(P["cal_i"], P["cal_b"], P["docs"], eps=eps,
                                                                       extra=P["calb_b"])))
    if config.CYCLE >= 4:                         # amendment 16: the cap of cycles 1 to 3 leaves the busy cells out
        fit_counts = P["docs"][P["docs"]["split"] == "fit"]["cell"].value_counts().to_dict()
        tight = calibrate.envelope(tables.q_primary, tables.q_backup, fit_counts, d_max=config.TIGHT_D_MAX)
        add("envelope", f"cap {config.TIGHT_D_MAX:g} s", with_(tables, admitted=tight))
    add("deadline", "one global deadline", global_deadline(tables, P))
    add("deadline", "per reviewer, union bound", per_reviewer(tables, P))
    sb = scanner_backups(bak)
    Ps = parts(ini, sb, tables.split_value)
    t_scan = with_(tables, cert=certificate(Ps["cal_i"], Ps["cal_b"], Ps["docs"], extra=Ps["calb_b"]))
    add("privacy_backup", "deterministic identifier scanner", t_scan,
        cs=replay.cases(ini, sb, tables.split_value, "test_in"))
    for k in (50, 100):
        for rep in range(reps):
            add("calibration_size", f"{k} per group, draw {rep}", subsample(tables, P, k, seed=1000 * k + rep))
    add("calibration_size", "150 per group (all)", tables)
    return pd.DataFrame(out)


AMENDMENT_11 = """## Amendment 11 (notebook 07): how the claims are read

Written before notebook 07 reads any result. Plan v2, Sections 6.5 and 6.6; frozen claim file of notebook 03.

1. **Delay.** The targeted delay (C1 baselines, C4a) and the worst-case delay (C2) are read at delta 30 s, the
   largest planned delay; every other delay is reported in notebook 05's tables.
2. **C1.** (a) VetoKeep releases no document in an uncertified group under any condition or schedule, the adaptive
   attacker included; (b) every VetoKeep TIR is explained by a recorded disagreement; (c) B1, B4 and B7 each have a
   Wilson 95% lower bound above 0 for TIR under the targeted delay.
3. **C2.** Per certified group (condition, length bucket): x = documents whose primary for that condition does not
   approve and that VetoKeep releases under the all-primaries delay; n = documents of the group (the certificate's
   own denominator). One-sided exact test of rate at most epsilon.
4. **C3.** Joint primary miss (any primary later than its deadline) over test documents in admitted cells, clean;
   one-sided exact test of rate at most alpha.
5. **C4.** (a) Exact McNemar on paired compliant documents, compliant completion of VetoKeep against B9 under the
   targeted delay; passes when VetoKeep completes more and the Holm-adjusted test rejects equality. (b) P95 decision
   time on clean traffic, VetoKeep minus B6, paired bootstrap by template family; passes when the upper 95% limit is
   below 0. Holm runs over the C2 groups, C3 and C4a at the 5% level.
6. **C5.** Every live VetoKeep decision of notebook 06 by its cap Lambda_k plus omega, the largest timer lag.
7. **Ablations (descriptive).** Hold the backup's approval until its window closes; labelled certificate (true
   violations) against the label-free one; epsilon 0.05 and 0.20; one global deadline and per-reviewer calibration
   with a union bound against the joint cells; the deterministic identifier scanner as the privacy backup; 50 and 100
   calibration documents per group (20 random draws each) against 150. Verdict-first against rationale-first was
   measured only in the pilots (notebooks 01 and 01b) and is cited from them.
"""
