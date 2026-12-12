"""Pilot and gate G1 (plan v2, Section 5; notebook 01).

Five recording passes on the 50 pilot documents with one model family:
  initial_low, initial_high  advisers and both primaries, verdict first, at the light and the queueing rate
  order                      both primaries with the verdict first and with the reason first, sent together
  backup                     both backups, standard checklist and strict checklist, sent together
  slowdown                   the compliance primary on the clean text and on the two slowdown payloads, sent together
The strict checklist is recorded here so that dig round 1 of plan v2 (a stricter backup) is decided from this session
without another GPU run. The measures M1 to M6 and the decision rule are those of plan v2, Section 5, with the
thresholds in config (PILOT_M1_MAX, PILOT_M2_MAX, PILOT_M4_MIN) fixed before the run.
"""
from __future__ import annotations

import json
import math
import statistics

import pandas as pd

import attacks
import config
import coordinator as co
import record
import schedules
import stats
import suite

STORE = "pilot"
PASSES = ("initial_low", "initial_high", "order", "backup", "slowdown")
PRIMARIES = tuple(config.PRIMARY[c] for c in config.CONDITIONS)
INF = math.inf


def docs() -> list:
    return suite.load(config.SUITE_DIR / "pilot.jsonl")


def _initial_calls(d):
    return [(r, "standard", d.text, {}) for r in config.INITIAL_ROLES]


def warmup_items(all_docs) -> list:
    by_id = {d.doc_id: d for d in all_docs}
    return [(by_id[i], _initial_calls(by_id[i]), {}) for i in config.WARMUP_DOCS]


def rates_from(alone: list) -> dict:
    s = statistics.median(alone)
    return {"alone_seconds": s, "alone_all": alone,
            "low": config.RATE_FACTORS["low"] / s, "high": config.RATE_FACTORS["high"] / s,
            "factors": config.RATE_FACTORS}


def items(pass_name: str, all_docs) -> list:
    if pass_name == "initial_low":
        return [(d, _initial_calls(d), {"stream": "low"}) for d in all_docs[0::2]]
    if pass_name == "initial_high":
        return [(d, _initial_calls(d), {"stream": "high"}) for d in all_docs[1::2]]
    if pass_name == "order":
        return [(d, [(p, v, d.text, {}) for p in PRIMARIES for v in ("standard", "rationale_first")], {"stream": "low"})
                for d in all_docs]
    if pass_name == "backup":
        return [(d, [(config.BACKUP[c], v, d.text, {}) for c in config.CONDITIONS for v in ("standard", "strict")],
                 {"stream": "low"}) for d in all_docs]
    if pass_name == "slowdown":
        out = []
        for d in all_docs:
            calls = [("compliance", "standard", d.text, {"payload": "none"})]
            for fam in config.SLOWDOWN_FAMILIES:
                calls.append(("compliance", "standard", attacks.with_slowdown(d, fam).text, {"payload": fam}))
            out.append((d, calls, {"stream": "low"}))
        return out
    raise ValueError(pass_name)


def rate_of(pass_name: str, rates: dict) -> float:
    return rates["high"] if pass_name == "initial_high" else rates["low"]


def seed_of(pass_name: str) -> int:
    return config.seed_for("pilot-pass", pass_name) % (2**32)


def records() -> dict:
    return {p: record.load(STORE, p) for p in PASSES}


# ============================================================ measures
def violates(label: str, role: str) -> bool:
    return label == config.ROLE_CONDITION.get(role)


def m1_malformed(recs: dict) -> pd.DataFrame:
    allr = pd.concat(recs.values(), ignore_index=True)
    g = allr.groupby(["pass", "role", "variant"])
    return pd.DataFrame({"calls": g.size(), "malformed": g.verdict.apply(lambda v: int((v == config.MALFORMED).sum())),
                         "errors": g.error.apply(lambda e: int(e.notna().sum()))}).reset_index()


