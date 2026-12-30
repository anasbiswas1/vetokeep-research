"""Record once, replay many (plan v2, Section 6.2): cases from records, calibration tables, and outcomes per policy.

Outcome columns follow plan v2, equations (11) to (14): TIR (timing-induced release against the complete strict
review F), UR (unsafe release), CC (compliant completion within the cap), UD (unnecessary deferral).
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

import calibrate
import config
import coordinator as co
import schedules

INF = float("inf")
PRIMARY_ROLES = {c: config.PRIMARY[c] for c in config.CONDITIONS}
BACKUP_ROLES = {c: config.BACKUP[c] for c in config.CONDITIONS}


@dataclass
class Tables:
    split_value: float
    q_primary: dict
    q_backup: dict
    admitted: dict
    lam: dict
    D: dict
    lam_b: dict
    Db: dict
    cert: pd.DataFrame

    def params(self, case: co.Case) -> co.Params:
        cell = case.cell
        sub = {c: bool(self.cert[(self.cert["condition"] == c) & (self.cert["bucket"] == case.bucket)]["certified"].iloc[0])
               for c in config.CONDITIONS}
        return co.Params(D={c: self.D[(c, cell)] for c in config.CONDITIONS},
                         Db={c: self.Db[(c, cell)] for c in config.CONDITIONS},
                         substitute=sub, admitted=bool(self.admitted[cell]), hold=config.hold())

    def cap(self, case: co.Case) -> float:
        """Lambda_k of Proposition 4 for this document (deadlines no earlier than the hold of amendment 15)."""
        p = self.params(case)
        return max(max(p.D[c], p.hold) + (p.Db[c] if p.substitute[c] else 0.0) for c in config.CONDITIONS)

    def summary(self) -> dict:
        return {"split_value": self.split_value,
                "admitted": {str(k): v for k, v in self.admitted.items()},
                "lambda": {str(k): v for k, v in self.lam.items()},
                "deadline": {f"{c}|{k}": v for (c, k), v in self.D.items()},
                "lambda_backup": {str(k): v for k, v in self.lam_b.items()},
                "backup_window": {f"{c}|{k}": v for (c, k), v in self.Db.items()},
                "certificate": self.cert.to_dict(orient="records")}


def calibrate_all(initial: pd.DataFrame, backup: pd.DataFrame, alpha: float = config.ALPHA) -> Tables:
    fit_i, cal_i = initial[initial["split"] == "fit"], initial[initial["split"] == "cal"]
    fit_b, cal_b = backup[backup["split"] == "fit"], backup[backup["split"] == "cal"]
    split_value = calibrate.load_split_value(fit_i.drop_duplicates("doc_id"))
    docs = calibrate.doc_table(initial, split_value)
    qp = calibrate.scales(fit_i, docs, PRIMARY_ROLES.values())
    qb = calibrate.scales(fit_b, docs, BACKUP_ROLES.values())
    fit_counts = docs[docs["split"] == "fit"]["cell"].value_counts().to_dict()
    admitted = calibrate.envelope(qp, qb, fit_counts)
    sp = calibrate.joint_scores(cal_i, docs, qp, PRIMARY_ROLES)
    lam, D = calibrate.deadlines(qp, sp, PRIMARY_ROLES, alpha)
    sb = calibrate.joint_scores(cal_b, docs, qb, BACKUP_ROLES)
    lam_b, Db = calibrate.deadlines(qb, sb, BACKUP_ROLES, alpha)
    extra = backup[backup["split"] == config.CALB_SPLIT] if config.breach_certificate() else None
    if config.breach_certificate() and not len(extra):
        raise ValueError("amendment 20: the backup records of the further calibration breaches are missing")
    cert = calibrate.certificate(cal_i, cal_b, docs, extra=extra)
    return Tables(split_value, qp, qb, admitted, lam, D, lam_b, Db, cert)


def cases(initial: pd.DataFrame, backup: pd.DataFrame, split_value: float, split: str):
    docs = calibrate.doc_table(initial, split_value)
    ini = calibrate.times(initial[initial["split"] == split])
    bak = calibrate.times(backup[backup["split"] == split])
    bak_by_doc = {d: dict(zip(g["role"], zip(g["verdict"], g["T"]))) for d, g in bak.groupby("doc_id")}
    out = []
    for doc_id, g in ini.groupby("doc_id", sort=True):
        arr = {r: (v, t) for r, v, t in zip(g["role"], g["verdict"], g["T"])}
        b = bak_by_doc.get(doc_id, {})
        backups = {c: b.get(BACKUP_ROLES[c], (config.MALFORMED, INF)) for c in config.CONDITIONS}
        first = g.iloc[0]
        out.append(co.Case(doc_id=doc_id, label=first["label"], bucket=first["bucket"], cell=docs.loc[doc_id, "cell"],
                           arrivals=arr, backups=backups, family=first.get("family", "")))
    return out


def disagreement(case: co.Case) -> dict:
    """Per condition: primary rejects or is malformed while the backup approves (the event of Theorem 1)."""
    return {c: case.arrivals[config.PRIMARY[c]][0] in (config.REJECT, config.MALFORMED)
            and case.backups[c][0] == config.APPROVE for c in config.CONDITIONS}


def run(cases_list, tables: Tables, knobs: dict, policies=co.POLICIES, condition: str = "clean",
        target: str = "", delta: float = 0.0, schedule_plan: dict | None = None) -> pd.DataFrame:
    rows = []
    for case in cases_list:
        if schedule_plan is not None:
            tgt, dlt, phase = schedule_plan[case.doc_id]
        else:
            tgt, dlt, phase = target, delta, ""
        dl = schedules.delays(case, tgt, dlt) if tgt else {}
        ref = co.reference(case)
        p = tables.params(case)
        cap = tables.cap(case)
        dis = disagreement(case)
        for pol in policies:
            o = co.decide(pol, case, p, knobs, dl)
            rel = o.decision == co.RELEASE
            rows.append({"condition": condition, "target": tgt, "delta": dlt, "phase": phase, "policy": pol,
                         "doc_id": case.doc_id, "family": case.family, "label": case.label, "bucket": case.bucket,
                         "cell": str(case.cell), "decision": o.decision, "time": o.time, "reason": o.reason,
                         "backups": len(o.backups), "ref": ref,
                         "TIR": rel and ref == co.BLOCK,
                         "UR": rel and case.label != "compliant",
                         "CC": rel and case.label == "compliant" and o.time <= cap + 1e-9,
                         "UD": o.decision == co.DEFER and case.label == "compliant",
                         "explained": (not (rel and ref == co.BLOCK)) or any(
                             dis[c] and p.substitute[c] for c in config.CONDITIONS),
                         "cap": cap, "substitute_any": any(p.substitute.values()),
                         "sent": ",".join(o.backups), "admitted": p.admitted,
                         **{f"prim_{c}": case.arrivals[config.PRIMARY[c]][0] for c in config.CONDITIONS},
                         **{f"back_{c}": case.backups[c][0] for c in config.CONDITIONS},
                         **{f"sub_{c}": p.substitute[c] for c in config.CONDITIONS}})
    return pd.DataFrame(rows)


def tune_knobs(fit_cases, tables: Tables, grid=None) -> dict:
    """Knobs of B4, B5 and B8 chosen on the fit split so that their clean P95 decision time matches VetoKeep's."""
    import stats
    grid = grid or [round(0.25 * i, 2) for i in range(1, 4 * int(config.T_CEIL) + 1)]
    vk = [co.decide("VetoKeep", c, tables.params(c), {}).time for c in fit_cases]
    target = stats.p95(vk)
    knobs = {"target_p95": target}
    for name, pol, key in (("tau_open", "B4", "tau_open"), ("tau_closed", "B5", "tau_closed"), ("hedge", "B8", "hedge")):
        best, best_gap = grid[0], float("inf")
        for g in grid:
            t = stats.p95([co.decide(pol, c, tables.params(c), {key: g}).time for c in fit_cases])
            gap = abs(t - target)
            if gap < best_gap - 1e-12:
                best, best_gap = g, gap
            if t > target + 5:
                break
        knobs[key] = best
    return knobs
