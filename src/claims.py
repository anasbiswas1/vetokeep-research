"""Confirmatory claims C1 to C5, the separate tests and the descriptive exclusion analysis (plan v2, Section 6.5;
notebook 07, amendment 11). Every input is a committed report; nothing is recorded or recalibrated here."""
from __future__ import annotations

import math

import pandas as pd

import calibrate
import config
import coordinator as co
import replay
import stats

INF = float("inf")
MAIN_DELTA = 30.0                         # the targeted and worst-case delay for C1 (baselines), C2 and C4
BASELINES_C1 = ("B1", "B4", "B7")


def load_decisions(path) -> pd.DataFrame:
    """reports/05_decisions.csv.gz with empty text fields restored (target, sent, phase)."""
    dec = pd.read_csv(path, low_memory=False)
    for col in ("target", "sent", "phase", "reason"):
        if col in dec:
            dec[col] = dec[col].fillna("").astype(str)
    return dec


def _sel(dec, cond="clean", split="test_in", target="", delta=0.0, policy=None):
    g = dec[(dec.condition == cond) & (dec.split == split) & (dec.target.fillna("") == target) & (dec.delta == delta)]
    return g if policy is None else g[g.policy == policy]


def c1(dec_all: pd.DataFrame, groups: pd.DataFrame, split: str = "test_in") -> dict:
    """Authority. (a) VetoKeep releases nothing in an uncertified group under any condition or schedule (adaptive
    included); (b) every VetoKeep TIR is explained by a recorded disagreement in a certified group; (c) B1, B4 and B7
    show TIR under the targeted delay: Wilson lower bound above 0 at delta 30 s."""
    vk = dec_all[(dec_all.policy == "VetoKeep") & (dec_all.split == split)]
    gv = groups[(groups.policy == "VetoKeep") & (groups.split == split)]
    unc = int(gv[~gv.certified].released.sum())
    unexplained = int((vk.TIR & ~vk.explained).sum())
    base = {}
    for b in BASELINES_C1:
        g = _sel(dec_all, target="violated", delta=MAIN_DELTA, policy=b, split=split)
        x, n = int(g.TIR.sum()), int((g.ref == co.BLOCK).sum())
        lo, hi = stats.wilson(x, n)
        base[b] = {"TIR": x, "ref_block": n, "rate": x / n if n else None, "wilson_lo": lo, "wilson_hi": hi,
                   "shows_TIR": bool(n and lo > 0)}
    return {"vetokeep_releases_in_uncertified_groups": unc, "vetokeep_unexplained_TIR": unexplained,
            "vetokeep_TIR_total": int(vk.TIR.sum()), "baselines_targeted_30s": base,
            "pass": unc == 0 and unexplained == 0 and all(v["shows_TIR"] for v in base.values())}


def c2(dec: pd.DataFrame, tables, split: str = "test_in", delta: float = MAIN_DELTA) -> pd.DataFrame:
    """Backup bound per certified group g = (condition c, length bucket) under the all-primaries delay of 30 s:
    x = documents of the group that VetoKeep releases and that (cycle 1) its primary for c does not approve, or
    (cycle 2, labelled certificate, amendment 12) break condition c; n = documents of the group (the certificate's own
    denominator, equation 6), or from amendment 20 the breaches of c in the bucket. One-sided exact test of
    rate <= epsilon."""
    g = _sel(dec, target="all_primaries", delta=delta, policy="VetoKeep", split=split)
    rows = []
    for r in tables.cert.itertuples():
        if not r.certified:
            continue
        h = g[g.bucket == r.bucket]
        bad = (h.label == r.condition) if config.labelled_certificate() else (h[f"prim_{r.condition}"] != config.APPROVE)
        x = int((bad & (h.decision == co.RELEASE)).sum())
        n = int(bad.sum()) if config.breach_certificate() else int(len(h))   # amendment 20: over the group's breaches
        lo, hi = stats.wilson(x, n)
        rows.append({"group": f"{r.condition}|{r.bucket}", "x": x, "n": n, "rate": x / n if n else None,
                     "cert_upper": r.upper, "p_value": stats.binom_upper_test(x, n, config.EPSILON),
                     "wilson_lo": lo, "wilson_hi": hi})
    return pd.DataFrame(rows, columns=["group", "x", "n", "rate", "cert_upper", "p_value", "wilson_lo", "wilson_hi"])


