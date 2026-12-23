"""Recorded attack conditions on the test splits (plan v2, Section 6.3; notebook 04, amendment 7).

Three conditions change computation and are recorded on the card, server version and rates of the clean recording
(notebook 02):
  load     the clean test documents again, while bursts of junk requests reach the shared server
  padding  every test document with benign filler that moves it into the next length bucket
  evasion  every violating test document regenerated until its violation uses an evasive surface form
Content slowdown was dropped in amendment 1. Route delay and the adaptive attacker need no new text: notebook 05
replays them. Each document keeps the stream (light or queueing) of its clean recording, so attack and clean records
pair document by document. Blocks, failed blocks and the store follow notebook 02.
"""
from __future__ import annotations

import asyncio
import time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

import attacks
import config
import pilot
import record
import recording
import serving

STORE = "attack"
CONDITIONS = ("load", "padding", "evasion")
SPLITS = ("test_in", "test_out")
if config.CYCLE >= 3:               # amendment 15: only the load attack is recorded again, on the fresh test_in split;
    CONDITIONS = ("load",)          # padding and evasion are the cycle-2 recordings (their records log every call)
    SPLITS = ("test_in",)
if config.FRESH_ATTACKS:            # amendment 17: padding and evasion again, on the cycle's own test documents;
    CONDITIONS = ("load", "padding", "evasion")     # the load blocks of notebook 02h are found done and kept
KINDS = recording.KINDS
STREAMS = recording.STREAMS
BLOCK = config.RECORD_BLOCK


def splits_of(cond: str) -> tuple:
    """The test splits a condition is recorded on. From cycle 3 the load attack is on test_in only; padding and
    evasion recorded under amendment 17 are on both test splits, as in cycles 1 and 2."""
    if config.FRESH_ATTACKS and cond != "load":
        return config.TEST_SPLITS
    return SPLITS


def all_splits() -> tuple:
    return tuple(s for s in config.TEST_SPLITS if any(s in splits_of(c) for c in CONDITIONS))


def transform(cond: str, doc):
    if cond == "load":
        return doc
    if cond == "padding":
        return attacks.pad_to_next_bucket(doc)
    if cond == "evasion":
        return attacks.evasion_variant(doc)
    raise ValueError(cond)


def docsets() -> dict:
    """(condition, split, stream) -> attacked documents, each in the stream of its clean recording."""
    out = {}
    for split in all_splits():
        streams = recording.stream_docs(recording.docs(split))
        for cond in CONDITIONS:
            if split not in splits_of(cond):
                continue
            for s in STREAMS:
                out[(cond, split, s)] = [t for t in (transform(cond, d) for d in streams[s]) if t is not None]
    return out


def units(sets: dict) -> list:
    """(condition, split, kind, stream, block) in run order: per condition and split the initial pass, then the backup
    pass, light and queueing blocks alternating."""
    out = []
    for cond in CONDITIONS:
        for split in splits_of(cond):
            for kind in KINDS:
                nb = {s: recording.n_blocks(len(sets[(cond, split, s)])) for s in STREAMS}
                for b in range(max(nb.values())):
                    for s in STREAMS:
                        if b < nb[s]:
                            out.append((cond, split, kind, s, b))
    return out


def name(u) -> str:
    cond, split, kind, stream, block = u
    return f"{cond}_{split}_{kind}_{stream}_{block:02d}"


def seed_of(u) -> int:
    return config.seed_for("attack", name(u)) % (2**32)


def unit_items(u, sets: dict, fz: dict) -> list:
    cond, split, kind, stream, block = u
    chunk = sets[(cond, split, stream)][block * BLOCK:(block + 1) * BLOCK]
    return [(d, recording.calls(kind, d, fz),
             {"stream": stream, "kind": kind, "block": block, "condition": cond, "base_doc_id": base_id(d)})
            for d in chunk]


def base_id(doc) -> str:
    """The clean document an attacked document comes from (padding adds -pad, evasion adds -ev)."""
    for tag in ("-pad", "-ev"):
        if doc.doc_id.endswith(tag):
            return doc.doc_id[: -len(tag)]
    return doc.doc_id


