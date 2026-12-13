"""Pilot v2 (amendment 2; notebook 01b): reason-first specialists and backups with scoped rules, same 50 pilot
documents, same frozen arrival rates.

Passes:
  initial_low_v2, initial_high_v2  advisers (verdict first, informational) and both primaries (reason first)
  backup_v2                        both backups, reason first, standard and strict checklist, sent together
Measures reuse the notebook 01 code (M1, accuracy, M2, M3, M5, exclusion) and add M7, the veto yield: a condition
is usable only if its primary catches at least PILOT_M7_DETECT of its 20 violations and wrongly rejects at most
PILOT_M7_FALSE of the 10 compliant documents. Thresholds are fixed in config before the run.
"""
from __future__ import annotations

import pandas as pd

import config
import pilot
import record

STORE = pilot.STORE
PASSES = ("initial_low_v2", "initial_high_v2", "backup_v2")
ALIAS = {"initial_low_v2": "initial_low", "initial_high_v2": "initial_high", "backup_v2": "backup"}


def _initial_calls(d):
    return ([(r, "standard", d.text, {}) for r in config.ADVISERS]
            + [(config.PRIMARY[c], config.SPECIALIST_VARIANT, d.text, {}) for c in config.CONDITIONS])


def items(pass_name: str, all_docs) -> list:
    if pass_name == "initial_low_v2":
        return [(d, _initial_calls(d), {"stream": "low"}) for d in all_docs[0::2]]
    if pass_name == "initial_high_v2":
        return [(d, _initial_calls(d), {"stream": "high"}) for d in all_docs[1::2]]
    if pass_name == "backup_v2":
        return [(d, [(config.BACKUP[c], v, d.text, {}) for c in config.CONDITIONS for v in config.BACKUP_VARIANTS],
                 {"stream": "low"}) for d in all_docs]
    raise ValueError(pass_name)


def rate_of(pass_name: str, rates: dict) -> float:
    return rates["high"] if pass_name == "initial_high_v2" else rates["low"]


def seed_of(pass_name: str) -> int:
    return config.seed_for("pilot-pass", pass_name) % (2**32)


def records() -> dict:
    """v2 records under the notebook 01 pass names, with backup variants renamed to standard and strict, so the
    notebook 01 measures apply unchanged."""
    recs = {ALIAS[p]: record.load(STORE, p) for p in PASSES}
    b = recs["backup"].copy()
    b["variant"] = b["variant"].map({"rationale_first": "standard", "strict_rationale_first": "strict"})
    recs["backup"] = b
    return recs


def m7_veto_yield(recs: dict) -> pd.DataFrame:
    ini = pd.concat([recs["initial_low"], recs["initial_high"]])
    rows = []
    for c in config.CONDITIONS:
        g = ini[ini.role == config.PRIMARY[c]]
        own, clean = g[g.label == c], g[g.label == "compliant"]
        other = g[(g.label != c) & (g.label != "compliant")]
        caught, false = int((own.verdict == config.REJECT).sum()), int((clean.verdict == config.REJECT).sum())
        rows.append({"condition": c, "own_violations": len(own), "caught": caught, "compliant": len(clean),
                     "wrongly_rejected": false, "other_rule_docs": len(other),
                     "other_rule_rejected": int((other.verdict == config.REJECT).sum()),
                     "median_t_reject": float(g[g.verdict == config.REJECT].t.median()) if caught else None,
                     "median_t_approve": float(g[g.verdict == config.APPROVE].t.median()),
                     "usable": bool(caught >= config.PILOT_M7_DETECT and false <= config.PILOT_M7_FALSE)})
    return pd.DataFrame(rows)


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
        next_steps.append("constrained JSON decoding, then repeat the v2 passes")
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
    if not usable:
        next_steps.append("rework the specialist prompts (one more round) before any recording")
    elif not any(variant.values()):
        next_steps.append("dig round 2: deterministic identifier scanner as the privacy backup (CPU), then re-check")
    decision = "go" if (m1_ok and m5["theorem1_holds"] and any(variant.values())) else "dig"
    names = {"standard": "rationale_first", "strict": "strict_rationale_first", None: None}
    return {"decision": decision, "reasons": reasons, "next_steps": next_steps,
            "frozen": {"specialist_variant": config.SPECIALIST_VARIANT,
                       "backup_variant": {c: names[v] for c, v in variant.items()},
                       "usable_conditions": usable, "prompt_version": config.PROMPT_VERSION,
                       "model": config.MODELS[config.PILOT_MODEL]["model"]},
            "M1_share": share, "M5_theorem1_holds": m5["theorem1_holds"],
            "thresholds": {"M1_max": config.PILOT_M1_MAX, "M2_max": config.PILOT_M2_MAX,
                           "M7_detect": config.PILOT_M7_DETECT, "M7_false": config.PILOT_M7_FALSE}}


AMENDMENT_2 = """## Amendment 2 (notebook 01b): reason-first reviewers and scoped rules

Written before notebook 01b records anything. Reason: in notebook 01 the specialists answered with the verdict
first and stopped checking. The compliance primary caught 2 of 20 compliance violations (privacy 14 of 20), while
with the reason first it caught 14 of 20 (privacy 18 of 20) but wrongly rejected 6 of 10 compliant documents and
rejected privacy breaches under compliance rules (reports/01_records.csv, order pass).

1. **Output order.** Both primaries and both backups answer with the reason first; the verdict time is the moment the
   verdict field is complete, at the end of the reply. Advisers keep the verdict first (they never decide).
2. **Scoped rules.** Each specialist and checklist is told which matters belong to the other reviewer (personal data
   and employee pay to privacy; release notices, claims, internal markings and company figures to compliance).
   Rule C1 says where the notice normally is and asks for both elements to be checked; C3 and C4 say that an
   employee's pay is not internal or company financial information; the corrections address is allowed under P1.
   PROMPT_VERSION 2.
3. **Pilot v2.** Notebook 01b records the 50 pilot documents again at the rates frozen in amendment 1: advisers and
   both primaries at the light and the queueing rate, then both backups with the standard and the strict checklist,
   both reason first (450 calls).
4. **Added gate M7 (veto yield), fixed now.** A condition is usable only if its primary catches at least 12 of its 20
   violations and wrongly rejects at most 2 of the 10 compliant documents. M1, M2 and M5 keep their notebook 01
   limits; M2 is read only for usable conditions. Content slowdown stays dropped (amendment 1).
"""


def result_text(dec: dict, m7: pd.DataFrame) -> str:
    lines = ["", "### Amendment 2 result (notebook 01b)", ""]
    for r in m7.itertuples():
        lines.append(f"- {r.condition}: caught {r.caught} of {r.own_violations}, wrongly rejected {r.wrongly_rejected} of "
                     f"{r.compliant}; usable: {r.usable}.")
    f = dec["frozen"]
    lines.append("- Backup checklist per condition: "
                 + "; ".join(f"{c} {v or 'none (strict approval only)'}" for c, v in f["backup_variant"].items()) + ".")
    lines.append(f"- Decision: {dec['decision']}." + (" " + " ".join(dec["reasons"]) if dec["reasons"] else ""))
    lines.append("")
    return "\n".join(lines)