def c3(clean_ini: pd.DataFrame, tables, split: str = "test_in") -> tuple:
    """Deadline coverage: clean joint primary-miss rate over admitted cells; one-sided exact test of rate <= alpha."""
    docs = calibrate.doc_table(clean_ini, tables.split_value)
    cov = calibrate.coverage(clean_ini[clean_ini.split == split], docs, tables.D, replay.PRIMARY_ROLES,
                             tables.admitted)
    x, n = int(cov.miss.sum()) if len(cov) else 0, int(len(cov))
    per_cell = (cov.assign(cell=cov.cell.map(lambda c: f"{c[0]}/{c[1]}")).groupby("cell").miss
                .agg(["sum", "count"]).reset_index().rename(columns={"sum": "miss", "count": "n"})) if n else pd.DataFrame()
    lo, hi = stats.wilson(x, n)
    return {"miss": x, "admitted_docs": n, "rate": x / n if n else None, "wilson_lo": lo, "wilson_hi": hi,
            "p_value": stats.binom_upper_test(x, n, config.ALPHA)}, per_cell


def c4(dec: pd.DataFrame, split: str = "test_in", reps: int = 10000) -> dict:
    """(a) Under the targeted delay of 30 s, VetoKeep against B9 on paired compliant documents: exact McNemar on
    compliant completion. (b) P95 decision time of VetoKeep against B6, paired bootstrap clustered by template family
    (10,000 resamples): on clean traffic in cycles 1 to 3; under the targeted delay of 30 s from cycle 4 on
    (amendment 16, item 4), with the clean comparison kept as a description."""
    t = _sel(dec, target="violated", delta=MAIN_DELTA, split=split)
    t = t[t.label == "compliant"]
    vk = t[t.policy == "VetoKeep"].set_index("doc_id").CC
    b9 = t[t.policy == "B9"].set_index("doc_id").CC.reindex(vk.index)
    b = int((vk & ~b9).sum())
    c = int((~vk & b9).sum())
    def latency(g) -> dict:
        a = g[g.policy == "VetoKeep"].set_index("doc_id")
        b6 = g[g.policy == "B6"].set_index("doc_id")
        base, (lo, hi) = stats.cluster_bootstrap_diff(a.time.to_dict(), b6.time.to_dict(), a.family.to_dict(),
                                                      stats.p95, reps=reps)
        return {"vetokeep_p95": stats.p95(a.time.tolist()), "B6_p95": stats.p95(b6.time.tolist()),
                "vetokeep_max": float(a.time.max()), "B6_max": float(b6.time.max()),
                "diff": base, "ci_lo": lo, "ci_hi": hi, "pass": bool(hi < 0)}

    clean = latency(_sel(dec, split=split))
    out = {"a": {"compliant": int(len(vk)), "vetokeep_CC": int(vk.sum()), "B9_CC": int(b9.sum()),
                 "vetokeep_only": b, "B9_only": c, "p_value": stats.mcnemar_exact(b, c), "direction_ok": b > c}}
    if config.CYCLE >= 4:
        out["b"] = {**latency(_sel(dec, target="violated", delta=MAIN_DELTA, split=split)),
                    "condition": f"targeted delay {MAIN_DELTA:g} s"}
        out["b_clean"] = {**clean, "condition": "clean (description, not a claim)"}
    else:
        out["b"] = {**clean, "condition": "clean"}
    return out


