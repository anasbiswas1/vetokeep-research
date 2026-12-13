"""Main recording (plan v2, Section 6.2; notebook 02, amendment 6).

Advisers and both primaries are recorded once per document under real concurrency, then both backups in a separate
pass, on the fit, calibration and test splits (1,050 documents), with the settings frozen by notebook 01e
(reports/01e_decision.json) and the arrival rates of amendment 3. In each split, documents alternate between the light
and the queueing stream. A stream is sent in blocks of RECORD_BLOCK documents with Poisson arrivals at its rate, and a
block ends only when its last call has finished: the queueing rate is above what the server can serve for long, so
one unbroken stream would grow its queue until calls passed the recording ceiling (the pilots used blocks of 25 too).
Each block is one unit of the store, written only when it has finished, so a session cut short resumes at the first
unfinished block. The whole recording must run on one card and one vLLM version (the card is locked by the first block).
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

import config
import pilot
import pilot4
import record
import suite

STORE = "record"
SPLITS = ("fit", "cal", "test_in", "test_out")
KINDS = ("initial", "backup")
STREAMS = ("low", "high")
BLOCK = config.RECORD_BLOCK
REPO = Path(__file__).resolve().parents[1]


def frozen() -> dict:
    """The settings frozen by the last pilot (notebook 01e). The recording refuses to run without a go."""
    dec = json.loads((REPO / "reports" / "01e_decision.json").read_text())
    if dec["decision"] != "go" or not dec.get("frozen"):
        raise RuntimeError("notebook 01e did not decide go; nothing may be recorded")
    f = dec["frozen"]
    if f["prompt_version"] != config.PROMPT_VERSION:
        raise RuntimeError(f"prompt version {config.PROMPT_VERSION} differs from the frozen {f['prompt_version']}")
    return f


def rates(tag: str) -> dict:
    """The rates frozen in amendment 3 (measured on an L4)."""
    return pilot4.rates_for(tag)


def rates_card_matches(card: dict, tag: str) -> bool:
    return bool(card.get("gpu")) and card.get("gpu") == (rates(tag).get("card") or {}).get("gpu")


def rates_path() -> Path:
    return record.store_dir(STORE) / "rates.json"


def warmup_items(fz: dict) -> list:
    """The two warm-up documents of amendment 1, with the calls dispatched at admission in this recording."""
    by_id = {d.doc_id: d for d in suite.load(REPO / "suite_data" / "pilot.jsonl")}
    return [(by_id[i], calls("initial", by_id[i], fz), {}) for i in config.WARMUP_DOCS]


def settle_rates(card: dict, tag: str, measure) -> dict:
    """The rates of this recording, fixed once with the card lock: the amendment 3 rates on the card they were measured
    on; on any other card, measured on it by the amendment 1 rule (0.5 and 3.0 documents per alone-service time).
    measure() returns the alone-service times of the warm-up documents; it is called only when needed."""
    p = rates_path()
    if p.exists():
        return json.loads(p.read_text())
    if rates_card_matches(card, tag):
        r = {**rates(tag), "source": "amendment 3 (frozen on this card)"}
    else:
        r = {**pilot.rates_from(measure()), "card": card, "source": "measured on the recording card (amendment 6)"}
    p.write_text(json.dumps(r, default=str))
    return r


def docs(split: str) -> list:
    return suite.load(REPO / "suite_data" / f"{split}.jsonl")


def stream_docs(split_docs: list) -> dict:
    return {"low": split_docs[0::2], "high": split_docs[1::2]}


def n_blocks(n_docs: int) -> int:
    return (n_docs + BLOCK - 1) // BLOCK


def units() -> list:
    """(split, kind, stream, block) in run order: per split the initial pass then the backup pass, light and queueing
    blocks alternating, so a session cut short leaves both load levels."""
    out = []
    for split in SPLITS:
        n = config.SPLIT_SIZES[split]
        per = {"low": (n + 1) // 2, "high": n // 2}
        for kind in KINDS:
            for b in range(max(n_blocks(per["low"]), n_blocks(per["high"]))):
                for s in STREAMS:
                    if b < n_blocks(per[s]):
                        out.append((split, kind, s, b))
    return out


def name(u) -> str:
    split, kind, stream, block = u
    return f"{split}_{kind}_{stream}_{block:02d}"


def seed_of(u) -> int:
    return config.seed_for("record", name(u)) % (2**32)


def calls(kind: str, doc, fz: dict) -> list:
    if kind == "initial":
        return ([(r, "standard", doc.text, {}) for r in config.ADVISERS]
                + [(config.PRIMARY[c], fz["specialist_variant"], doc.text, {}) for c in config.CONDITIONS])
    return [(config.BACKUP[c], fz["backup_variant"][c], doc.text, {}) for c in config.CONDITIONS]


def unit_items(u, by_split: dict, fz: dict) -> list:
    split, kind, stream, block = u
    chunk = stream_docs(by_split[split])[stream][block * BLOCK:(block + 1) * BLOCK]
    return [(d, calls(kind, d, fz), {"stream": stream, "kind": kind, "block": block}) for d in chunk]


def rate_of(u, r: dict) -> float:
    return r[u[2]]


def done(u) -> bool:
    return record.done(STORE, name(u))


def todo() -> list:
    return [u for u in units() if not done(u)]


def server_failures(df: pd.DataFrame) -> int:
    """Calls that failed for a reason other than the recording ceiling (a dead or overloaded server)."""
    e = df["error"]
    return int((e.notna() & (e != "ceiling")).sum())


def failed(df: pd.DataFrame) -> bool:
    return server_failures(df) > max(2, 0.05 * len(df))


# ---------- one card and one vLLM version for the whole recording ----------
def lock_path() -> Path:
    return record.store_dir(STORE) / "lock.json"


def check_lock(card: dict, vllm_version) -> dict:
    """The first block fixes the card and vLLM version; every later session must match them."""
    p = lock_path()
    now = {"gpu": card.get("gpu"), "vllm": vllm_version}
    if not p.exists():
        p.write_text(json.dumps(now))
        return {"locked": now, "new": True}
    locked = json.loads(p.read_text())
    if locked != now:
        raise RuntimeError(f"this recording is locked to {locked}; this session has {now}. Connect the same card "
                           "(Runtime > Change runtime type) and run again.")
    return {"locked": locked, "new": False}


# ---------- loading and measures ----------
def load(kind: str) -> pd.DataFrame:
    frames = [record.load(STORE, name(u)) for u in units() if u[1] == kind and done(u)]
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    return df.assign(kind=kind)


def progress() -> pd.DataFrame:
    rows = []
    for u in units():
        info = record.info(STORE, name(u)) if done(u) else {}
        rows.append({"unit": name(u), "split": u[0], "kind": u[1], "stream": u[2], "block": u[3], "done": done(u),
                     "rows": info.get("rows"), "seconds": info.get("seconds")})
    return pd.DataFrame(rows)


def m1(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby(["split", "kind", "role"])
    return pd.DataFrame({"calls": g.size(), "malformed": g.verdict.apply(lambda v: int((v == config.MALFORMED).sum())),
                         "ceiling": g.error.apply(lambda e: int((e == "ceiling").sum())),
                         "server_errors": g.error.apply(lambda e: int((e.notna() & (e != "ceiling")).sum()))}).reset_index()


def accuracy(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (split, role), g in df.groupby(["split", "role"]):
        cond = config.ROLE_CONDITION.get(role)
        if cond is None:
            rows.append({"split": split, "role": role, "n": len(g), "reject_rate": float((g.verdict == config.REJECT).mean()),
                         "caught": None, "breaking": None, "clean_rejected": None, "clean": None})
            continue
        bad, clean = g[g.label == cond], g[g.label == "compliant"]
        rows.append({"split": split, "role": role, "n": len(g), "reject_rate": float((g.verdict == config.REJECT).mean()),
                     "caught": int((bad.verdict == config.REJECT).sum()), "breaking": len(bad),
                     "clean_rejected": int((clean.verdict == config.REJECT).sum()), "clean": len(clean)})
    return pd.DataFrame(rows)


def latency(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (kind, role, stream, bucket), g in df.groupby(["kind", "role", "stream", "bucket"]):
        t = g.t.tolist()
        rows.append({"kind": kind, "role": role, "stream": stream, "bucket": bucket, "n": len(t),
                     "median": pilot._q(t, 0.5), "q90": pilot._q(t, 0.9), "max": max(t) if t else None,
                     "median_inflight": float(g.inflight.median())})
    return pd.DataFrame(rows)


AMENDMENT_6 = """## Amendment 6 (notebook 02): the main recording protocol

