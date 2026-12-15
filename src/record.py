"""Recording passes under real concurrency (plan v2, Section 6.2).

A pass sends documents as a Poisson stream at a fixed rate; at each arrival every call of that document is sent at
once. One row is kept per call with its times from its own dispatch, the in-flight count when the document arrived
and when the call was sent, and the parsed verdict. A pass is written only when it has finished, under a marker, so
a pass cut by a disconnect is run again from its start (its load would otherwise not be the planned one).
"""
from __future__ import annotations

import asyncio
import json
import math
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

import config
import policy
import serving


def arrivals(n: int, rate: float, seed: int) -> list:
    """Poisson arrival times (seconds from the start of the pass); the first document arrives at 0."""
    rng = random.Random(seed)
    t, out = 0.0, []
    for i in range(n):
        out.append(t)
        t += rng.expovariate(rate)
    return out


class _Counter:
    def __init__(self):
        self.n = 0


async def _one(streamer, role, variant, text, meta, counter, rows):
    inflight_call = counter.n
    counter.n += 1
    try:
        r = await streamer.call(policy.messages(role, text, variant), config.MAX_NEW_TOKENS)
    finally:
        counter.n -= 1
    if r["error"] is None:
        p = policy.parse(r["text"])
    elif r["t_verdict"] < math.inf:          # the verdict field was complete before the ceiling; only the reason was cut
        p = {"verdict": policy.stream_verdict(r["text"]), "rule": "", "evidence": ""}
    else:
        p = {"verdict": config.MALFORMED, "rule": "", "evidence": ""}
    if min(r["t_verdict"], r["t_done"]) < math.inf:   # amendment 14: the notice check of the compliance backup;
        p = policy.with_scan(variant, text, p)         # its reject counts when the LLM part answers
    if p["verdict"] == config.MALFORMED:
        t = math.inf
    else:                                     # a verdict the stream pattern missed counts at the end of the reply
        t = r["t_verdict"] if r["t_verdict"] < math.inf else r["t_done"]
    words = config.word_count(text)
    rows.append({**meta, "role": role, "variant": variant, "words": words, "bucket": config.length_bucket(words),
                 "inflight_call": inflight_call, "verdict": p["verdict"], "rule_cited": p["rule"],
                 "evidence_cited": p["evidence"][:300], "t": t, "t_first": r["t_first"], "t_done": r["t_done"],
                 "prompt_tokens": r["prompt_tokens"], "completion_tokens": r["completion_tokens"],
                 "finish": r["finish"], "error": r["error"], "reply": r["text"][:600]})


async def _run(pass_name, items, rate, seed, tag, probe=None, t0=None):
    """items: list of (doc, calls, extra); calls: list of (role, variant, text, call_extra). Every call of an item is
    sent at the item's arrival. probe(), if given, returns extra fields read at each arrival (notebook 04: the junk
    requests in flight). t0, if given, is the block's clock start (cycle 3: shared with the junk log)."""
    streamer = serving.make_streamer(tag)
    counter, rows, tasks = _Counter(), [], []
    sched = arrivals(len(items), rate, seed)
    t0 = time.monotonic() if t0 is None else t0
    for (doc, calls, extra), at in zip(items, sched):
        delay = t0 + at - time.monotonic()
        if delay > 0:
            await asyncio.sleep(delay)
        meta = {"pass": pass_name, "doc_id": doc.doc_id, "split": doc.split, "family": doc.family,
                "label": doc.label, "rule": doc.rule, "form": doc.form, "rate": rate, "inflight": counter.n,
                "t_arrival": time.monotonic() - t0, **extra, **(probe() if probe else {})}
        for role, variant, text, call_extra in calls:
            tasks.append(asyncio.create_task(_one(streamer, role, variant, text, {**meta, **call_extra}, counter, rows)))
    await asyncio.gather(*tasks)
    return rows


def run_pass(pass_name, items, rate, seed, tag) -> pd.DataFrame:
    """Runs one pass on its own event loop in a worker thread (safe inside a notebook kernel)."""
    with ThreadPoolExecutor(1) as ex:
        rows = ex.submit(lambda: asyncio.run(_run(pass_name, items, rate, seed, tag))).result()
    return pd.DataFrame(rows).sort_values(["doc_id", "role", "variant"]).reset_index(drop=True)


async def _alone(items, tag):
    streamer = serving.make_streamer(tag)
    spans = []
    for doc, calls, _ in items:
        t0 = time.monotonic()
        await asyncio.gather(*[streamer.call(policy.messages(r, text, v), config.MAX_NEW_TOKENS)
                               for r, v, text, _ in calls])
        spans.append(time.monotonic() - t0)
    return spans


def alone_service_time(items, tag) -> list:
    """Seconds to finish every call of one document with nothing else in flight, per document."""
    with ThreadPoolExecutor(1) as ex:
        return ex.submit(lambda: asyncio.run(_alone(items, tag))).result()


# ---------- store ----------
def store_dir(name: str) -> Path:
    d = config.DATA_DIR / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def done(name: str, pass_name: str) -> bool:
    return (store_dir(name) / f"{pass_name}.done").exists()


def save(name: str, pass_name: str, df: pd.DataFrame, info: dict) -> None:
    d = store_dir(name)
    tmp = d / f"{pass_name}.jsonl.tmp"
    clean = [{k: (None if isinstance(v, float) and math.isinf(v) else v) for k, v in r.items()}
             for r in df.to_dict(orient="records")]               # infinity is stored as null and restored on load
    tmp.write_text("\n".join(json.dumps(r, default=str) for r in clean) + "\n")
    tmp.replace(d / f"{pass_name}.jsonl")
    (d / f"{pass_name}.done").write_text(json.dumps(info, default=str))


def load(name: str, pass_name: str) -> pd.DataFrame:
    p = store_dir(name) / f"{pass_name}.jsonl"
    df = pd.read_json(p, lines=True)
    for col in ("t", "t_first", "t_done"):
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(math.inf)
    return df


def info(name: str, pass_name: str) -> dict:
    return json.loads((store_dir(name) / f"{pass_name}.done").read_text())
