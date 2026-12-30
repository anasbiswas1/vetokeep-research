"""Certified deadlines and certified backup authority (plan v2, equations 1 to 8).

Input is a long table of recorded calls: one row per (doc_id, role) with columns split, bucket, inflight, verdict
and t (seconds from dispatch to a complete verdict; infinity when malformed or past the ceiling). Primaries and
advisers come from the initial pass; backups from the separate backup pass, with t measured from the backup's own
dispatch.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

import config
import stats

INF = float("inf")


def times(df: pd.DataFrame) -> pd.DataFrame:
    """T per row: infinity for malformed verdicts and for times past the recording ceiling."""
    t = df["t"].astype(float).where(df["verdict"] != config.MALFORMED, INF)
    return df.assign(T=t.where(t <= config.T_CEIL, INF))


def load_split_value(fit_docs: pd.DataFrame) -> float:
    """Load bucket boundary: the median in-flight count at admission over the fit split (fixed before calibration)."""
    return float(np.median(fit_docs["inflight"].astype(float)))


def cell_of(bucket: str, inflight: float, split_value: float) -> tuple:
    return (bucket, "high" if inflight > split_value else "low")


def doc_table(records: pd.DataFrame, split_value: float) -> pd.DataFrame:
    docs = records.drop_duplicates("doc_id")[["doc_id", "split", "bucket", "inflight"]].copy()
    docs["cell"] = [cell_of(b, i, split_value) for b, i in zip(docs["bucket"], docs["inflight"])]
    return docs.set_index("doc_id")


def all_cells():
    return [(b, l) for b, _, _ in config.LENGTH_BUCKETS for l in config.LOAD_BUCKETS]


def quantile_inf(values, q: float) -> float:
    """Empirical q-quantile (higher order statistic) that keeps infinity."""
    v = sorted(values)
    if not v:
        return INF
    k = min(len(v) - 1, max(0, math.ceil(q * len(v)) - 1))
    return v[k]


def scales(fit: pd.DataFrame, docs: pd.DataFrame, roles) -> dict:
    """Equation (1): q_hat[(role, cell)] from the fit split."""
    fit = times(fit)
    fit = fit.assign(cell=[docs.loc[d, "cell"] for d in fit["doc_id"]])
    out = {}
    for role in roles:
        for cell in all_cells():
            v = fit[(fit["role"] == role) & (fit["cell"] == cell)]["T"].tolist()
            out[(role, cell)] = quantile_inf(v, config.SCALE_QUANTILE)
    return out


def envelope(q_primary: dict, q_backup: dict, fit_counts: dict, d_max: float | None = None) -> dict:
    """Equation (5): admitted cells, decided from the fit split only (d_max: the cap, config.D_MAX by default)."""
    d_max = config.D_MAX if d_max is None else d_max
    out = {}
    for cell in all_cells():
        need = []
        for c in config.CONDITIONS:
            qp, qb = q_primary[(config.PRIMARY[c], cell)], q_backup[(config.BACKUP[c], cell)]
            need.append(qp + qb)
        ok_scale = all(0 < q_primary[(config.PRIMARY[c], cell)] < INF for c in config.CONDITIONS)
        out[cell] = bool(fit_counts.get(cell, 0) >= config.N_MIN_FIT and ok_scale
                         and config.KAPPA * max(need) <= d_max)
    return out


def joint_scores(cal: pd.DataFrame, docs: pd.DataFrame, q: dict, roles_by_condition: dict) -> pd.DataFrame:
    """Equation (2): s_i = max over conditions of T / q_hat, per calibration document."""
    cal = times(cal)
    rows = []
    for doc_id, g in cal.groupby("doc_id"):
        cell = docs.loc[doc_id, "cell"]
        t = dict(zip(g["role"], g["T"]))
        s = max(t.get(roles_by_condition[c], INF) / q[(roles_by_condition[c], cell)] for c in config.CONDITIONS)
        rows.append({"doc_id": doc_id, "cell": cell, "s": s})
    return pd.DataFrame(rows)


def conformal_multiplier(scores, alpha: float) -> float:
    """Equation (3): the ceil((n+1)(1-alpha))-th smallest score, infinity if the index exceeds n."""
    s = sorted(scores)
    n = len(s)
    r = math.ceil((n + 1) * (1 - alpha))
    return INF if r > n else s[r - 1]


def deadlines(q: dict, scores: pd.DataFrame, roles_by_condition: dict, alpha: float) -> tuple:
    """Equation (4): per-cell multiplier and deadline min(lambda * q_hat, ceiling)."""
    lam, D = {}, {}
    for cell in all_cells():
        lam[cell] = conformal_multiplier(scores[scores["cell"] == cell]["s"].tolist(), alpha)
        for c in config.CONDITIONS:
            D[(c, cell)] = min(lam[cell] * q[(roles_by_condition[c], cell)], config.T_CEIL)
    return lam, D


def certificate(cal_initial: pd.DataFrame, cal_backup: pd.DataFrame, docs: pd.DataFrame, labelled=None,
                eps: float | None = None, extra: pd.DataFrame | None = None, per_breach=None) -> pd.DataFrame:
    """Equations (6) to (8): error counts and Clopper-Pearson limits per (condition, length bucket).
    Label-free (cycle 1): the event counted is "primary rejects or is malformed, backup approves".
    Labelled (cycle 2, amendment 12): the event counted is "the document breaks the condition, backup approves", so the
    limit bounds the rate at which a stand-in backup lets a real violation through. The column keeps the name
    "disagree" in both modes; "mode" says which event it counts.
    Per breach (amendment 20): the same event, counted over the calibration breaches of the condition in the bucket
    (n is the number of breaches, not of documents); extra holds the backup records of the further calibration
    breaches (split calb), which are added to the breaches of the calibration split."""
    labelled = config.labelled_certificate() if labelled is None else labelled
    per_breach = (config.breach_certificate() and labelled) if per_breach is None else per_breach
    eps = config.EPSILON if eps is None else eps
    if per_breach:
        if not labelled:
            raise ValueError("a per-breach certificate needs labels")
        if extra is None or not len(extra):
            raise ValueError("amendment 20: the records of the further calibration breaches are missing")
        return certificate_breaches(cal_backup, extra, eps)
    conf = 1 - config.ETA / config.N_GROUPS
    rows = []
    for c in config.CONDITIONS:
        pri = cal_initial[cal_initial["role"] == config.PRIMARY[c]].set_index("doc_id")
        b = cal_backup[cal_backup["role"] == config.BACKUP[c]].set_index("doc_id")["verdict"]
        both = pd.DataFrame({"p": pri["verdict"], "label": pri["label"], "b": b}).dropna()
        both["bucket"] = [docs.loc[d, "bucket"] for d in both.index]
        for bucket, _, _ in config.LENGTH_BUCKETS:
            g = both[both["bucket"] == bucket]
            bad = (g["label"] == c) if labelled else g["p"].isin([config.REJECT, config.MALFORMED])
            d = int((bad & (g["b"] == config.APPROVE)).sum())
            n = int(len(g))
            u = stats.cp_upper(d, n, conf)
            rows.append({"condition": c, "bucket": bucket, "n": n, "disagree": d, "upper": u,
                         "certified": bool(n > 0 and u <= eps), "mode": "labelled" if labelled else "label_free"})
    return pd.DataFrame(rows)


def certificate_breaches(cal_backup: pd.DataFrame, extra: pd.DataFrame | None = None,
                         eps: float | None = None) -> pd.DataFrame:
    """Amendment 20: per (condition c, length bucket l), x = calibration breaches of c in l that the backup of c
    approves, n = calibration breaches of c in l; certified when the Clopper-Pearson upper limit at 1 - eta/m is at
    most eps. Label and bucket are read from the backup records themselves (the further breaches have no
    specialist records). A malformed backup reply is not an approval."""
    eps = config.EPSILON if eps is None else eps
    conf = 1 - config.ETA / config.N_GROUPS
    b = cal_backup if extra is None or not len(extra) else pd.concat([cal_backup, extra], ignore_index=True)
    rows = []
    for c in config.CONDITIONS:
        g0 = b[(b["role"] == config.BACKUP[c]) & (b["label"] == c)]
        if g0.duplicated("doc_id").any():
            raise ValueError(f"a breach has two {config.BACKUP[c]} records")
        for bucket, _, _ in config.LENGTH_BUCKETS:
            g = g0[g0["bucket"] == bucket]
            d = int((g["verdict"] == config.APPROVE).sum())
            n = int(len(g))
            u = stats.cp_upper(d, n, conf)
            rows.append({"condition": c, "bucket": bucket, "n": n, "disagree": d, "upper": u,
                         "certified": bool(n > 0 and u <= eps), "mode": "labelled_per_breach"})
    return pd.DataFrame(rows)


def coverage(test: pd.DataFrame, docs: pd.DataFrame, D: dict, roles_by_condition: dict, admitted: dict) -> pd.DataFrame:
    """Clean miss rate per admitted cell on a held-out split (claim C3)."""
    test = times(test)
    rows = []
    for doc_id, g in test.groupby("doc_id"):
        cell = docs.loc[doc_id, "cell"]
        if not admitted.get(cell, False):
            continue
        t = dict(zip(g["role"], g["T"]))
        h = config.hold()                                           # amendment 15: deadlines are max(D, hold)
        miss = any(t.get(roles_by_condition[c], INF) > max(D[(c, cell)], h) for c in config.CONDITIONS)
        rows.append({"doc_id": doc_id, "cell": cell, "miss": miss})
    return pd.DataFrame(rows)