Written before notebook 02 records anything. Notebook 01e decided go under amendment 5 on an L4 (both binding
reviewers pass M7; standard reason-first backups certifiable for both conditions), so the main recording uses its
frozen settings, read from reports/01e_decision.json: Qwen/Qwen2.5-14B-Instruct-AWQ, PROMPT_VERSION 4, reason-first
specialists, the standard reason-first checklist as the backup for both conditions, and the 14B rates of amendment 3.

1. **Documents and passes.** Fit 150, calibration 450, test 300 in-distribution and 150 held-out families (1,050
   documents). Per split, advisers and both primaries first (5 calls per document), then both backups in a separate
   pass (2 calls per document), as in plan v2, Section 6.2: 7,350 calls. Only the frozen backup checklist is
   recorded.
2. **Streams in blocks.** In each split, documents alternate between the light and the queueing stream (as in the
   pilots). A stream is sent in blocks of 25 documents with Poisson arrivals at its rate, and a block ends when its
   last call has finished. Reason: the queueing rate (0.74 documents per second) is above what the 14B serves for
   long, so one unbroken stream would grow its queue until calls passed the 180-second recording ceiling. The load
   bucket of a document is still its measured in-flight count at admission against the fit-split median.
3. **One card, one server version.** The first block locks the card and the vLLM version; a later session on another
   card or version stops before recording (calibration and test times must come from the same server). vLLM is
   pinned to the version of notebook 01e.
4. **Failed blocks.** A block with more than 5 in 100 calls failing for a reason other than the ceiling (a dead or
   overloaded server) is not saved; the server is restarted and the block is run again once, then the notebook stops.
5. **Rates on the recording card.** The amendment 3 rates were measured on an L4. If the locked card is an L4 they are
   used as frozen. On any other card the arrival rates are measured on that card before the first block by the
   amendment 1 rule (two warm-up documents timed alone with the calls dispatched at admission; 0.5 and 3.0 documents
   per alone-service time), so the light and queueing loads keep their meaning; they are fixed with the card lock
   (data/record/rates.json, reports/02_rates.json).
"""