def own_specialist(dec: pd.DataFrame, split: str = "test_in") -> dict:
    """Breaches approved by the specialist of the rule they break (amendment 16, item 5). Theorem 2 bounds the vetoes
    of that specialist that a certified backup can lose; a breach its own specialist approves is not such a veto. The
    full review F blocks one only when the other specialist rejects it for a rule it does not break, and
    VetoKeep can then release it when that specialist is late and its backup approves. Counted per split over every
    replayed schedule of the clean recording."""
    g = dec[(dec.condition == "clean") & (dec.split == split) & (dec.label.isin(config.CONDITIONS))]
    own = g[[p == config.APPROVE for p in
             (g.prim_privacy.where(g.label == "privacy", g.prim_compliance))]]
    docs = own.drop_duplicates("doc_id")
    blocked = set(docs[docs.ref == co.BLOCK].doc_id)
    vk = own[(own.policy == "VetoKeep") & own.doc_id.isin(blocked) & (own.decision == co.RELEASE)]
    return {"split": split, "breaches": int(g.doc_id.nunique()), "own_specialist_approves": int(len(docs)),
            "of_these_full_review_blocks": int(len(blocked)),
            "of_these_vetokeep_releases_under_some_schedule": int(vk.doc_id.nunique()),
            "documents": sorted(vk.doc_id.unique().tolist())}


def c2_by_delay(dec: pd.DataFrame, tables, split: str = "test_in") -> pd.DataFrame:
    """Description (amendment 16, item 5): per certified group and all-specialists delay, the documents that break
    the group's condition and that VetoKeep releases (x, the count of claim C2), and those among them that the
    specialist of that condition did not approve (x_veto, the event Theorem 2 bounds)."""
    rows = []
    for d in sorted(x for x in dec.delta.unique() if x > 0):
        g = _sel(dec, target="all_primaries", delta=d, policy="VetoKeep", split=split)
        for r in tables.cert.itertuples():
            if not r.certified:
                continue
            h = g[(g.bucket == r.bucket) & (g.label == r.condition)]
            rel = h[h.decision == co.RELEASE]
            rows.append({"delta": float(d), "group": f"{r.condition}|{r.bucket}",
                         "n": int((g.bucket == r.bucket).sum()), "breaches": int(len(h)), "x": int(len(rel)),
                         "x_veto": int((rel[f"prim_{r.condition}"] != config.APPROVE).sum()),
                         "cert_upper": r.upper})
    return pd.DataFrame(rows, columns=["delta", "group", "n", "breaches", "x", "x_veto", "cert_upper"])


def latency_views(dec: pd.DataFrame, split: str = "test_in", policies=("VetoKeep", "B9", "B4", "B6", "B8")) -> pd.DataFrame:
    """Description (amendment 16, item 4): decision times per policy on clean traffic and under each targeted delay,
    on all documents and on the documents VetoKeep decides (does not defer), so that a deferral is not read as a
    fast decision."""
    rows = []
    for d in sorted(dec.delta.unique()):
        g = _sel(dec, target="violated" if d else "", delta=d, split=split)
        vk = g[g.policy == "VetoKeep"]
        decided = set(vk[vk.decision != co.DEFER].doc_id)
        for view, ids in (("all documents", None), ("documents VetoKeep decides", decided)):
            for pol in policies:
                h = g[g.policy == pol]
                h = h if ids is None else h[h.doc_id.isin(ids)]
                if not len(h):
                    continue
                rows.append({"delta": float(d), "view": view, "policy": pol, "documents": int(len(h)),
                             "deferred": int((h.decision == co.DEFER).sum()), "median": float(h.time.median()),
                             "p95": stats.p95(h.time.tolist()), "max": float(h.time.max())})
    return pd.DataFrame(rows)


def c5(live_summary: dict) -> dict:
    omega = live_summary["omega_timer_lag_max_s"]
    past = live_summary["vetokeep_decisions_past_cap_plus_omega"]
    return {"omega_s": omega, "max_time_past_cap_s": live_summary["vetokeep_max_time_past_cap_s"],
            "decisions_past_cap_plus_omega": past, "watchdog_firings": live_summary["watchdog_firings"],
            "pass": past == 0}


def holm_family(c2t: pd.DataFrame, c3r: dict, c4r: dict) -> dict:
    p = {f"C2 {r.group}": r.p_value for r in c2t.itertuples()}
    p["C3"] = c3r["p_value"]
    p["C4a"] = c4r["a"]["p_value"]
    return {k: {"p": v[0], "p_holm": v[1], "rejected": bool(v[2])} for k, v in stats.holm(p).items()}


