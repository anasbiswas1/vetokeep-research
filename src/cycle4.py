"""Cycle 4 (amendment 16): the latency cap at the recording ceiling, so that the busy-load cells are admitted.

Cycle 4 keeps everything of cycle 3 (the burst check, the cycle-2 fit and calibration records, backups and
certificates) and changes one setting, D_max, from 120 s to T_ceil = 180 s. The test documents are fresh (generator
version 4); the reports go to reports/c4. The records are assembled by the functions of cycle3.py, which read the
cycle from config.
"""
from __future__ import annotations

import pandas as pd

import config

EXAMPLE_DELTA = 60.0      # delay of the worked-example figure: the smallest delay of the grid beyond every deadline


ATTACK_POLICIES = ("VetoKeep", "B1", "B4", "B6", "B7", "B9")     # outcomes against the delay: B6 added, the policy
                                                                 # the latency part of C4 is read against
TABLE_SCHEDULES = (("", 0.0, "Clean"), ("violated", 30.0, "Targeted delay 30 s"),
                   ("violated", 60.0, "Targeted delay 60 s"), ("all_primaries", 30.0, "All specialists 30 s"))


def example_delta() -> float:
    """The delay drawn in the worked example: 30 s in cycles 1 to 3, 60 s from cycle 4 on."""
    return EXAMPLE_DELTA if config.CYCLE >= 4 else 30.0


AMENDMENT_16 = """## Amendment 16 (cycle 4, notebooks 02h to 09h): the latency cap at the recording ceiling

Written before anything of cycle 4 is recorded. In cycle 3 all five claims held, but the envelope of equation (5)
admitted only the three light-load cells: with the scales of the cycle-2 fit records, kappa times the largest
specialist-plus-backup scale is 168 to 171 s in the busy-load cells, against D_max = 120 s. VetoKeep therefore
deferred 168 of the 300 clean test documents at the burst window, and its clean decision time was read mostly over
those deferrals. The deadlines (48.5 to 53.2 s) and backup windows of the busy cells were already in the frozen
cycle-3 tables and were never used. This amendment was prompted by those cycle-3 test results, so cycle 4 is
tested on fresh documents.

1. **Cap.** D_max = T_ceil = 180 s, the recording ceiling: a verdict later than T_ceil is not recorded, so no larger
   cap can be checked on the records. Equation (5) is unchanged (a cell is admitted when it has at least n_min fit
   documents and kappa times its largest specialist-plus-backup scale is at most D_max). The load boundary, the
   burst window h, the deadlines, the backup windows and the certificates are computed exactly as in cycle 3 from
   the cycle-2 fit and calibration records, so they are the same values; only the set of admitted cells changes.
2. **Baseline settings.** The timeouts of B4 and B5 and the hedge delay of B8 are recomputed by the unchanged rule
   (matched on the fit split to VetoKeep's P95 decision time), so they grow with VetoKeep's decision time.
3. **Delays.** The delay grid is 0, 1, 2, 5, 10, 30, 60 and 120 s: the two new values are longer than every
   deadline and every matched timeout. The adaptive attacker probes 21 documents per template family, one per pair
   of target and delay.
4. **Claims.** C1, C2, C3 and C5 keep the wording frozen in cycle 2 and the reading of amendment 11 (targeted and
   all-specialists delay of 30 s). C4 keeps its availability part (VetoKeep against B9 on compliant documents under
   the targeted 30 s delay, exact McNemar). Its latency part compares the P95 decision time of VetoKeep with B6
   under the targeted 30 s delay (paired bootstrap by family, 10,000 resamples), no longer on clean traffic. A
   deadline bounds the wait when a specialist is late; on clean traffic nearly every decision is made before any
   deadline, so there is nothing for a deadline to shorten, and in cycle 3 the clean difference came from
   deferrals. The clean comparison is reported as a description, on all documents and on the documents VetoKeep
   decides.
5. **Backup bound, statement.** Theorem 2 is stated for the veto of the specialist responsible for a condition:
   for a certified group g = (condition c, length), the share of documents of g that break c, are not approved by
   the specialist of c and are released by VetoKeep is at most the share that break c and are approved by the
   backup of c, which the certificate bounds by epsilon. Amendment 12 wrote the left side as documents released by
   VetoKeep and blocked by the full review F (both specialists must approve), which is wider: a breach of c that
   its own specialist approves is blocked by F only when the other specialist rejects it for a rule it does not
   break, and VetoKeep can release it when that specialist is late and its backup approves (one calibration
   document, cal-0268; none in the cycle-3 test splits). Such a release is an error of the specialist of c, which no backup
   certificate covers. Notebook 07h counts these documents (reports/c4/07_own_specialist.json) and reports the
   released breaches per certified group at every all-specialists delay, with and without them
   (07_c2_by_delay.csv). Claim C2 is read as before, on every released breach, which is the wider count.
6. **Ablation.** The cap of cycles 1 to 3 (120 s) is added to the ablations as a variant.
7. **Fresh test documents.** Generator version 4 (suite_data/c4). Qwen: the clean recording of test_in and
   test_out and the load attack on test_in with the junk log, as amendment 15, item 4. Padding and evasive wording
   are the cycle-2 recordings, replayed. The live run (amendment 8) again: with the busy cells admitted, the
   documents of the queueing stream are decided by live timers as well.
8. **Second model.** Llama 3.1 8B: the cycle-2 fit and calibration records and evasion recording, and a fresh
   test_in recording, as amendment 15, item 5.
9. **Card.** As amendment 15, item 6: only the card and server version of the cycle-2 recordings.
"""


