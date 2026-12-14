"""Backup pilot v7 (amendment 13; notebook 01g): the dig step of cycle 2 for the compliance backup.

In notebook 01f the privacy quote-check passed the gate (it rejected all 70 privacy violations and 5 of 60 compliant
documents) and is kept. Neither compliance candidate passed: each caught about 8 in 10 violations, below the 9 in 10
the gate asks. Three new compliance checklists (policy.PARTS_CHECK) are tried here on the same tuning documents (the
50 pilot and 150 cycle-1 fit documents), with the same gate; no calibration or test document is read.
"""
from __future__ import annotations

import json
import os

import pandas as pd

import config
import pilot6
import record
import recording
import serving

STORE = "pilot_v7"
CANDIDATES = config.BACKUP_CANDIDATES_V7
CONDITION = "compliance"


def docs() -> list:
    return pilot6.docs()


def items(candidate: str, all_docs) -> list:
    return [(d, [(config.BACKUP[CONDITION], candidate, d.text, {})], {"candidate": candidate}) for d in all_docs]


def seed_of(candidate: str) -> int:
    return config.seed_for("pilot7", candidate) % (2**32)


def done(candidate: str) -> bool:
    return record.done(STORE, candidate)


def todo() -> list:
    return [c for c in CANDIDATES if not done(c)]


def run_all(card: dict, tag: str, rate_scale: float = 1.0, log=print) -> int:
    all_docs = docs()
    n = 0
    for cand in todo():
        its = items(cand, all_docs)
        df = record.run_pass(cand, its, config.PILOT6_RATE * rate_scale, seed_of(cand), tag)
        record.save(STORE, cand, df, {"rows": len(df), "rate": config.PILOT6_RATE, "card": card})
        n += 1
        log(f"{cand}: {len(its)} documents, {len(df)} calls | verdicts {df.verdict.value_counts().to_dict()} | "
            f"median t {df.t.median():.2f} s")
    return n


def records() -> pd.DataFrame:
    frames = [record.load(STORE, c).assign(candidate=c) for c in CANDIDATES if done(c)]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def measures(recs: pd.DataFrame) -> pd.DataFrame:
    return pilot6.measures(recs)


def errors(recs: pd.DataFrame, n: int = 8) -> dict:
    return pilot6.errors(recs, n)


def previous() -> dict:
    """The decision of notebook 01f (cycle 2)."""
    return json.loads((recording.REPO / "reports" / config.cycle_dir() / "01f_decision.json").read_text())


def decide(m: pd.DataFrame, prev: dict, base_frozen: dict, candidates=None) -> dict:
    """The privacy backup keeps the checklist chosen in 01f. For compliance, among the candidates passing the gate on
    all tuning documents: fewest false rejects, then most caught, then the order of BACKUP_CANDIDATES_V7 (shorter
    first). Go if one passes; otherwise dig again. In the offline test alone (dry run), VETOKEEP_DRY_FORCE_GO=1 takes
    the best candidate even if it fails."""
    chosen = {c: v for c, v in prev.get("chosen", {}).items() if c != CONDITION}
    why = {c: f"kept from 01f: {prev['why'][c]}" for c in chosen}
    forced = serving.DRY_RUN and os.environ.get("VETOKEEP_DRY_FORCE_GO") == "1"
    g = m[(m.source == "all") & (m.condition == CONDITION)].copy()
    g["order"] = g.candidate.map({k: i for i, k in enumerate(candidates or CANDIDATES)})
    ok = g[g.passes_gate] if not forced else g
    if len(ok):
        best = ok.sort_values(["false_rejects", "caught", "order"], ascending=[True, False, True]).iloc[0]
        chosen[CONDITION] = best.candidate
        why[CONDITION] = (f"{best.candidate}: caught {best.caught} of {best.breaking}, rejected {best.false_rejects} "
                          f"of {best.compliant} compliant, malformed {best.malformed}")
    else:
        why[CONDITION] = "no candidate passes the gate"
    go = all(c in chosen for c in config.CONDITIONS)
    frozen = None
    if go:
        frozen = {**base_frozen, "backup_variant": {c: chosen[c] for c in config.CONDITIONS}, "certificate": "labelled",
                  "cycle": 2, "usable_conditions": list(config.CONDITIONS)}
    return {"decision": "go" if go else "dig", "chosen": chosen, "why": why, "forced_in_dry_run": bool(forced),
            "gate": {"false_max": config.GATE_FALSE_MAX, "caught_min": config.GATE_CAUGHT_MIN,
                     "malformed_max": config.GATE_MALFORMED_MAX},
            "frozen": frozen}


AMENDMENT_13 = """## Amendment 13 (notebook 01g): compliance checklist (dig step), and runs on another card

Written after notebook 01f and before anything of cycle 2 is recorded.

1. **Result of 01f.** The privacy quote-check passed the gate on the 200 tuning documents: it rejected all 70
   privacy violations and 5 of 60 compliant documents. It is frozen for the privacy backup. Neither compliance
   candidate passed: they caught 56 and 55 of 70 violations (gate: 63) while rejecting 9 and 3 of 60 compliant
   documents. The misses were half notices (the information-only statement without the address for errors, or the
   address alone), which the check read as complete; the false rejects were planned months for milestones and the
   notice's own words. As amendment 12 says for this case, the decision was dig.
2. **Dig step.** Three new compliance checklists (src/policy.py, PARTS_CHECK): the notice is checked as two parts,
   one by one; item 4 needs words saying the figures are not public yet; planned months, the notice's own words and
   greetings join the never list. The second candidate adds made-up examples (a complete notice and two half
   notices, none from the suite); the third asks the check to write out both parts of the notice before its verdict.
   Notebook 01g runs them on the same 200 tuning documents (600 calls) with the same gate and the same choice rule.
   If none passes, the decision is dig again. The frozen cycle-2 settings are those of the last backup pilot
   (reports/c2/01g_decision.json, or a later one).
3. **Card.** No A100 was free when cycle 2 started; 01f and 01g ran on an L4. When the cycle-2 recording runs on a
   card other than the cycle-1 A100, nothing of cycle 1 is reused and the rates are the amendment 3 rates where the
   card is the one they were measured on (the L4), else measured on the card by the amendment 1 rule
   (recording.settle_rates). This makes item 4 of amendment 12 exact for the L4.
4. **Junk load in proportion to the card.** Amendment 7 fixed bursts of 40 junk requests every 15 seconds, set on
   the A100. On a slower card the same bursts would make the load attack much stronger than in cycle 1, so in cycle
   2 the burst is round(40 x r_high / 1.7497), where r_high is the queueing rate of the cycle-2 recording (documents
   per second, data/c2/record/rates.json) and 1.7497 the cycle-1 queueing rate on the A100; the period stays 15
   seconds. On the A100 rates the burst is 40. The burst used is written with every load block and in
   reports/c2/04_summary.json.
"""