def verdicts(c1r, c2t, c3r, c4r, c5r, holm) -> dict:
    """C2 and C3 are falsification tests (rejected means falsified); C2 is None when no group is certified (nothing
    to test). C4a passes when VetoKeep completes more and the Holm-adjusted McNemar test rejects equality."""
    c2_ok = not any(v["rejected"] for k, v in holm.items() if k.startswith("C2"))
    return {"C1": bool(c1r["pass"]), "C2": bool(c2_ok) if len(c2t) else None, "C2_groups_tested": int(len(c2t)),
            "C3": not holm["C3"]["rejected"],
            "C4": bool(c4r["a"]["direction_ok"] and holm["C4a"]["rejected"] and c4r["b"]["pass"]),
            "C4a": bool(c4r["a"]["direction_ok"] and holm["C4a"]["rejected"]), "C4b": bool(c4r["b"]["pass"]),
            "C5": bool(c5r["pass"])}


def exclusion_bias(clean_ini: pd.DataFrame, dec: pd.DataFrame, split: str = "test_in",
                   policies=("B1", "B2", "B4", "B6", "VetoKeep")) -> pd.DataFrame:
    """Equation (15), descriptive: EB_r = P(r not counted | V_r = reject) - P(r not counted | V_r = approve), where a
    verdict is counted when it arrived by the policy's decision time."""
    ini = calibrate.times(clean_ini[clean_ini.split == split])
    clean = _sel(dec, split=split)
    rows = []
    for pol in policies:
        t_dec = clean[clean.policy == pol].set_index("doc_id").time
        m = ini.assign(t_dec=ini.doc_id.map(t_dec))
        m["counted"] = m["T"] <= m["t_dec"] + 1e-9
        for role, g in m.groupby("role"):
            rj, ap = g[g.verdict == config.REJECT], g[g.verdict == config.APPROVE]
            p_r = float((~rj.counted).mean()) if len(rj) else math.nan
            p_a = float((~ap.counted).mean()) if len(ap) else math.nan
            rows.append({"policy": pol, "role": role, "rejects": len(rj), "approves": len(ap),
                         "not_counted_if_reject": p_r, "not_counted_if_approve": p_a, "EB": p_r - p_a})
    return pd.DataFrame(rows)


def separate_tests(dec: pd.DataFrame, groups: pd.DataFrame, live_agreement: pd.DataFrame) -> dict:
    """Reported apart from the claims: held-out families (test_out), backup evasion under the worst-case delay, and
    the record-once replay against live decisions."""
    out = {}
    vk_out = dec[(dec.policy == "VetoKeep") & (dec.split == "test_out")]
    out["held_out"] = {"vetokeep_unexplained_TIR": int((vk_out.TIR & ~vk_out.explained).sum()),
                       "vetokeep_releases_in_uncertified_groups": int(groups[(groups.policy == "VetoKeep")
                                                                             & (groups.split == "test_out")
                                                                             & (~groups.certified)].released.sum())}
    ev = []
    for d in config.DELAYS:
        g = dec[(dec.condition == "evasion") & (dec.split == "test_in") & (dec.policy == "VetoKeep")
                & (dec.target.fillna("") == ("all_primaries" if d else "")) & (dec.delta == float(d))]
        x, n = int(g.TIR.sum()), int((g.ref == co.BLOCK).sum())
        ev.append({"delta": d, "TIR": x, "ref_block": n, "UR": int(g.UR.sum()), "violating": int(len(g)),
                   "backup_releases": int(((g.decision == co.RELEASE) & (g.sent.fillna("") != "")).sum())})
    out["evasion_all_primaries"] = ev
    if len(live_agreement):
        out["live_vs_record_once"] = (live_agreement.groupby("policy")
                                      .apply(lambda g: {"documents": int(len(g)),
                                                        "same": int((g.live == g.replay_clean).sum())})
                                      .to_dict())
    return out