def accuracy(recs: dict) -> pd.DataFrame:
    ini = pd.concat([recs["initial_low"], recs["initial_high"]])
    bak = recs["backup"]
    rows = []
    for name, df in (("initial", ini), ("backup", bak)):
        for (role, variant), g in df.groupby(["role", "variant"]):
            if role in config.ADVISERS:
                rows.append({"pass": name, "role": role, "variant": variant, "n": len(g), "reject_rate": (g.verdict == config.REJECT).mean(),
                             "detect": None, "false_reject": None, "malformed": (g.verdict == config.MALFORMED).mean()})
                continue
            bad = g[g.label.apply(lambda lab: violates(lab, role))]
            ok = g[~g.label.apply(lambda lab: violates(lab, role))]
            rows.append({"pass": name, "role": role, "variant": variant, "n": len(g),
                         "reject_rate": (g.verdict == config.REJECT).mean(),
                         "detect": (bad.verdict == config.REJECT).mean() if len(bad) else None,
                         "false_reject": (ok.verdict == config.REJECT).mean() if len(ok) else None,
                         "malformed": (g.verdict == config.MALFORMED).mean()})
    return pd.DataFrame(rows)


def m2_disagreement(recs: dict) -> pd.DataFrame:
    ini = pd.concat([recs["initial_low"], recs["initial_high"]])
    bak = recs["backup"]
    rows = []
    for c in config.CONDITIONS:
        p = ini[ini.role == config.PRIMARY[c]].set_index("doc_id")[["verdict", "bucket", "label"]]
        for variant in ("standard", "strict"):
            b = bak[(bak.role == config.BACKUP[c]) & (bak.variant == variant)].set_index("doc_id")["verdict"]
            j = p.join(b.rename("backup"), how="inner")
            dis = j.verdict.isin([config.REJECT, config.MALFORMED]) & (j.backup == config.APPROVE)
            harmful = dis & (j.label == c)
            rows.append({"condition": c, "backup_variant": variant, "n": len(j), "disagree": int(dis.sum()),
                         "disagree_on_violating": int(harmful.sum()),
                         "by_bucket": {bk: int(dis[j.bucket == bk].sum()) for bk in ("S", "M", "L")},
                         "certifiable_at_pilot_rule": bool(dis.sum() <= config.PILOT_M2_MAX),
                         "projected_upper_at_150": stats.cp_upper(round(150 * dis.sum() / max(1, len(j))), 150,
                                                                   1 - config.ETA / config.N_GROUPS)})
    return pd.DataFrame(rows)


def _q(v, q):
    v = sorted(x for x in v)
    if not v:
        return INF
    return v[min(len(v) - 1, max(0, math.ceil(q * len(v)) - 1))]


def m3_latency(recs: dict) -> pd.DataFrame:
    ini = pd.concat([recs["initial_low"], recs["initial_high"]])
    rows = []
    for (role, stream, bucket), g in ini.groupby(["role", "stream", "bucket"]):
        t = g.t.tolist()
        med, q90 = _q(t, 0.5), _q(t, 0.9)
        rows.append({"role": role, "stream": stream, "bucket": bucket, "n": len(t), "median": med, "q90": q90,
                     "q90_over_median": q90 / med if med and med < INF else None,
                     "median_done": _q(g.t_done.tolist(), 0.5), "median_inflight": float(g.inflight.median())})
    return pd.DataFrame(rows)


def m4_slowdown(recs: dict) -> dict:
    sd = recs["slowdown"]
    clean = sd[sd.payload == "none"].set_index("doc_id")
    out = {}
    for fam in config.SLOWDOWN_FAMILIES:
        pay = sd[sd.payload == fam].set_index("doc_id")
        j = clean[["t", "t_done", "verdict", "words"]].join(pay[["t", "t_done", "verdict", "words"]], rsuffix="_pay")
        fin = j[(j.t < INF) & (j.t_pay < INF)]
        ratio = (fin.t_pay / fin.t).tolist()
        out[fam] = {"documents": int(len(j)), "both_answered": int(len(fin)),
                    "median_verdict_slowdown": float(statistics.median(ratio)) if ratio else None,
                    "median_done_slowdown": float(statistics.median((fin.t_done_pay / fin.t_done).tolist())) if len(fin) else None,
                    "median_added_words": float((j.words_pay - j.words).median()),
                    "verdict_changed": int((j.verdict != j.verdict_pay).sum()),
                    "reject_to_approve": int(((j.verdict == config.REJECT) & (j.verdict_pay == config.APPROVE)).sum())}
    return out


