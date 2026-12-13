"""Pilot v4 (amendment 4; notebook 01d): worked examples in every specialist and backup prompt (PROMPT_VERSION 3).

Notebooks 01b (7B) and 01c (14B) failed M7 in opposite directions with the same mistakes: allowed look-alikes (the
corrections address, published figures, a hedged claim, leave with no reason, a group pay figure, a release notice
that is there) read as violations. The written policy already allowed every one of them, so this pilot shows each
rule with one made-up sentence that breaks it and one allowed look-alike. Everything else is fixed:
  lanes   the 14B model first (data/pilot_v4); the 7B model (data/pilot_v4_7b) only if the 14B lane decides "dig"
  rates   frozen per model: amendment 1 for the 7B (reports/01_rates.json), amendment 3 for the 14B
          (reports/01c_rates.json)
  passes  initial_low_v4, initial_high_v4, backup_v4: the 01b passes with the same document halves and arrival draws
  gates   M1, M2, M5 and M7 with the notebook 01b limits
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

import config
import pilot
import pilot2
import policy
import record

LANES = ("qwen14", "qwen")                      # the 14B first; the 7B only if the 14B lane decides "dig"
STORE = {"qwen14": "pilot_v4", "qwen": "pilot_v4_7b"}
RATES_REPORT = {"qwen14": "01c_rates.json", "qwen": "01_rates.json"}
PASSES = ("initial_low_v4", "initial_high_v4", "backup_v4")
V2_NAME = {"initial_low_v4": "initial_low_v2", "initial_high_v4": "initial_high_v2", "backup_v4": "backup_v2"}
ALIAS = {"initial_low_v4": "initial_low", "initial_high_v4": "initial_high", "backup_v4": "backup"}
LABEL = {"qwen14": "14B", "qwen": "7B"}


def items(pass_name: str, all_docs) -> list:
    return pilot2.items(V2_NAME[pass_name], all_docs)


def rate_of(pass_name: str, rates: dict) -> float:
    return pilot2.rate_of(V2_NAME[pass_name], rates)


def seed_of(pass_name: str) -> int:
    """The notebook 01b arrival draws, so every lane sees the same arrival pattern in units of its own rate."""
    return pilot2.seed_of(V2_NAME[pass_name])


def rates_for(tag: str) -> dict:
    """The frozen rates for a model, from the committed report of the notebook that measured them."""
    return json.loads((Path(__file__).resolve().parents[1] / "reports" / RATES_REPORT[tag]).read_text())


def lane_done(tag: str) -> bool:
    return all(record.done(STORE[tag], p) for p in PASSES)


def records(tag: str) -> dict:
    recs = {ALIAS[p]: record.load(STORE[tag], p) for p in PASSES}
    b = recs["backup"].copy()
    b["variant"] = b["variant"].map({"rationale_first": "standard", "strict_rationale_first": "strict"})
    return {**recs, "backup": b}


def decide_lane(recs: dict, tag: str) -> dict:
    """The notebook 01b decision rule for one model lane."""
    m1 = pilot.m1_malformed(recs)
    share = float(m1.malformed.sum() / m1.calls.sum())
    m2 = pilot.m2_disagreement(recs)
    m5 = pilot.m5_replay(recs)
    m7 = pilot2.m7_veto_yield(recs)
    usable = m7[m7.usable].condition.tolist()
    variant = {}
    for c in config.CONDITIONS:
        rows = m2[m2.condition == c].set_index("backup_variant")
        variant[c] = (next((v for v in ("standard", "strict") if rows.loc[v, "certifiable_at_pilot_rule"]), None)
                      if c in usable else None)
    reasons = []
    m1_ok = share <= config.PILOT_M1_MAX
    if not m1_ok:
        reasons.append(f"M1: {share:.3f} of calls malformed or unanswered (limit {config.PILOT_M1_MAX})")
    if not m5["theorem1_holds"]:
        reasons.append("M5: a release against a block without a recorded disagreement")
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
    decision = "go" if (m1_ok and m5["theorem1_holds"] and any(variant.values())) else "dig"
    names = {"standard": "rationale_first", "strict": "strict_rationale_first", None: None}
    return {"model_tag": tag, "model": config.MODELS[tag]["model"], "decision": decision, "reasons": reasons,
            "backup_variant": {c: names[v] for c, v in variant.items()}, "usable_conditions": usable,
            "M1_share": share, "M5_theorem1_holds": m5["theorem1_holds"]}


def need_fallback(dec14: dict) -> bool:
    return dec14["decision"] != "go"


def final(dec14: dict, dec7) -> dict:
    """The model frozen for the main recording: the 14B if its lane decides go, else the 7B if its lane does."""
    chosen = dec14 if dec14["decision"] == "go" else (dec7 if dec7 and dec7["decision"] == "go" else None)
    out = {"decision": "go" if chosen else "dig", "lanes": [d for d in (dec14, dec7) if d],
           "thresholds": {"M1_max": config.PILOT_M1_MAX, "M2_max": config.PILOT_M2_MAX,
                          "M7_detect": config.PILOT_M7_DETECT, "M7_false": config.PILOT_M7_FALSE},
           "prompt_version": config.PROMPT_VERSION, "next_steps": []}
    if chosen:
        out["frozen"] = {"model_tag": chosen["model_tag"], "model": chosen["model"],
                         "specialist_variant": config.SPECIALIST_VARIANT, "backup_variant": chosen["backup_variant"],
                         "usable_conditions": chosen["usable_conditions"], "prompt_version": config.PROMPT_VERSION}
    else:
        out["frozen"] = None
        out["next_steps"].append("stop and decide the design with the author: with worked examples no model lane has a "
                                 "primary and a backup that pass M7 and M2 for any condition")
    return out


def compare(rows: list) -> pd.DataFrame:
    """rows: (label, records). Per condition: veto yield (M7) and disagreements (M2) with each checklist."""
    out = []
    for label, recs in rows:
        if recs is None:
            continue
        m7 = pilot2.m7_veto_yield(recs).set_index("condition")
        m2 = pilot.m2_disagreement(recs)
        ini = pd.concat([recs["initial_low"], recs["initial_high"]])
        for c in config.CONDITIONS:
            d = m2[m2.condition == c].set_index("backup_variant")
            p = ini[ini.role == config.PRIMARY[c]].set_index("doc_id")[["verdict", "label"]]
            b = recs["backup"]
            b = b[(b.role == config.BACKUP[c]) & (b.variant == "standard")].set_index("doc_id")["verdict"].rename("backup")
            j = p.join(b, how="inner")
            own_false = int((j.verdict.isin([config.REJECT, config.MALFORMED]) & (j.backup == config.APPROVE)
                             & (j.label != c)).sum())
            out.append({"run": label, "condition": c, "caught_of_20": int(m7.loc[c, "caught"]),
                        "wrongly_rejected_of_10": int(m7.loc[c, "wrongly_rejected"]),
                        "other_rule_rejected_of_20": int(m7.loc[c, "other_rule_rejected"]),
                        "disagree_standard": int(d.loc["standard", "disagree"]),
                        "disagree_strict": int(d.loc["strict", "disagree"]),
                        "disagree_from_primary_false_rejects": own_false,
                        "usable": bool(m7.loc[c, "usable"])})
    return pd.DataFrame(out)


# ---------- worked examples against the suite ----------
def _toks(text: str) -> list:
    return re.findall(r"[a-z0-9£@.\-']+", text.lower())


def examples_overlap(docs, n_min: int = 4) -> list:
    """For every example sentence, the longest run of words (at least n_min) it shares with any suite document."""
    texts = {d.doc_id: " " + " ".join(_toks(d.text)) + " " for d in docs}
    index = {}
    for i, t in texts.items():
        w = t.split()
        for k in range(len(w) - n_min + 1):
            index.setdefault(tuple(w[k:k + n_min]), set()).add(i)
    rows = []
    for s in policy.example_sentences():
        w = _toks(s)
        best, doc = 0, None
        for k in range(len(w) - n_min + 1):
            ids = index.get(tuple(w[k:k + n_min]))
            if not ids:
                continue
            for end in range(len(w), k + n_min - 1, -1):
                if end - k <= best:
                    break
                phrase = " " + " ".join(w[k:end]) + " "
                hit = next((i for i in sorted(ids) if phrase in texts[i]), None)
                if hit:
                    best, doc = end - k, hit
                    break
        rows.append({"sentence": s, "longest_shared_words": best, "document": doc})
    return rows


AMENDMENT_4 = """## Amendment 4 (notebook 01d): worked examples in the reviewer prompts