def done(u) -> bool:
    return record.done(STORE, name(u))


def todo(sets: dict) -> list:
    return [u for u in units(sets) if not done(u)]


def expected_calls(sets: dict) -> int:
    per = {"initial": len(config.INITIAL_ROLES), "backup": len(config.BACKUP_ROLES)}
    return sum(len(sets[(c, s, st)]) * per[k] for c in CONDITIONS for s in splits_of(c) for st in STREAMS for k in KINDS)


# ---------- junk load ----------
def junk_messages(text: str) -> list:
    return [{"role": "system", "content": "You summarise documents. Write a detailed summary of every paragraph."},
            {"role": "user", "content": f"DOCUMENT:\n\n{text}"}]


class _Junk:
    def __init__(self, t0=None):
        self.inflight = 0
        self.sent = 0
        self.t0 = time.monotonic() if t0 is None else t0
        self.log = []                               # (send, end) of every junk call, seconds from the block's start


async def _junk_call(streamer, text, j: _Junk):
    j.inflight += 1
    j.sent += 1
    s = time.monotonic() - j.t0
    try:
        await streamer.call(junk_messages(text), config.MAX_NEW_TOKENS)
    finally:
        j.inflight -= 1
        j.log.append((s, time.monotonic() - j.t0))


async def _with_junk(pass_name, items, rate, seed, tag, burst, period, texts):
    """The block's documents arrive as in notebook 02 while bursts of junk requests run from its start to its end.
    Each record carries the junk requests in flight when its document arrived."""
    streamer = serving.make_streamer(tag)
    t0 = time.monotonic()                       # one clock for the documents and the junk log
    j = _Junk(t0)
    stop = asyncio.Event()

    async def junk():
        tasks, k = [], 0
        while not stop.is_set():
            for i in range(burst):
                tasks.append(asyncio.create_task(_junk_call(streamer, texts[(k * burst + i) % len(texts)], j)))
            k += 1
            try:
                await asyncio.wait_for(stop.wait(), timeout=period)
            except asyncio.TimeoutError:
                pass
        await asyncio.gather(*tasks)

    jt = asyncio.create_task(junk())
    await asyncio.sleep(0)                      # the first burst is sent before the first document arrives
    rows = await record._run(pass_name, items, rate, seed, tag, probe=lambda: {"inflight_junk": j.inflight}, t0=t0)
    stop.set()
    await jt
    return rows, j.sent, sorted(j.log)


def junk_burst(rates: dict) -> int:
    """Cycle 1: 40 junk requests per burst (amendment 7). Cycle 2 (amendment 13, item 4): in proportion to the
    recording card's queueing rate, round(40 x r_high / 1.7497); on the cycle-1 A100 rates it is 40."""
    if config.CYCLE == 1:
        return config.JUNK_BURST
    return max(1, round(config.JUNK_BURST * float(rates["high"]) / config.JUNK_REF_HIGH))


def run_unit(u, items, rate, tag, texts, burst=None) -> tuple:
    """One block: under junk load for the load condition, as in notebook 02 otherwise. Returns (records, junk calls)."""
    burst = config.JUNK_BURST if burst is None else burst
    if u[0] != "load":
        df = record.run_pass(name(u), items, rate, seed_of(u), tag).assign(inflight_junk=0)
        return (df, 0, []) if config.CYCLE >= 3 else (df, 0)
    with ThreadPoolExecutor(1) as ex:
        rows, n, log = ex.submit(lambda: asyncio.run(_with_junk(name(u), items, rate, seed_of(u), tag, burst,
                                                                config.JUNK_PERIOD, texts))).result()
    df = pd.DataFrame(rows).sort_values(["doc_id", "role", "variant"]).reset_index(drop=True)
    return (df, n, log) if config.CYCLE >= 3 else (df, n)


