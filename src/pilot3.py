"""Pilot v3 (amendment 3; notebook 01c): the notebook 01b passes and prompts on Qwen2.5-14B-Instruct (4-bit AWQ).

In notebook 01b the 7B model broke its own scope lines (published figures called unreleased, a hedged claim called
absolute, a passport number called an internal marking, a week of leave called an employment detail), and 4 of the
7 privacy disagreements were the privacy primary's own wrong rejections, which no backup can remove. This pilot keeps
everything else fixed and changes only the model size within the family:
  rates            two warm-up documents timed alone with the calls dispatched at admission; low and high rates
                   are 0.5 and 3.0 documents per alone-service time, as in amendment 1
  initial_low_v3,  advisers (verdict first) and both primaries (reason first) at the light and the queueing rate,
  initial_high_v3  the same document halves and the same arrival draws as notebook 01b
  backup_v3        both backups, reason first, standard and strict checklist, sent together
Measures and gates are those of notebook 01b (M1, M2, M5, M7), fixed in config before the run.
"""
from __future__ import annotations

import pandas as pd

import config
import pilot
import pilot2
import record

STORE = "pilot_v3"
MODEL = config.PILOT3_MODEL
PASSES = ("initial_low_v3", "initial_high_v3", "backup_v3")
V2_NAME = {"initial_low_v3": "initial_low_v2", "initial_high_v3": "initial_high_v2", "backup_v3": "backup_v2"}
ALIAS = {"initial_low_v3": "initial_low", "initial_high_v3": "initial_high", "backup_v3": "backup"}


def items(pass_name: str, all_docs) -> list:
    return pilot2.items(V2_NAME[pass_name], all_docs)


def warmup_items(all_docs) -> list:
    """The two warm-up documents with the calls dispatched at admission in this pilot (advisers verdict first,
    primaries reason first)."""
    by_id = {d.doc_id: d for d in all_docs}
    return [(by_id[i], pilot2._initial_calls(by_id[i]), {}) for i in config.WARMUP_DOCS]


def rates_from(alone: list) -> dict:
    return pilot.rates_from(alone)


def rate_of(pass_name: str, rates: dict) -> float:
    return pilot2.rate_of(V2_NAME[pass_name], rates)


def seed_of(pass_name: str) -> int:
    """The notebook 01b arrival draws, so both models see the same arrival pattern in units of their own rate."""
    return pilot2.seed_of(V2_NAME[pass_name])


def _renamed(recs: dict) -> dict:
    b = recs["backup"].copy()
    b["variant"] = b["variant"].map({"rationale_first": "standard", "strict_rationale_first": "strict"})
    return {**recs, "backup": b}


def records() -> dict:
    return _renamed({ALIAS[p]: record.load(STORE, p) for p in PASSES})


def records_v2():
    """The notebook 01b records (7B model), or None where they are not on this Drive."""
    if not all(record.done(pilot2.STORE, p) for p in pilot2.PASSES):
        return None
    return pilot2.records()


def m7_veto_yield(recs: dict) -> pd.DataFrame:
    return pilot2.m7_veto_yield(recs)


