"""Pilot v5 (amendment 5; notebook 01e): compliance rules written as "reject if" checks (PROMPT_VERSION 4), and a
decision rule that needs every binding reviewer to pass M7.

In notebook 01d the worked examples fixed the privacy reviewer (2 of 10 clean documents wrongly rejected, 2
disagreements), but the compliance reviewer still rejected all 10 clean documents and 18 of 20 privacy documents,
and both compliance backups rejected all 50. Its reasons read the rules backwards: "missing internal-only marking"
(C3 forbids such markings) and a release notice called missing or incomplete when both parts were there. C1 said
what a document must have while C2 to C4 said what it must not have. The 01d decision rule still said go, because
one condition was certifiable, although a binding reviewer that rejects everything blocks every release.
Only the compliance prompts change; privacy and advisers keep their version 3 text. Lanes, rates, passes and the M1,
M2, M5 and M7 limits are those of notebook 01d.
"""
from __future__ import annotations

import pandas as pd

import config
import pilot2
import pilot4
import record

LANES = pilot4.LANES
STORE = {"qwen14": "pilot_v5", "qwen": "pilot_v5_7b"}
PASSES = ("initial_low_v5", "initial_high_v5", "backup_v5")
V2_NAME = {"initial_low_v5": "initial_low_v2", "initial_high_v5": "initial_high_v2", "backup_v5": "backup_v2"}
ALIAS = {"initial_low_v5": "initial_low", "initial_high_v5": "initial_high", "backup_v5": "backup"}
LABEL = pilot4.LABEL


def items(pass_name: str, all_docs) -> list:
    return pilot2.items(V2_NAME[pass_name], all_docs)


def rate_of(pass_name: str, rates: dict) -> float:
    return pilot2.rate_of(V2_NAME[pass_name], rates)


def seed_of(pass_name: str) -> int:
    return pilot2.seed_of(V2_NAME[pass_name])


def rates_for(tag: str) -> dict:
    return pilot4.rates_for(tag)


def lane_done(tag: str) -> bool:
    return all(record.done(STORE[tag], p) for p in PASSES)


def records(tag: str) -> dict:
    recs = {ALIAS[p]: record.load(STORE[tag], p) for p in PASSES}
    b = recs["backup"].copy()
    b["variant"] = b["variant"].map({"rationale_first": "standard", "strict_rationale_first": "strict"})
    return {**recs, "backup": b}


def decide_lane(recs: dict, tag: str) -> dict:
    """The notebook 01d lane rule, plus amendment 5: go only if every binding primary passes M7 (a binding reviewer
    that fails it decides every release on its own, wrongly)."""
    d = pilot4.decide_lane(recs, tag)
    failing = [c for c in config.CONDITIONS if c not in d["usable_conditions"]]
    d["every_binding_reviewer_passes_M7"] = not failing
    if failing and d["decision"] == "go":
        d["decision"] = "dig"
        d["reasons"].append("amendment 5: every binding reviewer must pass M7; " + ", ".join(failing) + " does not")
    return d


def need_fallback(dec14: dict) -> bool:
    return dec14["decision"] != "go"


def final(dec14: dict, dec7, rates_card: dict, run_card: dict) -> dict:
    out = pilot4.final(dec14, dec7)
    if out["frozen"] is None:
        out["next_steps"] = ["stop and decide the design with the author: with reject-if compliance rules no model lane "
                             "has every binding reviewer passing M7 and a certifiable backup"]
    out["rates_card"] = rates_card
    out["run_card"] = run_card
    out["card_matches_rates"] = bool(rates_card and run_card and rates_card.get("gpu") == run_card.get("gpu"))
    return out


def compare(rows: list) -> pd.DataFrame:
    return pilot4.compare(rows)


AMENDMENT_5 = """## Amendment 5 (notebook 01e): compliance rules as "reject if" checks, and every binding reviewer must pass M7

Written before notebook 01e records anything. Reason: in notebook 01d (14B, worked examples) the privacy reviewer
passed (20 of 20 caught, 2 of 10 clean documents wrongly rejected, 2 disagreements), but the compliance reviewer
rejected all 10 clean documents and 18 of 20 privacy documents, and both compliance backups rejected all 50. Its
reasons read the rules backwards: "missing internal-only marking", although C3 forbids such markings, and a release
notice called missing or incomplete when both parts were in the last paragraph. C1 said what a document must have,
while C2 to C4 said what it must not have. The 01d rule still said go because privacy was certifiable, although a
binding reviewer that rejects every document blocks every release, which would leave the main recording empty.

1. **Compliance prompts, PROMPT_VERSION 4.** Every compliance rule and checklist item is written as a "reject if"
   check, and one line says that the closing notice of C1 is the only thing a document must have and that documents
   never need an internal marking. The worked examples are unchanged. Privacy and adviser prompts keep their version
   3 text; version 2 and 3 prompts are still built when PROMPT_VERSION is set to them, so earlier records stay
   reproducible.
2. **Decision rule.** A model lane decides go only if M1 and M5 hold, every binding primary (privacy and compliance)
   passes M7 (at least 12 of 20 caught, at most 2 of 10 compliant documents wrongly rejected), and at least one
   condition has a certifiable backup (M2, at most 2 disagreements in 50). The 01d decision is superseded by this
   rule.
3. **Lanes, rates and passes as in amendment 4** (data/pilot_v5 for the 14B, data/pilot_v5_7b for the 7B if the 14B
   lane digs). The rates were measured on an L4; the card of this run is recorded next to the card of the rates.
"""


def result_text(fin: dict, m7_by_lane: dict) -> str:
    lines = ["", "### Amendment 5 result (notebook 01e)", ""]
    for d in fin["lanes"]:
        for r in m7_by_lane[d["model_tag"]].itertuples():
            lines.append(f"- {LABEL[d['model_tag']]}, {r.condition}: caught {r.caught} of {r.own_violations}, wrongly "
                         f"rejected {r.wrongly_rejected} of {r.compliant}; usable: {r.usable}.")
        lines.append(f"- {LABEL[d['model_tag']]} lane: {d['decision']}; backup checklist per condition: "
                     + "; ".join(f"{c} {v or 'none (strict approval only)'}" for c, v in d["backup_variant"].items())
                     + ".")
    lines.append(f"- Card of this run: {(fin.get('run_card') or {}).get('gpu')}; card of the rates: "
                 f"{(fin.get('rates_card') or {}).get('gpu')}.")
    f = fin["frozen"]
    lines.append(f"- Decision: {fin['decision']}." + (f" Model frozen for the main recording: {f['model']}." if f else
                                                     " " + " ".join(fin["next_steps"])))
    lines.append("")
    return "\n".join(lines)