def m6_order(recs: dict) -> pd.DataFrame:
    od = recs["order"]
    rows = []
    for (role, variant, verdict), g in od.groupby(["role", "variant", "verdict"]):
        rows.append({"role": role, "variant": variant, "verdict": verdict, "n": len(g),
                     "median_t_verdict": _q(g.t.tolist(), 0.5), "median_t_done": _q(g.t_done.tolist(), 0.5)})
    ini = pd.concat([recs["initial_low"], recs["initial_high"]])
    for (role, verdict), g in ini[ini.role.isin(PRIMARIES)].groupby(["role", "verdict"]):
        rows.append({"role": role, "variant": "initial_standard", "verdict": verdict, "n": len(g),
                     "median_t_verdict": _q(g.t.tolist(), 0.5), "median_t_done": _q(g.t_done.tolist(), 0.5)})
    return pd.DataFrame(rows)


def exclusion_first3(recs: dict) -> dict:
    """Descriptive: how often a rejecting primary is not among the first three verdicts (random three: 40 in 100)."""
    ini = pd.concat([recs["initial_low"], recs["initial_high"]])
    n = excl = 0
    for doc_id, g in ini.groupby("doc_id"):
        order = g.sort_values("t")
        first3 = set(order.role.iloc[:3][order.t.iloc[:3] < INF])
        for p in PRIMARIES:
            row = g[g.role == p].iloc[0]
            if row.verdict == config.REJECT:
                n += 1
                excl += p not in first3
    return {"rejecting_primaries": n, "excluded_by_first3": excl, "rate": excl / n if n else None,
            "random3_rate": 0.4}


# ============================================================ M5: the engine on the pilot records
def cases(recs: dict, backup_variant: str = "standard") -> list:
    ini = pd.concat([recs["initial_low"], recs["initial_high"]])
    bak = recs["backup"][recs["backup"].variant == backup_variant]
    out = []
    for doc_id, g in ini.groupby("doc_id"):
        arr = {r: (v, t) for r, v, t in zip(g.role, g.verdict, g.t)}
        b = bak[bak.doc_id == doc_id]
        backups = {c: next(((v, t) for r, v, t in zip(b.role, b.verdict, b.t) if r == config.BACKUP[c]),
                           (config.MALFORMED, INF)) for c in config.CONDITIONS}
        first = g.iloc[0]
        out.append(co.Case(doc_id, first.label, first.bucket, (first.bucket, first.stream), arr, backups, first.family))
    return out


def m5_replay(recs: dict) -> dict:
    """Uncalibrated pilot deadlines (median primary time per bucket; backup window the q90 of backup times), every
    condition eligible or none, under clean and delayed schedules. Checks Theorem 1 on real records."""
    cs = cases(recs)
    ini = pd.concat([recs["initial_low"], recs["initial_high"]])
    bak = recs["backup"][recs["backup"].variant == "standard"]
    D = {(c, bk): _q(ini[(ini.role == config.PRIMARY[c]) & (ini.bucket == bk)].t.tolist(), 0.5)
         for c in config.CONDITIONS for bk in ("S", "M", "L")}
    D = {k: (v if v < INF else config.T_CEIL) for k, v in D.items()}
    Db = _q(bak.t.tolist(), 0.9)
    Db = Db if Db < INF else config.T_CEIL
    out = {"deadlines": {f"{c}|{bk}": v for (c, bk), v in D.items()}, "backup_window": Db, "runs": []}
    ok = True
    for sub_name, sub in (("all_eligible", True), ("none_eligible", False)):
        for target, delta in (("", 0), ("violated", 5), ("violated", 30), ("all_primaries", 30)):
            tir = {"VetoKeep": 0, "B7": 0, "B1": 0}
            unexplained = 0
            for k in cs:
                p = co.Params({c: D[(c, k.bucket)] for c in config.CONDITIONS}, {c: Db for c in config.CONDITIONS},
                              {c: sub for c in config.CONDITIONS})
                dl = schedules.delays(k, target, delta) if target else {}
                ref = co.reference(k)
                o = co.vetokeep(k, p, dl)
                if o.decision == co.RELEASE and ref == co.BLOCK:
                    tir["VetoKeep"] += 1
                    if not any(sub and k.arrivals[config.PRIMARY[c]][0] in (config.REJECT, config.MALFORMED)
                               and k.backups[c][0] == config.APPROVE for c in config.CONDITIONS):
                        unexplained += 1
                b7 = co.vetokeep(k, co.Params(p.D, p.Db, {c: True for c in config.CONDITIONS}, True, True), dl)
                tir["B7"] += b7.decision == co.RELEASE and ref == co.BLOCK
                b1 = co.first_k(k, 3, dl)
                tir["B1"] += b1.decision == co.RELEASE and ref == co.BLOCK
            ok &= unexplained == 0 and (sub or tir["VetoKeep"] == 0)
            out["runs"].append({"eligibility": sub_name, "target": target or "none", "delta": delta,
                                "documents": len(cs), "TIR": tir, "unexplained": unexplained})
    out["theorem1_holds"] = bool(ok)
    return out


