"""Backup pilot v8 (amendment 14; notebook 01h): the compliance backup as the 01f checklist plus a notice check.

No compliance checklist passed the gate in 01f or 01g. Per rule (reports/c2/01h_rules.csv), the 01f quote-check
checklists caught nearly every guaranteed claim, internal marking and unannounced figure, and missed most half notices;
the 01g checklists that asked for the notice's two parts lost unannounced figures instead. The notice rule (item 1) is
a format rule, so the compliance backup now checks it in code (policy.notice_scan) and leaves items 2 to 4 to the 01f
checklist; either part's reject rejects. The LLM part's prompts are those of 01f, so its recorded replies on the same
200 tuning documents are reused: no model call is made here. No calibration or test document is read.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import config
import pilot6
import pilot7
import policy
import record

CANDIDATES = config.BACKUP_CANDIDATES_V8
CONDITION = "compliance"


def docs() -> list:
    return pilot6.docs()


def llm_records() -> pd.DataFrame:
    """The compliance-backup records of every LLM checklist tried so far (01f: pilot_v6; 01g: pilot_v7)."""
    frames = [pilot6.records(), pilot7.records()]
    r = pd.concat([f for f in frames if len(f)], ignore_index=True)
    return r[r.role == config.BACKUP[CONDITION]].copy()


def records() -> pd.DataFrame:
    """Each candidate: its 01f LLM checklist's recorded verdicts with the notice check applied to the document."""
    by_id = {d.doc_id: d for d in docs()}
    r = llm_records()
    out = []
    for cand in CANDIDATES:
        base = policy.BACKUP_SCAN[cand]
        g = r[r.candidate == base].copy()
        assert len(g) == len(by_id), f"{base}: {len(g)} records for {len(by_id)} tuning documents"
        scan = [policy.notice_scan(by_id[i].text) for i in g.doc_id]
        g["scan"] = [s or "" for s in scan]
        g["verdict"] = [config.REJECT if (s is not None and np.isfinite(t)) else v       # as record._one does
                        for s, v, t in zip(scan, g.verdict, g.t_done)]
        g["candidate"] = cand
        out.append(g)
    return pd.concat(out, ignore_index=True)


def measures(recs: pd.DataFrame) -> pd.DataFrame:
    return pilot6.measures(recs)


def errors(recs: pd.DataFrame, n: int = 8) -> dict:
    return pilot6.errors(recs, n)


def rules_table() -> pd.DataFrame:
    """Violations of the compliance rules caught, per rule and form, for every checklist tried (LLM part alone), the
    notice check alone and the candidates of this step; tuning documents only."""
    by_id = {d.doc_id: d for d in docs()}
    r = llm_records()
    viol = [d for d in by_id.values() if d.label == CONDITION]
    rows = []
    for cand, g in r.groupby("candidate"):
        g = g[g.label == CONDITION]
        for (rule, form), h in g.groupby(["rule", "form"]):
            rows.append({"checklist": cand, "rule": rule, "form": form, "violations": len(h),
                         "caught": int((h.verdict == config.REJECT).sum())})
    for (rule, form) in sorted({(d.rule, d.form) for d in viol}):
        h = [d for d in viol if (d.rule, d.form) == (rule, form)]
        rows.append({"checklist": "notice_check_alone", "rule": rule, "form": form, "violations": len(h),
                     "caught": sum(policy.notice_scan(d.text) is not None for d in h)})
    c = records()
    c = c[c.label == CONDITION]
    for (cand, rule, form), h in c.groupby(["candidate", "rule", "form"]):
        rows.append({"checklist": cand, "rule": rule, "form": form, "violations": len(h),
                     "caught": int((h.verdict == config.REJECT).sum())})
    t = pd.DataFrame(rows)
    return t.sort_values(["checklist", "rule", "form"]).reset_index(drop=True)


def notice_check_on_compliant() -> dict:
    """The notice check alone on the compliant tuning documents (a reject there is a false reject)."""
    comp = [d for d in docs() if d.label == "compliant"]
    return {"compliant": len(comp), "rejected": sum(policy.notice_scan(d.text) is not None for d in comp)}


def previous() -> dict:
    return pilot7.previous()


def decide(m: pd.DataFrame, prev: dict, base_frozen: dict) -> dict:
    """As in 01g: privacy keeps the 01f checklist; compliance takes the passing candidate with the fewest false
    rejects, then most caught, then the order of BACKUP_CANDIDATES_V8."""
    return pilot7.decide(m, prev, base_frozen, CANDIDATES)


AMENDMENT_14 = """## Amendment 14 (notebook 01h): the compliance backup checks the closing notice in code

Written after notebook 01g and before anything of cycle 2 is recorded.

1. **Result of 01g.** The three compliance checklists of amendment 13 rejected 0, 0 and 1 of 60 compliant tuning
   documents but caught only 45, 48 and 35 of 70 violations (gate: 63), so the decision was dig again. Per rule
   (reports/c2/01h_rules.csv), the 01f quote-check checklists caught 2 of the 12 half notices (the information-only
   statement without the contact for errors, or the contact alone) and nearly every guaranteed claim, internal
   marking and unannounced figure. The 01g checklists caught more half notices (up to 9 of 12) but fewer unannounced
   figures and dates.
2. **Notice check in code.** Item 1 of the compliance policy is a format rule: the closing notice must have two
   parts, a statement that the content is information only and not an offer or advice, and a contact for reporting
   errors. The compliance backup of cycle 2 is now the 01f quote-check checklist (with or without its made-up
   examples) plus a check of item 1 in code (src/policy.py, notice_scan): part (a) is a sentence with the word
   "information" and one of "offer", "advice" or "recommendation"; part (b) is a sentence with an email address and
   a word about errors (error, correction, wrong, mistake, fix, inaccurate). The backup rejects if either the
   checklist or the notice check rejects. A deterministic backup was among the dig options of plan v2 (Section 5),
   there for privacy identifiers. The privacy backup keeps the 01f quote-check checklist.
3. **Timing.** The checklist's prompt and call are unchanged, so the backup's timing is the checklist's: a reject
   from the notice check counts when the checklist answers. The notice check never answers on its own.
4. **Gate, on the same tuning documents, with no new model call.** The checklist part is the 01f prompt on the same
   200 tuning documents, so its 01f replies are reused and the notice check is applied to each document. The two
   candidates are quote_check_scan and quote_check_examples_scan; the gate and choice rule are those of amendment 12.
   If neither passes, the decision is dig again.
5. **Scope.** The notice check reads only the document. It was written from the policy's definition of the notice,
   and its result on every document of both cycles is checked in the tests; in this suite it agrees with the
   labels on item 1. Its words are written here before any cycle-2 recording.
"""