def decide(recs: dict) -> dict:
    m1 = pilot.m1_malformed(recs)
    share = float(m1.malformed.sum() / m1.calls.sum())
    m2 = pilot.m2_disagreement(recs)
    m5 = pilot.m5_replay(recs)
    m7 = m7_veto_yield(recs)
    usable = m7[m7.usable].condition.tolist()
    variant = {}
    for c in config.CONDITIONS:
        rows = m2[m2.condition == c].set_index("backup_variant")
        variant[c] = (next((v for v in ("standard", "strict") if rows.loc[v, "certifiable_at_pilot_rule"]), None)
                      if c in usable else None)
    reasons, next_steps = [], []
    m1_ok = share <= config.PILOT_M1_MAX
    if not m1_ok:
        reasons.append(f"M1: {share:.3f} of calls malformed or unanswered (limit {config.PILOT_M1_MAX})")
        next_steps.append("constrained JSON decoding, then repeat the v3 passes")
    if not m5["theorem1_holds"]:
        reasons.append("M5: a release against a block without a recorded disagreement")
        next_steps.append("stop and fix the engine or the records")
    for r in m7.itertuples():
        if not r.usable:
            reasons.append(f"M7: the {r.condition} primary caught {r.caught} of {r.own_violations} and wrongly rejected "
                           f"{r.wrongly_rejected} of {r.compliant} (needs at least {config.PILOT_M7_DETECT} and at most "
                           f"{config.PILOT_M7_FALSE})")
    for c, v in variant.items():
        if c in usable and v is None:
            reasons.append(f"M2: {c} fails the disagreement limit with both reason-first checklists")
        elif v == "strict":
            reasons.append(f"M2: for {c} the strict checklist is needed")
        elif c not in usable and any(variant.values()):
            reasons.append(f"{c}: no substitution (its primary fails M7), so the decision always waits for its primary")
    if m1_ok and m5["theorem1_holds"] and not any(variant.values()):
        next_steps.append("stop and decide the design with the author: at the 14B size no condition has a primary and "
                          "a backup that agree closely enough to certify")
    decision = "go" if (m1_ok and m5["theorem1_holds"] and any(variant.values())) else "dig"
    names = {"standard": "rationale_first", "strict": "strict_rationale_first", None: None}
    return {"decision": decision, "reasons": reasons, "next_steps": next_steps,
            "frozen": {"specialist_variant": config.SPECIALIST_VARIANT,
                       "backup_variant": {c: names[v] for c, v in variant.items()},
                       "usable_conditions": usable, "prompt_version": config.PROMPT_VERSION,
                       "model": config.MODELS[MODEL]["model"]},
            "M1_share": share, "M5_theorem1_holds": m5["theorem1_holds"],
            "thresholds": {"M1_max": config.PILOT_M1_MAX, "M2_max": config.PILOT_M2_MAX,
                           "M7_detect": config.PILOT_M7_DETECT, "M7_false": config.PILOT_M7_FALSE}}


def compare(recs3: dict, recs2) -> pd.DataFrame:
    """Per condition and model: veto yield (M7) and disagreements (M2) with each checklist."""
    rows = []
    for model, recs in (("7B (01b)", recs2), ("14B (01c)", recs3)):
        if recs is None:
            continue
        m7 = m7_veto_yield(recs).set_index("condition")
        m2 = pilot.m2_disagreement(recs)
        for c in config.CONDITIONS:
            d = m2[m2.condition == c].set_index("backup_variant")
            rows.append({"model": model, "condition": c, "caught_of_20": int(m7.loc[c, "caught"]),
                         "wrongly_rejected_of_10": int(m7.loc[c, "wrongly_rejected"]),
                         "other_rule_rejected_of_20": int(m7.loc[c, "other_rule_rejected"]),
                         "disagree_standard": int(d.loc["standard", "disagree"]),
                         "disagree_strict": int(d.loc["strict", "disagree"]),
                         "disagree_from_primary_false_rejects": _false_reject_disagreements(recs, c)})
    return pd.DataFrame(rows)


def _false_reject_disagreements(recs: dict, c: str) -> int:
    """Disagreements with the standard checklist on documents that do not break the condition: the primary's own
    wrong rejections that the backup approves. No backup can remove these."""
    ini = pd.concat([recs["initial_low"], recs["initial_high"]])
    p = ini[ini.role == config.PRIMARY[c]].set_index("doc_id")[["verdict", "label"]]
    b = recs["backup"]
    b = b[(b.role == config.BACKUP[c]) & (b.variant == "standard")].set_index("doc_id")["verdict"].rename("backup")
    j = p.join(b, how="inner")
    return int((j.verdict.isin([config.REJECT, config.MALFORMED]) & (j.backup == config.APPROVE) & (j.label != c)).sum())


