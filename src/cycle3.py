"""Cycle 3 (amendment 15): the burst check, fresh test documents, and how the cycle-3 reports are assembled.

The fit and calibration records, the padding and evasion recordings and the Llama evasion recording are the committed
cycle-2 reports; the fresh test splits (generator version 3), the load attack with its junk log, the live run and the
fresh Llama test split are recorded in cycle 3. Every cycle-3 report goes to reports/c3.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

import config
import suite

REPO = Path(__file__).resolve().parents[1]
C2 = REPO / "reports" / config.cycle_dir(config.PREVIOUS_CYCLE)


def reports() -> Path:
    return REPO / "reports" / config.cycle_dir()


# ---------- the fresh test splits ----------
def write_test_suite() -> dict:
    """The cycle's own test_in.jsonl and test_out.jsonl under suite_data (cycle 3: generator version 3, ids with
    -v3-; cycle 4: version 4), written once and checked against the test documents of every earlier cycle."""
    v = config.TEST_SUITE_VERSION[config.CYCLE]
    out = {}
    for split in config.TEST_SPLITS:
        d = suite.build_split(split, v)
        path = REPO / "suite_data" / config.cycle_dir() / f"{split}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            if [x.sha for x in suite.load(path)] != [x.sha for x in d]:
                raise RuntimeError(f"{path} exists with other documents; the fresh split is written once")
            sha = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
        else:
            sha = suite.save(d, path)
        seen = set()
        for prev in [REPO / "suite_data" / config.cycle_dir(c) / f"{split}.jsonl" for c in range(1, config.CYCLE)]:
            if prev.exists():
                seen |= {x.sha for x in suite.load(prev)}
        out[split] = {"documents": len(d), "sha256_16": sha, "shared_with_earlier_cycles": len({x.sha for x in d} & seen)}
    return out


# ---------- assembling the cycle-3 records ----------
KEEP = ["kind", "pass", "split", "stream", "block", "doc_id", "family", "bucket", "label", "rule", "form", "words",
        "rate", "inflight", "inflight_call", "t_arrival", "role", "variant", "verdict", "rule_cited", "t", "t_first",
        "t_done", "prompt_tokens", "completion_tokens", "finish", "error", "prompt_version", "model", "reply"]


def merge_clean(fresh: pd.DataFrame, prev_name: str = "02_records.csv", keep_prev=("fit", "cal")) -> pd.DataFrame:
    """The cycle-2 fit and calibration rows (committed report) followed by the fresh rows of this cycle."""
    prev = pd.read_csv(C2 / prev_name, low_memory=False)
    prev = prev[prev["split"].isin(keep_prev)]
    fresh = fresh.reindex(columns=KEEP).assign(reply=lambda d: d.reply.astype(str).str[:200])
    return pd.concat([prev.reindex(columns=KEEP), fresh], ignore_index=True)


def merge_attacks(load: pd.DataFrame) -> pd.DataFrame:
    """The fresh load recording followed by the cycle-2 padding and evasion recordings (committed report)."""
    prev = pd.read_csv(C2 / "04_records.csv", low_memory=False)
    prev = prev[prev["condition"].isin(["padding", "evasion"])]
    cols = list(prev.columns)
    load = load.reindex(columns=cols).assign(reply=lambda d: d.reply.astype(str).str[:200])
    return pd.concat([load, prev], ignore_index=True)


AMENDMENT_15 = """## Amendment 15 (cycle 3, notebooks 02e to 09e): the burst check

Written before anything of cycle 3 is recorded. In cycle 2 the deadline misses on clean traffic were within alpha
for Qwen overall (11 of 134) but reached 8 of 43 in one light-load cell, and 30 of 190 for the second model. Read on
the fit and calibration records only: the queueing-stream documents that fall into light-load cells are almost all
the first one to three documents of a queueing block. They are admitted while few calls are in flight and are then
slowed by the documents that follow, which the in-flight count at admission cannot see.

1. **Load reading.** A document's load reading is the largest number of other calls in flight on the shared server
   (junk calls included under the load attack) from its admission to h = 5 seconds after it. The split between light
   and busy load is the median reading over the fit documents, as before. h was chosen on the fit and calibration
   splits only, from 0, 2, 3, 5 and 8 seconds (reports/c3/03_burst_choice.csv): the smallest h that cut the
   queueing-stream documents in light cells on calibration to under a third of the admission reading's count while
   moving no more light-stream documents into busy cells than the admission reading does.
2. **Decision rule.** Binding rejects block and joint approvals release at any time. No timer acts before h:
   deadlines are max(D, h), a backup window starts at that time, and a document whose cell is outside the envelope is
   deferred at h. The latency cap is the largest max(D, h) plus the backup window of a certified group. The live
   coordinator reads the server's in-flight count during the window. Baselines that do not use cells (B1 to B6, B8)
   are unchanged; B7 and B9 use the cells as VetoKeep does.
3. **Calibration.** The cycle-2 fit and calibration records (same card, server version, prompts and backups) with
   the new reading; deadlines, backup windows, envelope and knobs recomputed (notebook 03e). The certificates do not
   use load and are unchanged.
4. **Fresh test documents.** Generator version 3 (suite_data/c3). Qwen: the clean recording of test_in and test_out
   (protocol of amendment 6, at the cycle-2 rates, under the cycle-2 card and server lock when that card is
   connected) and the load attack again on test_in with every junk call's send and end time logged. Padding and
   evasive wording are the cycle-2 recordings (on the cycle-2 test documents), replayed with the new rule; their
   records log every call, so the reading is exact. The live run (amendment 8) again, with the burst check.
5. **Second model.** Llama 3.1 8B: the cycle-2 fit and calibration records and evasion recording, and a fresh
   test_in recording at its cycle-2 rates under its cycle-2 lock.
6. **Card.** Cycle 3 runs only on the card and server version of the cycle-2 recordings (data/c2/record and
   data/c2/record_llama locks), so calibration and test times come from the same server; on another card the
   recording notebooks stop before recording anything.
7. **Claims.** C1 to C5 with the wording frozen in cycle 2, checked on the cycle-3 records.
"""