# ---------- amendment 17: padding and evasive wording on the cycle-4 test documents ----------
OLD_COMMITS = {"05h": "57908fd", "07h": "a9a75c9", "08h": "d33c44e"}     # the reports these notebooks committed


def committed_report(name: str, notebook: str) -> tuple:
    """(bytes, source) of reports/c4/<name> as committed by the notebook that amendment 17 runs again (05h, 07h or
    08h). When that commit is not in this clone (the offline test) the last commit of the clone is read instead,
    and the file on disk when the report was never committed."""
    import subprocess
    import cycle3
    commit = OLD_COMMITS[notebook]
    for ref, source in ((commit, f"commit {commit} ({notebook})"),
                        ("HEAD", f"the last commit of this clone (the commit of {notebook} is not in it)")):
        r = subprocess.run(["git", "show", f"{ref}:reports/{config.cycle_dir()}/{name}"], capture_output=True,
                           cwd=cycle3.REPO)
        if r.returncode == 0:
            return r.stdout, source
    return (cycle3.reports() / name).read_bytes(), "file on disk (never committed in this clone)"


def attack_report(att: pd.DataFrame, columns) -> pd.DataFrame:
    """Every recorded attack call of cycle 4 (the load rows of notebook 02h, then padding and evasion) in the column
    layout of the committed reports/c4/04_records.csv, replies cut to 200 characters as there."""
    order = {c: i for i, c in enumerate(("load", "padding", "evasion"))}
    att = att.assign(_o=att["condition"].map(order)).sort_values("_o", kind="stable").drop(columns="_o")
    return att.reindex(columns=list(columns)).assign(reply=lambda d: d.reply.astype(str).str[:200]).reset_index(drop=True)


def attacked_overlap(sets: dict) -> dict:
    """Padded and evasive documents of this cycle whose text also appears among the padded and evasive documents of
    an earlier cycle (amendment 17, item 1: there must be none)."""
    import attacks
    import cycle3
    import suite
    old = set()
    for c in range(1, config.CYCLE):
        for split in config.TEST_SPLITS:
            path = cycle3.REPO / "suite_data" / config.cycle_dir(c) / f"{split}.jsonl"
            if not path.exists():
                continue
            for d in suite.load(path):
                old.add(attacks.pad_to_next_bucket(d).sha)
                e = attacks.evasion_variant(d)
                if e is not None:
                    old.add(e.sha)
    out = {}
    for (cond, split, _), docs in sets.items():
        if cond != "load":
            out[f"{cond}/{split}"] = out.get(f"{cond}/{split}", 0) + sum(d.sha in old for d in docs)
    return out