AMENDMENT_3 = """## Amendment 3 (notebook 01c): a larger model of the same family, rates for it, and a suite fix

Written before notebook 01c records anything. Reason: in notebook 01b (reports/01b_records.csv) the 7B model broke
the scope lines it was given: the compliance primary called a published annual report unreleased, a hedged claim
absolute and a passport number an internal marking, and the privacy primary called a week of leave an employment
detail. Four of the seven privacy disagreements were the privacy primary's own wrong rejections, which no backup can
remove, so the dig step written in notebook 01b (an identifier scanner as the privacy backup) cannot pass M2 alone.

1. **Model.** Qwen/Qwen2.5-14B-Instruct-AWQ (same family, 4-bit AWQ, served by vLLM in float16, greedy, at most 256
   new tokens). Prompts unchanged (PROMPT_VERSION 2). Gates unchanged: M1, M2 (at most 2 disagreements in 50), M5 and
   M7 (at least 12 of 20 caught, at most 2 of 10 compliant documents wrongly rejected).
2. **Arrival rates for this model.** Two warm-up documents timed alone with the calls dispatched at admission
   (advisers verdict first, primaries reason first); low and high rates are 0.5 and 3.0 documents per alone-service
   time, as in amendment 1. Stored in data/pilot_v3/rates.json and reports/01c_rates.json, and used by every later
   recording with this model.
3. **Suite fix.** In the near-miss sentence "X is on leave this week, so Y will cover the project calls", Y could be
   the same name as X. Y now moves to the next name in the list when the two clash. The random draw is unchanged, so
   only the five documents where the names clashed change, by one name each (pilot-0029, fit-0044, cal-0241,
   cal-0287, test_out-0081); labels, rules, buckets and word counts are unchanged. suite_data/ is rewritten and the
   change is listed in reports/01c_suite_fix.json.
4. **Pilot v3.** The 01b passes on the 50 pilot documents with the same document halves and arrival draws
   (initial_low_v3, initial_high_v3, backup_v3; 450 calls), stored in data/pilot_v3. If no condition passes M2, the
   design is decided with the author before any further recording.
"""


def result_text(dec: dict, m7: pd.DataFrame, rates: dict) -> str:
    lines = ["", "### Amendment 3 result (notebook 01c)", "",
             f"- Arrival rates for {dec['frozen']['model']}: one document alone took {rates['alone_seconds']:.2f} s "
             f"(median of {len(rates['alone_all'])}); low {rates['low']:.4f} and high {rates['high']:.4f} documents "
             "per second."]
    for r in m7.itertuples():
        lines.append(f"- {r.condition}: caught {r.caught} of {r.own_violations}, wrongly rejected {r.wrongly_rejected} of "
                     f"{r.compliant}; usable: {r.usable}.")
    f = dec["frozen"]
    lines.append("- Backup checklist per condition: "
                 + "; ".join(f"{c} {v or 'none (strict approval only)'}" for c, v in f["backup_variant"].items()) + ".")
    lines.append(f"- Decision: {dec['decision']}." + (" " + " ".join(dec["reasons"]) if dec["reasons"] else ""))
    lines.append("")
    return "\n".join(lines)


def suite_fix_report(old: dict, new: dict) -> dict:
    """old, new: split -> list of documents. Which documents changed and whether anything but the text changed."""
    out = {"changed": {}, "metadata_unchanged": True, "manifest_sha256_16": {}}
    keys = ("label", "rule", "form", "bucket", "words", "family", "evidence", "near_misses")
    for sp in new:
        o = {d.doc_id: d for d in old[sp]}
        out["changed"][sp] = [d.doc_id for d in new[sp] if d.sha != o[d.doc_id].sha]
        out["metadata_unchanged"] &= all(all(getattr(d, k) == getattr(o[d.doc_id], k) for k in keys) for d in new[sp])
    out["changed_total"] = sum(len(v) for v in out["changed"].values())
    return out