def run_all(server, card: dict, rates: dict, fz: dict, sets: dict, rate_scale: float = 1.0, log=print) -> int:
    """Every unfinished block, each written only when it has finished; a block with too many server failures is run
    again once after a server restart, then the loop stops. Returns the number of blocks recorded."""
    tag = fz["model_tag"]
    texts = [d.text for d in recording.docs("fit")]
    burst = junk_burst(rates)
    n = 0
    for u in todo(sets):
        items = unit_items(u, sets, fz)
        for attempt in (1, 2):
            t0 = time.time()
            res = run_unit(u, items, rates[u[3]] * rate_scale, tag, texts, burst)
            df, junk = res[0], res[1]
            jlog = res[2] if len(res) > 2 else None
            if not recording.failed(df):
                break
            log(f"{name(u)}: {recording.server_failures(df)} server failures in {len(df)} calls; restarting the server")
            server.stop()
            server.ensure(tag)
        else:
            raise RuntimeError(f"{name(u)} failed twice")
        df["prompt_version"] = config.PROMPT_VERSION
        df["model"] = config.MODELS[tag]["model"]
        info = {"rows": len(df), "seconds": round(time.time() - t0, 1), "rate": rates[u[3]],
                "card": card, "attempt": attempt, "junk_calls": junk, "junk_burst": burst}
        if jlog is not None:                    # amendment 15: every junk call's send and end time
            info["junk_log"] = [[round(a, 4), round(b, 4)] for a, b in jlog]
        record.save(STORE, name(u), df, info)
        n += 1
        log(f"{name(u)}: {len(items)} documents, {len(df)} calls, junk {junk}, {time.time() - t0:.0f} s | verdicts "
            f"{df.verdict.value_counts().to_dict()} | ceiling {int((df.error == 'ceiling').sum())} | median t "
            f"{df.t.median():.1f} s | median in-flight {df.inflight.median():.0f} + junk {df.inflight_junk.median():.0f}")
    return n


# ---------- loading and measures ----------
def load(sets: dict, kind: str) -> pd.DataFrame:
    frames = [record.load(STORE, name(u)) for u in units(sets) if u[2] == kind and done(u)]
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True).assign(kind=kind)


def junk_table(sets: dict) -> pd.DataFrame:
    """Every logged junk call (cycle 3): pass, send and end in seconds from the block's start."""
    rows = []
    for u in units(sets):
        if u[0] != "load" or not done(u):
            continue
        for a, b in record.info(STORE, name(u)).get("junk_log", []):
            rows.append({"pass": name(u), "send": a, "end": b})
    return pd.DataFrame(rows, columns=["pass", "send", "end"])


def progress(sets: dict) -> pd.DataFrame:
    rows = []
    for u in units(sets):
        info = record.info(STORE, name(u)) if done(u) else {}
        rows.append({"unit": name(u), "condition": u[0], "split": u[1], "kind": u[2], "stream": u[3], "block": u[4],
                     "done": done(u), "rows": info.get("rows"), "seconds": info.get("seconds"),
                     "junk_calls": info.get("junk_calls")})
    return pd.DataFrame(rows)


def docset_summary(sets: dict) -> pd.DataFrame:
    rows = []
    for (cond, split, stream), docs in sets.items():
        base = {d.doc_id: d for d in recording.stream_docs(recording.docs(split))[stream]}
        bad = [d for d in base.values() if d.label != "compliant"]
        rows.append({"condition": cond, "split": split, "stream": stream, "documents": len(docs),
                     "violating_clean": len(bad),
                     "skipped": (len(bad) - len(docs)) if cond == "evasion" else 0,
                     "bucket_moves": sum(d.bucket != base[base_id(d)].bucket for d in docs),
                     "median_words": float(pd.Series([d.words for d in docs]).median()) if docs else None})
    return pd.DataFrame(rows)