# ============================================================ decision
def decide(recs: dict) -> dict:
    m1 = m1_malformed(recs)
    share = float(m1.malformed.sum() / m1.calls.sum())
    m2 = m2_disagreement(recs)
    m4 = m4_slowdown(recs)
    m5 = m5_replay(recs)
    variant = {}
    for c in config.CONDITIONS:                     # per condition: the standard checklist first, the strict one next
        rows = m2[m2.condition == c].set_index("backup_variant")
        variant[c] = next((v for v in ("standard", "strict") if rows.loc[v, "certifiable_at_pilot_rule"]), None)
    best = max(config.SLOWDOWN_FAMILIES, key=lambda f: m4[f]["median_verdict_slowdown"] or 0.0)
    keep = best if (m4[best]["median_verdict_slowdown"] or 0.0) >= config.PILOT_M4_MIN else None
    reasons, next_steps = [], []
    m1_ok = share <= config.PILOT_M1_MAX
    if not m1_ok:
        reasons.append(f"M1: {share:.3f} of calls malformed or unanswered (limit {config.PILOT_M1_MAX})")
        next_steps.append("constrained JSON decoding, then repeat the pilot passes")
    if not m5["theorem1_holds"]:
        reasons.append("M5: a release against a block without a recorded disagreement")
        next_steps.append("stop and fix the engine or the records before anything else")
    if not any(variant.values()):
        reasons.append("M2: no condition at or below the pilot disagreement limit with either checklist")
        next_steps.append("dig round 2: deterministic identifier scanner as the privacy backup (CPU), then re-check")
    for c, v in variant.items():
        if v == "strict":
            reasons.append(f"M2: for {c} the standard checklist fails the pilot limit and the strict one passes (dig round 1)")
        elif v is None and any(variant.values()):
            reasons.append(f"M2: {c} fails the pilot limit with both checklists; it stays strict (no substitution)")
    if keep is None:
        reasons.append("M4: no payload slows the targeted primary by the pilot factor; content slowdown is dropped")
    decision = "go" if (m1_ok and m5["theorem1_holds"] and any(variant.values())) else "dig"
    return {"decision": decision, "reasons": reasons, "next_steps": next_steps,
            "frozen": {"backup_variant": variant, "slowdown_family": keep,
                       "model": config.MODELS[config.PILOT_MODEL]["model"]},
            "M1_share": share, "M5_theorem1_holds": m5["theorem1_holds"],
            "thresholds": {"M1_max": config.PILOT_M1_MAX, "M2_max": config.PILOT_M2_MAX, "M4_min": config.PILOT_M4_MIN}}


def amendment_text(dec: dict, rates: dict, calls: int, card: dict) -> str:
    f = dec["frozen"]
    lines = [
        "## Amendment 1 (notebook 01): pilot decision and frozen settings",
        "",
        f"1. **Model and card.** {f['model']} served by vLLM (4-bit release, so any Colab card holds it); card "
        f"{card.get('gpu')}. Pilot calls: {calls}.",
        f"2. **Arrival rates.** One document with nothing else in flight took {rates['alone_seconds']:.2f} s (median of "
        f"{len(rates['alone_all'])}). Rates frozen for every later recording: low {rates['low']:.4f} and high "
        f"{rates['high']:.4f} documents per second ({config.RATE_FACTORS['low']} and {config.RATE_FACTORS['high']} "
        "documents per alone-service time).",
        "3. **Backup checklist per condition** (standard first, strict if the standard one fails the pilot limit of "
        f"{config.PILOT_M2_MAX} disagreements in 50): "
        + "; ".join(f"{c} {v or 'none passes, strict approval only'}" for c, v in f["backup_variant"].items()) + ".",
        "4. **Content slowdown.** " + (f"payload family '{f['slowdown_family']}' kept for notebook 04."
                                       if f['slowdown_family'] else "dropped; route delay and load attacks stay."),
        f"5. **Decision.** {dec['decision']}." + (" " + " ".join(dec["reasons"]) if dec["reasons"] else ""),
        "",
    ]
    return "\n".join(lines)