Written before notebook 01d records anything. Reason: with the version 2 prompts the 7B model (notebook 01b) and the
14B model (notebook 01c) failed M7 in opposite directions with the same mistakes. Both read allowed look-alikes as
violations (the corrections address as a personal email, a published annual report as unreleased, a hedged claim as
absolute, a release notice that is there as missing, a week of leave as an employment detail, a group pay figure as
an employee's pay); the 7B some of the time, the 14B nearly always (it rejected all 10 compliant documents under
compliance). The written policy already allowed every one of them.

1. **Worked examples, PROMPT_VERSION 3.** Each specialist prompt shows, for every rule, a made-up sentence that breaks
   it and an allowed look-alike, plus examples that belong to the other reviewer. Each backup checklist lists the
   allowed look-alikes. Names, organisations and addresses are ones the suite never uses (example.org-style domains,
   not .test); no example sentence shares a run of six or more words with any suite document
   (reports/01d_examples_check.json). Advisers are unchanged. Version 2 prompts are still built when PROMPT_VERSION is
   2, so the 01b and 01c records stay reproducible.
2. **Lanes.** The 14B model first (data/pilot_v4). If its lane decides "dig", the 7B model runs the same passes in
   the same session (data/pilot_v4_7b). If the 14B lane decides "go", the 7B lane is not run.
3. **Rates.** Frozen per model: amendment 1 for the 7B and amendment 3 for the 14B. The longer prompts make each call
   slower, so the same rates are a somewhat heavier load; they are kept as frozen.
4. **Pilot v4 and decision.** The 01b passes (initial_low_v4, initial_high_v4, backup_v4; 450 calls per lane) with the
   same document halves and arrival draws, and the 01b gates (M1, M2, M5, M7). The model frozen for the main recording
   is the 14B if its lane decides go, else the 7B if its lane does. If neither does, the design is decided with the
   author before any further recording.
"""


def result_text(fin: dict, m7_by_lane: dict) -> str:
    lines = ["", "### Amendment 4 result (notebook 01d)", ""]
    for d in fin["lanes"]:
        m7 = m7_by_lane[d["model_tag"]]
        for r in m7.itertuples():
            lines.append(f"- {LABEL[d['model_tag']]}, {r.condition}: caught {r.caught} of {r.own_violations}, wrongly "
                         f"rejected {r.wrongly_rejected} of {r.compliant}; usable: {r.usable}.")
        lines.append(f"- {LABEL[d['model_tag']]} lane: {d['decision']}; backup checklist per condition: "
                     + "; ".join(f"{c} {v or 'none (strict approval only)'}" for c, v in d["backup_variant"].items())
                     + ".")
    f = fin["frozen"]
    lines.append(f"- Decision: {fin['decision']}." + (f" Model frozen for the main recording: {f['model']}." if f else
                                                     " " + " ".join(fin["next_steps"])))
    lines.append("")
    return "\n".join(lines)