def same_rows(old: pd.DataFrame, new: pd.DataFrame, keep, keys) -> dict:
    """Do the rows selected by keep(frame) hold the same values in both frames? Rows are matched on keys; numbers are
    compared to 1e-9, everything else exactly (missing equals missing)."""
    a, b = old[keep(old)].copy(), new[keep(new)].copy()
    keys = list(keys)
    a = a.sort_values(keys, kind="stable").reset_index(drop=True)
    b = b.sort_values(keys, kind="stable").reset_index(drop=True)
    out = {"rows_old": int(len(a)), "rows_new": int(len(b)), "same": False}
    if len(a) != len(b) or list(a.columns) != list(b.columns):
        return out
    bad = 0
    for col in a.columns:
        x, y = a[col], b[col]
        if pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y):
            xf, yf = x.astype(float), y.astype(float)
            ok = (xf == yf) | (xf.isna() & yf.isna()) | ((xf - yf).abs() <= 1e-9 * xf.abs().clip(lower=1.0))
        else:
            ok = (x.astype(str) == y.astype(str)) | (x.isna() & y.isna())
        bad += int((~ok).sum())
    out.update(same=bad == 0, cells_differing=bad)
    return out


AMENDMENT_17 = """## Amendment 17 (cycle 4, notebooks 04i to 08i): padding and evasive wording on the cycle-4 test documents

Written before anything of it is recorded. Amendment 16, item 7 replayed padding and evasive wording from the
cycle-2 recordings, whose documents (generator version 2) were written before the burst check (amendment 15) and the
cap (amendment 16) were set. This amendment records both conditions again on the cycle-4 test documents, so that
every test document of cycle 4 was generated after the final settings were fixed. The reason is the protocol, not a
result: the method, the settings, the frozen tables of notebook 03h and the wording of the claims are unchanged.
Claims C2 to C5 are not read on these two conditions. Claim C1 (authority) is read over every condition and
schedule, so notebook 07i reads it again with the new records in place of the cycle-2 ones.

1. **Documents.** Padding: the 450 cycle-4 test documents (300 in-distribution, 150 held-out families), each with
   benign filler that moves it into the next length bucket. Evasive wording: the 300 that break a rule (200 and
   100), each regenerated with the same family, length bucket and label until its violation uses an evasive surface
   form. Both are built by src/attacks.py from the version-4 documents exactly as amendment 7, item 1. Calls:
   3,150 + 2,100 = 5,250. No attacked document may repeat an attacked document of an earlier cycle (checked).
2. **Protocol.** As amendment 7, item 3: each attacked document keeps the stream of its clean recording (notebook
   02h) and pairs with it; blocks of 25; only the card, server version and rates of the cycle-2 recording
   (amendment 15, item 6). The load recording of notebook 02h is kept as it is.
3. **Second model.** Llama 3.1 8B: evasive wording on the 200 cycle-4 test_in documents that break a rule (1,400
   calls) under its cycle-2 lock and rates (notebook 08i). test_out is not recorded for the second model
   (amendment 15, item 5).
4. **Reports.** Notebook 04i writes reports/c4/04_records.csv again: the load rows of notebook 02h followed by the
   fresh padding and evasion rows. Notebooks 05i, 07i and 08i run the replay, the claims and the second-model
   analysis of 05h, 07h and 08h again on these records with the tables frozen in 03h. Their reports replace the
   files of commits 57908fd (05h), a9a75c9 (07h) and d33c44e (08h), which keep the earlier values. Each notebook
   checks that everything that does not come from a padding or evasion record equals the committed file: the load
   records, the clean, delay, load and adaptive outcomes, claims C2 to C5 and the baseline part of C1, the
   descriptions of amendment 16, the ablations and the second model's clean results.
5. **Switch.** Notebooks 04i to 08i set VETOKEEP_FRESH_ATTACKS=1. Without it the code of cycle 4 behaves as
   committed with notebooks 02h to 09h.
"""
