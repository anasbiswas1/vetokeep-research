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
import shutil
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


def decision_path() -> Path:
    """Cycle 1: notebook 01e. Cycle 2: the last backup pilot (01f, then 01g and on after a dig; amendments 12 and 13)."""
    if config.CYCLE == 1:
        return REPO / "reports" / "01e_decision.json"
    cyc = config.cycle_dir(2) if config.CYCLE >= 3 else config.cycle_dir()   # cycle 3 keeps the cycle-2 backups
    found = sorted((REPO / "reports" / cyc).glob("01?_decision.json"))
    return found[-1] if found else REPO / "reports" / cyc / "01f_decision.json"


def frozen() -> dict:
    """The settings frozen by the last pilot (01e; 01f or a later dig step in cycle 2). The recording refuses to run
    without a go."""
    dec = json.loads(decision_path().read_text())
    if dec["decision"] != "go" or not dec.get("frozen"):
        raise RuntimeError(f"{decision_path().name} did not decide go; nothing may be recorded")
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


def suite_path(split: str) -> Path:
    """Test splits come from the cycle's own folder (fresh documents in cycle 2); pilot, fit and calibration are shared.
    The further calibration breaches of amendment 20 (split calb) sit in the cycle-4 folder."""
    sub = config.cycle_dir() if split in config.TEST_SPLITS + (config.CALB_SPLIT,) else ""
    return REPO / "suite_data" / sub / f"{split}.jsonl"


def docs(split: str) -> list:
    return suite.load(suite_path(split))


def reuse_cycle1(card: dict, vllm_version) -> dict:
    """Cycle 2 only (amendment 12, item 4): when this session has the card and vLLM version of the cycle-1 recording,
    the cycle-1 lock, rates and fit and calibration blocks of the initial pass (advisers and primaries, whose prompts
    are unchanged) are copied into the cycle-2 store, so only the new backups and the fresh test splits are recorded.
    On any other card nothing is copied and everything is recorded under a new lock. Runs once, before the lock."""
    if config.CYCLE == 1:
        return {"reused": False, "why": "cycle 1"}
    dst = record.store_dir(STORE)
    if (dst / "lock.json").exists():                          # a later session: report what the first one did
        if (dst / "reuse.json").exists():
            return {**json.loads((dst / "reuse.json").read_text()), "why": "cycle-2 lock already set"}
        return {"reused": False, "why": "cycle-2 lock already set"}
    src = config.BASE_DATA_DIR / STORE
    if not (src / "lock.json").exists():
        return {"reused": False, "why": "no cycle-1 recording"}
    locked = json.loads((src / "lock.json").read_text())
    now = {"gpu": card.get("gpu"), "vllm": vllm_version}
    if locked != now:
        return {"reused": False, "why": f"cycle-1 card {locked} differs from this session {now}"}
    names = [name(u) for u in units() if u[0] in ("fit", "cal") and u[1] == "initial"]
    if not all((src / f"{n}.done").exists() for n in names):
        return {"reused": False, "why": "cycle-1 initial blocks incomplete"}
    for f in ("rates.json", *[f"{n}{ext}" for n in names for ext in (".jsonl", ".done")]):
        shutil.copyfile(src / f, dst / f)
    (dst / "lock.json").write_text(json.dumps(locked))
    info = {"reused": True, "blocks": len(names), "from": str(src), "lock": locked}
    (dst / "reuse.json").write_text(json.dumps(info))
    return info


def previous_lock(store: str = STORE, env_report: str = "02_env.json") -> dict | None:
    """The card and vLLM lock of the cycle-2 recording: its store's lock.json on Drive, else the committed env report."""
    p = config.BASE_DATA_DIR / config.cycle_dir(config.PREVIOUS_CYCLE) / store / "lock.json"
    if p.exists():
        return json.loads(p.read_text())
    r = REPO / "reports" / config.cycle_dir(config.PREVIOUS_CYCLE) / env_report
    return json.loads(r.read_text()).get("lock") if r.exists() else None


def previous_rates(store: str = STORE, rates_report: str = "02_rates.json") -> dict | None:
    p = config.BASE_DATA_DIR / config.cycle_dir(config.PREVIOUS_CYCLE) / store / "rates.json"
    if p.exists():
        return json.loads(p.read_text())
    r = REPO / "reports" / config.cycle_dir(config.PREVIOUS_CYCLE) / rates_report
    return json.loads(r.read_text()) if r.exists() else None


def reuse_previous(card: dict, vllm_version, store: str = STORE, env_report: str = "02_env.json",
                   rates_report: str = "02_rates.json") -> dict:
    """Cycle 3 only (amendment 15, item 3): when this session has the card and vLLM version of the cycle-2 recording,
    its lock and rates are taken over and only the fresh test splits are recorded; the fit and calibration records
    come from the committed cycle-2 report. On any other card everything is recorded under a new lock. Decided once,
    before the lock, and kept in the store (reuse.json)."""
    dst = record.store_dir(store)
    if (dst / "reuse.json").exists():
        return json.loads((dst / "reuse.json").read_text())
    if (dst / "lock.json").exists():
        info = {"reused": False, "why": "cycle-3 lock already set"}
    else:
        prev = previous_lock(store, env_report)
        now = {"gpu": card.get("gpu"), "vllm": vllm_version}
        rates_prev = previous_rates(store, rates_report)
        if prev is not None and prev == now and rates_prev is not None:
            (dst / "lock.json").write_text(json.dumps(prev))
            (dst / "rates.json").write_text(json.dumps({**rates_prev, "source": f"cycle 2 ({rates_report})"},
                                                       default=str))
            info = {"reused": True, "lock": prev}
        else:
            info = {"reused": False, "why": f"cycle-2 lock {prev} differs from this session {now}"}
    (dst / "reuse.json").write_text(json.dumps(info, default=str))
    return info


def reused(store: str = STORE) -> bool:
    p = record.store_dir(store) / "reuse.json"
    return config.CYCLE >= 3 and p.exists() and json.loads(p.read_text()).get("reused", False)


def stream_docs(split_docs: list) -> dict:
    return {"low": split_docs[0::2], "high": split_docs[1::2]}


def n_blocks(n_docs: int) -> int:
    return (n_docs + BLOCK - 1) // BLOCK


def units(splits=None) -> list:
    """(split, kind, stream, block) in run order: per split the initial pass then the backup pass, light and queueing
    blocks alternating, so a session cut short leaves both load levels. Cycle 3 with the cycle-2 card: the test splits
    only (amendment 15)."""
    if splits is None:
        splits = config.TEST_SPLITS if reused() else SPLITS
    out = []
    for split in splits:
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
