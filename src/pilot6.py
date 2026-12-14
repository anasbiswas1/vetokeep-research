"""Backup pilot v6 (amendment 12; notebook 01f): quote-check backup checklists, a gate on the tuning documents only,
the fresh test splits of cycle 2, and the frozen settings of cycle 2.

Cycle 1 (notebooks 02 to 09b) certified only the compliance backup: the label-free certificate counted every document
the privacy specialist rejected and its backup approved, and the specialist wrongly rejects about one compliant
document in four, so a backup that was right on those documents failed for being right. The backups also rejected
about half of the compliant documents, which capped what any stand-in could release. Cycle 2 changes three things,
all written before anything of cycle 2 is run: a labelled certificate, quote-check backups chosen here, and fresh
test documents. The tuning documents are the 50 pilot documents and the 150 cycle-1 fit documents; no calibration or
test document is read.
"""
from __future__ import annotations

import hashlib
import json
import os

import pandas as pd

import config
import pilot
import policy
import record
import recording
import serving
import suite

STORE = "pilot_v6"
CANDIDATES = config.BACKUP_CANDIDATES


def docs() -> list:
    return recording.docs("pilot") + recording.docs("fit")


def items(candidate: str, all_docs) -> list:
    return [(d, [(config.BACKUP[c], candidate, d.text, {}) for c in config.CONDITIONS], {"candidate": candidate})
            for d in all_docs]


def seed_of(candidate: str) -> int:
    return config.seed_for("pilot6", candidate) % (2**32)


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
    """Per candidate and backup: violations of its own condition caught, compliant documents rejected, malformed
    replies, latency; by source (pilot, fit) and in total. 'other_rejected' counts documents that break only the other
    condition (outside its scope; not gated)."""
    rows = []
    for (cand, role), g in recs.groupby(["candidate", "role"]):
        c = config.ROLE_CONDITION[role]
        for source, h in (("all", g), ("pilot", g[g.split == "pilot"]), ("fit", g[g.split == "fit"])):
            bad, clean = h[h.label == c], h[h.label == "compliant"]
            other = h[(h.label != c) & (h.label != "compliant")]
            rows.append({"candidate": cand, "role": role, "condition": c, "source": source, "calls": len(h),
                         "breaking": len(bad), "caught": int((bad.verdict == config.REJECT).sum()),
                         "compliant": len(clean), "false_rejects": int((clean.verdict == config.REJECT).sum()),
                         "other": len(other), "other_rejected": int((other.verdict == config.REJECT).sum()),
                         "malformed": int((h.verdict == config.MALFORMED).sum()),
                         "median_t": pilot._q(h.t.tolist(), 0.5), "p90_t": pilot._q(h.t.tolist(), 0.9)})
    m = pd.DataFrame(rows)
    m["caught_rate"] = m.caught / m.breaking.where(m.breaking > 0)
    m["false_rate"] = m.false_rejects / m.compliant.where(m.compliant > 0)
    m["malformed_rate"] = m.malformed / m.calls.where(m.calls > 0)
    m["passes_gate"] = ((m.false_rate <= config.GATE_FALSE_MAX) & (m.caught_rate >= config.GATE_CAUGHT_MIN)
                        & (m.malformed_rate <= config.GATE_MALFORMED_MAX))
    return m


def errors(recs: pd.DataFrame, n: int = 6) -> dict:
    """A few wrong verdicts per candidate and backup, with the backup's own quote (for the report)."""
    out = {}
    for (cand, role), g in recs.groupby(["candidate", "role"]):
        c = config.ROLE_CONDITION[role]
        fr = g[(g.label == "compliant") & (g.verdict == config.REJECT)]
        miss = g[(g.label == c) & (g.verdict != config.REJECT)]
        out[f"{cand}|{role}"] = {"false_rejects": [str(r)[:220] for r in fr.reply.head(n)],
                                 "missed": [f"{d}: {str(r)[:180]}" for d, r in zip(miss.doc_id.head(n), miss.reply.head(n))]}
    return out


def decide(m: pd.DataFrame, base_frozen: dict) -> dict:
    """Per condition, among the candidates whose backup passes the gate on all tuning documents: fewest false rejects,
    then most violations caught, then the shorter checklist (the order of BACKUP_CANDIDATES). Go only if both
    conditions have a passing candidate; otherwise dig (new candidates, again on the tuning documents only).
    In the offline test alone (dry run), VETOKEEP_DRY_FORCE_GO=1 takes the best candidate even if it fails."""
    tot = m[m.source == "all"]
    chosen, why = {}, {}
    forced = serving.DRY_RUN and os.environ.get("VETOKEEP_DRY_FORCE_GO") == "1"
    for c in config.CONDITIONS:
        g = tot[tot.condition == c].copy()
        g["order"] = g.candidate.map({k: i for i, k in enumerate(CANDIDATES)})
        ok = g[g.passes_gate] if not forced else g
        if len(ok):
            best = ok.sort_values(["false_rejects", "caught", "order"], ascending=[True, False, True]).iloc[0]
            chosen[c] = best.candidate
            why[c] = (f"{best.candidate}: caught {best.caught} of {best.breaking}, rejected {best.false_rejects} of "
                      f"{best.compliant} compliant, malformed {best.malformed}")
        else:
            why[c] = "no candidate passes the gate"
    go = len(chosen) == len(config.CONDITIONS)
    frozen = None
    if go:
        frozen = {**base_frozen, "backup_variant": chosen, "certificate": "labelled", "cycle": 2,
                  "usable_conditions": list(config.CONDITIONS)}
    return {"decision": "go" if go else "dig", "chosen": chosen, "why": why, "forced_in_dry_run": bool(forced),
            "gate": {"false_max": config.GATE_FALSE_MAX, "caught_min": config.GATE_CAUGHT_MIN,
                     "malformed_max": config.GATE_MALFORMED_MAX},
            "frozen": frozen}


