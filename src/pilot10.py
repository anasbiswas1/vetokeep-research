"""Backup pilot v10 (amendment 19; notebook 01k): the one further compliance pilot of round five.

In notebook 01j no checklist passed the gate of amendment 18. The present checklist approved 16 of the 20 reworded C4
breaches (it quotes the closing notice and stops). The checklist without the notice item caught every plain and
reworded breach but rejected 22 of 60 compliant documents: 17 quoted a planned milestone, a published figure or team
pay under its rewritten item 4, the rest a line of its own never list or the notice. The two checklists here keep the
present wording of items 2 to 4 and of the never list (3 of 60 compliant rejected) and change only what let it stop at
the notice. They run on the same 270 documents at the same arrival schedule; the present checklist's 01j records
(same session, card and schedule) are reused for the comparison of answer times. No calibration or test document is
read.
"""
from __future__ import annotations

import pandas as pd

import config
import pilot9
import record

STORE = "pilot_v10"
CANDIDATES = config.BACKUP_CANDIDATES_V10
PRESENT = CANDIDATES[0]
NEW = CANDIDATES[1:]
docs = pilot9.docs
items = pilot9.items
SEED = pilot9.SEED                      # the arrival schedule of 01j


def expected_calls() -> int:
    return len(NEW) * len(docs())


def done(candidate: str) -> bool:
    if candidate == PRESENT:
        return pilot9.done(PRESENT)
    return record.done(STORE, candidate)


def todo() -> list:
    return [c for c in NEW if not done(c)]


def run_all(card: dict, tag: str, rate_scale: float = 1.0, log=print) -> int:
    all_docs = docs()
    n = 0
    for cand in todo():
        its = items(cand, all_docs)
        df = record.run_pass(cand, its, config.PILOT9_RATE * rate_scale, SEED, tag)
        record.save(STORE, cand, df, {"rows": len(df), "rate": config.PILOT9_RATE, "card": card, "seed": SEED})
        n += 1
        log(f"{cand}: {len(its)} documents, {len(df)} calls | verdicts {df.verdict.value_counts().to_dict()} | "
            f"median t {df.t.median():.2f} s")
    return n


def records() -> pd.DataFrame:
    """The present checklist's 01j records and the records of the two revised checklists."""
    frames = [record.load(pilot9.STORE, PRESENT).assign(candidate=PRESENT)]
    frames += [record.load(STORE, c).assign(candidate=c) for c in NEW if done(c)]
    r = pd.concat(frames, ignore_index=True)
    r["set"] = r.doc_id.map(pilot9.doc_set)
    return r


def measures(recs: pd.DataFrame) -> pd.DataFrame:
    return pilot9.measures(recs, CANDIDATES)


def rules_table(recs: pd.DataFrame) -> pd.DataFrame:
    return pilot9.rules_table(recs, CANDIDATES)


def errors(recs: pd.DataFrame, n: int = 6) -> dict:
    return pilot9.errors(recs, n)


def decide(m: pd.DataFrame, base: dict) -> dict:
    """The rule of amendment 18 (item 5). This is the last pilot it allows: if no checklist passes, round five stops."""
    dec = pilot9.decide(m, base, CANDIDATES)
    if dec["decision"] == "dig":
        dec["decision"] = "stop"
        dec["note"] = "no checklist passed the gate in 01j or 01k; round five stops (amendment 18, item 5)"
    return dec


AMENDMENT_19 = """## Amendment 19 (cycle 5, notebook 01k): the one further compliance pilot

Written after notebook 01j and before notebook 01k records anything. Amendment 18 (item 5) allows one further pilot
with revised checklists if none passes; this is it. The gate, the documents, the arrival schedule and the choice rule
of amendment 18 are unchanged.

1. **Result of 01j.** No checklist passed. The present checklist rejected 3 of 60 compliant documents and approved 5
   of 70 plain and 17 of 70 reworded compliance breaches (16 of the 20 reworded C4 breaches). items_check_scan caught
   every breach (0 of 70 plain and 0 of 70 reworded approved) but rejected 22 of 60 compliant documents. 17 of those
   22 quoted a planned milestone, a figure from the published annual report or average team pay under its rewritten
   item 4, and 5 quoted a line of its own never list or the closing notice. items_fields_scan rejected 52 of 60
   compliant documents and was 1.48 times slower.
2. **Revised checklists (src/policy.py, BACKUP_V10).** Both keep the present checklist's items 2 to 4, its never list
   and its made-up sentences word for word, with the notice check in code as before. quote_items_scan leaves out
   item 1 (the notice, already checked in code), adds the notice's own words to the never list and asks for a quote
   that makes item 2, 3 or 4 true. quote_all_scan keeps item 1 and adds one instruction: check all four items, a
   complete notice is not a reason to approve, and say in the reason what was found for items 2, 3 and 4.
3. **Pilot.** The two revised checklists on the same 270 documents (the 200 tuning documents and the reworded
   versions of their 70 compliance breaches), at the arrival schedule of 01j, compliance backup only: 540 calls. The
   present checklist's 01j records, from the same session, card and schedule, are reused for the time comparison.
4. **Decision.** Gate and choice rule of amendment 18, item 5. If neither revised checklist passes, round five stops
   and the paper keeps its present text, with evasive wording as a stated limitation.
"""