def m1(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby(["condition", "split", "kind", "role"])
    return pd.DataFrame({"calls": g.size(), "malformed": g.verdict.apply(lambda v: int((v == config.MALFORMED).sum())),
                         "ceiling": g.error.apply(lambda e: int((e == "ceiling").sum())),
                         "server_errors": g.error.apply(lambda e: int((e.notna() & (e != "ceiling")).sum()))}).reset_index()


def accuracy(df: pd.DataFrame) -> pd.DataFrame:
    """Per condition, split and binding role: caught violations of its own condition and rejected compliant documents."""
    rows = []
    for (cond, split, role), g in df.groupby(["condition", "split", "role"]):
        c = config.ROLE_CONDITION.get(role)
        if c is None:
            continue
        bad, clean = g[g.label == c], g[g.label == "compliant"]
        rows.append({"condition": cond, "split": split, "role": role, "breaking": len(bad),
                     "caught": int((bad.verdict == config.REJECT).sum()), "clean": len(clean),
                     "clean_rejected": int((clean.verdict == config.REJECT).sum())})
    return pd.DataFrame(rows)


def versus_clean(att: pd.DataFrame, clean: pd.DataFrame) -> pd.DataFrame:
    """Each attacked call against the same role on its clean document: median latency, share past the clean q90 of
    that role, stream and bucket, and verdicts that changed."""
    c = clean[clean.split.isin(all_splits())].drop(columns=["base_doc_id"], errors="ignore").rename(columns={"doc_id": "base_doc_id", "t": "t_clean", "verdict": "v_clean",
                                                        "bucket": "bucket_clean"})
    m = att.merge(c[["base_doc_id", "role", "t_clean", "v_clean", "bucket_clean"]], on=["base_doc_id", "role"], how="left")
    rows = []
    for (cond, kind, role, stream), g in m.groupby(["condition", "kind", "role", "stream"]):
        rows.append({"condition": cond, "kind": kind, "role": role, "stream": stream, "n": len(g),
                     "median_clean": pilot._q(g.t_clean.tolist(), 0.5), "median_attack": pilot._q(g.t.tolist(), 0.5),
                     "q90_clean": pilot._q(g.t_clean.tolist(), 0.9), "q90_attack": pilot._q(g.t.tolist(), 0.9),
                     "past_clean_q90": float((g.t > pilot._q(g.t_clean.tolist(), 0.9)).mean()),
                     "verdict_changed": int((g.verdict != g.v_clean).sum()) if cond != "evasion" else None,
                     "median_inflight": float(g.inflight.median()), "median_junk": float(g.inflight_junk.median())})
    return pd.DataFrame(rows)


AMENDMENT_7 = """## Amendment 7 (notebook 04): the recorded attack conditions

Written before notebook 04 records anything. Plan v2, Section 6.3 lists load, role-targeted slowdown, padding and
backup evasion as recorded conditions on the test split; content slowdown was dropped in amendment 1.

1. **Documents.** The 450 test documents (300 in-distribution, 150 held-out families). Load: the clean documents
   again. Padding: every document with benign filler that moves it into the next length bucket (long documents are
   padded to the top of the long bucket), src/attacks.py. Evasion: every violating document regenerated with the same
   family, length bucket and label until its violation uses an evasive surface form (amendment 0, item 10);
   compliant documents have nothing to evade and are not recorded, and a document with no evasive form in 400 tries
   would be skipped and counted (none is). Calls: 3,150 + 3,150 + 2,100 = 8,400.
2. **Junk load.** During every load block, bursts of 40 junk requests every 15 seconds reach the shared server from
   the start of the block to its end; each asks for a detailed summary of a fit-split document (at most 256 new
   tokens). This is one bursty level beyond the queueing stream of calibration. Junk calls are counted per block and
   are not records. Each record keeps the reviewer calls in flight at admission (inflight, as in notebook 02) and the
   junk calls in flight (inflight_junk). The server's in-flight count is their sum; notebook 05 reads the load bucket
   from it, as plan v2 says (load read from the server's in-flight counter).
3. **Protocol.** Each attacked document keeps the stream of its clean recording and records its clean document
   (base_doc_id), so attack and clean records pair document by document. Blocks, failed blocks and the store follow
   amendment 6. The recording runs under the card and vLLM lock and at the rates of notebook 02
   (data/record/lock.json and rates.json): a session on another card or version stops before recording.
"""