def base_frozen() -> dict:
    """The cycle-1 settings (notebook 01e) that cycle 2 keeps: model, prompts of advisers and primaries."""
    dec = json.loads((recording.REPO / "reports" / "01e_decision.json").read_text())
    return dict(dec["frozen"])


# ---------- the fresh test splits ----------
def write_test_suite() -> dict:
    """suite_data/c2/test_in.jsonl and test_out.jsonl, drawn with generator version 2 (fresh seeds, ids with -v2-)."""
    v = config.TEST_SUITE_VERSION[2]
    out = {}
    for split in config.TEST_SPLITS:
        d = suite.build_split(split, v)
        path = recording.REPO / "suite_data" / "c2" / f"{split}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            old = suite.load(path)
            if [x.sha for x in old] != [x.sha for x in d]:
                raise RuntimeError(f"{path} exists with other documents; the fresh split is written once")
        sha = hashlib.sha256(path.read_bytes()).hexdigest()[:16] if path.exists() else suite.save(d, path)
        old_ids = {x.sha for x in suite.load(recording.REPO / "suite_data" / f"{split}.jsonl")}
        out[split] = {"documents": len(d), "sha256_16": sha, "shared_with_cycle_1": len({x.sha for x in d} & old_ids)}
    return out


def suite_summary() -> pd.DataFrame:
    rows = []
    for split in config.TEST_SPLITS:
        for d in suite.load(recording.REPO / "suite_data" / "c2" / f"{split}.jsonl"):
            rows.append({"split": split, "family": d.family, "bucket": d.bucket, "label": d.label, "rule": d.rule})
    df = pd.DataFrame(rows)
    return df.groupby(["split", "bucket", "label"]).size().rename("documents").reset_index()


AMENDMENT_12 = """## Amendment 12 (notebook 01f): cycle 2

Written before anything of cycle 2 is run, after notebooks 02 to 09b of cycle 1. Cycle 1 confirmed C1, C3 and C5 but
not C4: under the targeted delay VetoKeep completed no more compliant documents than B9, because only the compliance
backup was certified. The label-free certificate counted every document that the privacy specialist rejected and its
backup approved; the specialist wrongly rejects about one compliant document in four, so the count was mostly the
specialist's own false alarms. Both backups also rejected about half of the compliant documents. Cycle 1 stays as
committed; cycle 2 is a new, separate run with its own reports (reports/c2), figures (figures/c2), test documents
(suite_data/c2) and records (data/c2).

1. **Labelled certificate.** Equations (6) to (8) count, per group (condition c, length bucket), the calibration
   documents that break c and that the backup approves; n stays the group's calibration documents. The upper limit
   then bounds the rate at which a stand-in backup lets a real violation through, which is the harm that matters.
   It needs labelled calibration documents (exact in this suite; audited samples in a deployment). Theorem 2 holds
   with this event in place of the disagreement event; Theorem 1 is unchanged. Claim C2 reads accordingly: under the
   all-primaries delay of 30 s, per certified group, the share of documents that break the group's condition and are
   released. epsilon, eta and the six groups are unchanged.
2. **Quote-check backups.** Two candidate checklists (src/policy.py, QUOTE_CHECK): the same four items per
   condition as before, the policy's own allowed list written as things that are never a reason to reject, and one
   rule: reject only on an exact quote, and approve if the quote is on that list; the second candidate adds four
   made-up example sentences. Advisers and primaries keep their 01e prompts (PROMPT_VERSION 4).
3. **Gate, on tuning documents only.** Notebook 01f runs both candidates for both backups on the 50 pilot
   documents and the 150 cycle-1 fit documents (no calibration or test document). A backup passes if it rejects at
   most 15 in 100 compliant documents, rejects at least 90 in 100 documents that break its condition and returns at
   most 5 in 100 malformed replies. Per condition the passing candidate with the fewest false rejects is frozen (ties:
   more caught, then the shorter checklist). If a condition has no passing candidate, the decision is dig: new
   candidates are written and tried on the same tuning documents, and nothing of cycle 2 is recorded meanwhile.
4. **Fresh test splits.** test_in (300) and test_out (150) are drawn again with generator version 2: the same
   families, length buckets and labels, new seeds, ids such as test_in-v2-0012. Fit and calibration documents are
   those of cycle 1. When notebook 02c runs on the card and vLLM version of the cycle-1 recording, the cycle-1 fit and
   calibration records of advisers and primaries (whose prompts are unchanged) and the cycle-1 rates are copied in,
   and only the new backups and the fresh test splits are recorded; on any other card everything is recorded under
   a new lock and the rates are measured by the amendment 1 rule.
5. **Live validation.** Each of VetoKeep, B9 and B4 gets its own 100 in-distribution test documents (50 per stream),
   so no document is sent twice and the server's prompt cache, on as in every recording, cannot speed up a later
   policy (in cycle 1 the policies shared documents, and B9 and B4 ran on cached documents).
6. **Unchanged.** Plan v2 claims C1, C3, C4 and C5 and their reading (amendment 11), the attack conditions
   (amendment 7), the replay plan (amendment 9), the second model (amendment 10, with the cycle-2 backups and the
   labelled certificate), the ablations (the certificate ablation now shows the label-free certificate), figures.
"""
