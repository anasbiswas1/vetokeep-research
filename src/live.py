"""Live validation (plan v2, Section 6.2; notebook 06, amendment 8).

VetoKeep, B9 and B4 decide live on 100 in-distribution test documents, with real timers, real backup dispatch and a
watchdog at the document's cap Lambda_k. Each document is admitted, its cell is read from the live in-flight count,
its five initial calls are sent at once, and the coordinator acts the moment a verdict field is complete in a
reviewer's stream. Every call is let finish and recorded, so each live decision can be replayed on its own live
times, and on the clean recording of notebook 02.
"""
from __future__ import annotations

import asyncio
import math
import time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

import calibrate
import config
import coordinator as co
import pilot
import policy
import record
import recording
import replay
import serving

STORE = "live_l" if config.breach_certificate() else "live"   # amendment 20: the live run again, in its own store
SPLIT = "test_in"
POLICIES = ("VetoKeep", "B9", "B4")
PER_STREAM = 50
STREAMS = recording.STREAMS
BLOCK = config.RECORD_BLOCK
EPS = co.EPS
INF = math.inf


def live_docs() -> dict:
    """(policy, stream) -> documents. Cycle 1: the first 50 documents of each stream for all three policies (paired).
    Cycle 2 (amendment 12): each policy gets its own 50 documents per stream, so no document is sent twice and the
    server's prompt cache cannot make a later policy faster; the cache stays on, as in the recordings."""
    s = recording.stream_docs(recording.docs(SPLIT))
    if config.CYCLE == 1:
        return {(p, k): v[:PER_STREAM] for p in POLICIES for k, v in s.items()}
    return {(p, k): v[i * PER_STREAM:(i + 1) * PER_STREAM] for i, p in enumerate(POLICIES) for k, v in s.items()}


def units() -> list:
    """(policy, stream, block): blocks interleaved so the three policies share the same hours of the session."""
    nb = recording.n_blocks(PER_STREAM)
    return [(pol, s, b) for b in range(nb) for s in STREAMS for pol in POLICIES]


def name(u) -> str:
    pol, stream, block = u
    return f"{pol}_{stream}_{block:02d}"


def seed_of(u) -> int:
    """The same arrival times for the three policies (paired by document)."""
    return config.seed_for("live", f"{u[1]}_{u[2]:02d}") % (2**32)


def block_docs(u, docs: dict) -> list:
    return docs[(u[0], u[1])][u[2] * BLOCK:(u[2] + 1) * BLOCK]


def done(u) -> bool:
    return record.done(STORE, name(u)) and record.done(STORE, name(u) + "_decisions")


def todo() -> list:
    return [u for u in units() if not done(u)]


# ---------- the server's in-flight count, with the burst check of amendment 15 ----------
class _LoadCounter:
    """Calls in flight on the shared server. A document is watched from its admission for BURST_H seconds; its
    reading is the largest number of other calls in flight during that window (amendment 15)."""
    def __init__(self):
        self.n = 0
        self.own = {}
        self.watch = {}                                  # doc_id -> [largest reading, end of window]

    def open(self, doc_id, h):
        self.watch[doc_id] = [self.n - self.own.get(doc_id, 0), time.monotonic() + h]

    def add(self, doc_id, d):
        self.n += d
        self.own[doc_id] = self.own.get(doc_id, 0) + d
        if d > 0:
            now = time.monotonic()
            for w, v in self.watch.items():
                if now <= v[1]:
                    v[0] = max(v[0], self.n - self.own.get(w, 0))

    def reading(self, doc_id):
        return self.watch.pop(doc_id)[0]


# ---------- one call ----------
async def _call(streamer, role, variant, text, meta, counter, rows, t_doc0, on_event):
    inflight_call = counter.n
    counter.add(meta["doc_id"], 1)
    sent_at = time.monotonic() - t_doc0
    try:
        sc = policy.scan(variant, text)                  # amendment 14: notice check of the compliance backup
        r = await streamer.call(policy.messages(role, text, variant), config.MAX_NEW_TOKENS,
                                on_verdict=lambda v: on_event(role, config.REJECT if sc is not None else v))
    finally:
        counter.add(meta["doc_id"], -1)
    if r["error"] is None:
        p = policy.parse(r["text"])
    elif r["t_verdict"] < INF:
        p = {"verdict": policy.stream_verdict(r["text"]), "rule": "", "evidence": ""}
    else:
        p = {"verdict": config.MALFORMED, "rule": "", "evidence": ""}
    if min(r["t_verdict"], r["t_done"]) < INF:
        p = policy.with_scan(variant, text, p)
    t = INF if p["verdict"] == config.MALFORMED else (r["t_verdict"] if r["t_verdict"] < INF else r["t_done"])
    rows.append({**meta, "role": role, "variant": variant, "sent_at": sent_at, "inflight_call": inflight_call,
                 "verdict": p["verdict"], "rule_cited": p["rule"], "t": t, "t_first": r["t_first"],
                 "t_done": r["t_done"], "prompt_tokens": r["prompt_tokens"], "completion_tokens": r["completion_tokens"],
                 "finish": r["finish"], "error": r["error"], "reply": r["text"][:600]})


# ---------- the live coordinator ----------
async def _coordinate(pol, p: co.Params, cap: float, knobs: dict, q: asyncio.Queue, t0: float, send_backup, lags,
                      pending=lambda: 1, hold: float = 0.0, resolve=None):
    """Algorithm 1 (VetoKeep; B9 with no certified group) or the fail-open timeout (B4), on live events.
    Batch rule as in replay: rejects, then approvals, then timers. A watchdog timer at the cap defers any document
    still open. With hold > 0 (amendment 15) the cell is read at hold by resolve(), which returns (params, cap):
    no timer acts before it, a document outside the envelope is deferred then, and deadlines are max(D, hold).
    Returns (decision, seconds after admission, reason, backups sent, watchdog fired)."""
    def now():
        return time.monotonic() - t0

    start = {}
    if pol == "B4":
        tau = knobs["tau_open"]
        timers = [(tau, 0, "timeout", None), (tau, 9, "watchdog", None)]
        close = {c: INF for c in config.CONDITIONS}
    elif hold > 0:
        timers = [(hold, 0, "cell", None)]
        close = {c: INF for c in config.CONDITIONS}                   # approvals before the cell is read count
    else:
        start = {c: p.D[c] for c in config.CONDITIONS}
        timers = [(start[c], 0, "deadline", c) for c in config.CONDITIONS] + [(cap, 9, "watchdog", None)]
        close = dict(start)
    sat = {c: False for c in config.CONDITIONS}
    heard, sent, approvals = set(), [], 0
    while True:
        nt = min(x[0] for x in timers) if timers else INF
        events = []
        try:                                                             # wakes at the next timer, at the latest 1 s
            events.append(await asyncio.wait_for(q.get(), timeout=min(1.0, max(0.0, nt - now()))))
        except asyncio.TimeoutError:
            pass
        while not q.empty():
            events.append(q.get_nowait())
        tn = now()
        due = sorted(x for x in timers if x[0] <= tn + EPS)
        timers = [x for x in timers if x[0] > tn + EPS]
        for x in due:
            lags.append(tn - x[0])
        # events and due timers in time order (each event at its own arrival time, each timer at its scheduled
        # time), batched at equal times, so the live order is the order replay sees
        items = sorted([(et, 0, "verdict", (role, v)) for et, role, v in events] +
                       [(at, 1 + pr, kind, c) for at, pr, kind, c in due], key=lambda x: (x[0], x[1]))
        i = 0
        while i < len(items):
            b0 = items[i][0]
            batch = []
            while i < len(items) and items[i][0] <= b0 + EPS:
                batch.append(items[i]); i += 1
            verdicts = [(et, rv[0], rv[1]) for et, _, kind, rv in batch if kind == "verdict"]
            ticks = [(at, pr, kind, c) for at, pr, kind, c in batch if kind != "verdict"]
            for et, role, v in verdicts:                                 # 1. rejects
                if v != config.REJECT:
                    continue
                if pol == "B4" and role in config.INITIAL_ROLES and et <= knobs["tau_open"] + EPS:
                    return co.BLOCK, tn, f"reject by {role}", tuple(sent), False
                if pol != "B4" and role in config.ROLE_CONDITION:
                    return co.BLOCK, tn, f"reject by {role}", tuple(sent), False
            for et, role, v in verdicts:                                 # 2. approvals
                if v != config.APPROVE:
                    continue
                if pol == "B4":
                    if role in config.INITIAL_ROLES and et <= knobs["tau_open"] + EPS:
                        approvals += 1
                    continue
                if role in config.ROLE_CONDITION:
                    c = config.ROLE_CONDITION[role]
                    if role == config.PRIMARY[c]:
                        heard.add(c)
                    if et <= close[c] + EPS:
                        sat[c] = True
            if pol == "B4" and approvals >= len(config.INITIAL_ROLES):
                return co.RELEASE, tn, "all approved", (), False
            if pol != "B4" and all(sat.values()):
                return co.RELEASE, tn, "all conditions approved", tuple(sent), False
            for at, _, kind, c in sorted(ticks):                         # 3. timers
                if kind == "timeout":
                    return co.RELEASE, tn, "timeout", (), False
                if kind == "cell":
                    p, cap = resolve()
                    if not p.admitted:
                        return co.DEFER, tn, "envelope", tuple(sent), False
                    for cc in config.CONDITIONS:
                        start[cc] = max(p.D[cc], hold)
                        close[cc] = start[cc]
                        timers.append((start[cc], 0, "deadline", cc))
                    timers.append((cap, 9, "watchdog", None))
                    continue
                if kind == "deadline" and not sat[c] and c not in heard:
                    if p.substitute[c]:
                        sent.append(c)
                        close[c] = start[c] + p.Db[c]
                        send_backup(c)
                        timers.append((close[c], 1, "close", c))
                    else:
                        return co.DEFER, tn, f"{c} late", tuple(sent), False
                elif kind == "close" and not sat[c]:
                    return co.DEFER, tn, f"{c} unverified", tuple(sent), False
                elif kind == "watchdog":
                    return co.DEFER, tn, "watchdog", tuple(sent), True
        if not events and q.empty() and pending() == 0 and not any(x[2] != "watchdog" for x in timers):
            return co.DEFER, tn, "no events", tuple(sent), False


def params_for(pol, tables: replay.Tables, case: co.Case) -> co.Params:
    p = tables.params(case)
    if pol == "B9":
        return co.Params(p.D, p.Db, {c: False for c in config.CONDITIONS}, p.admitted, hold=p.hold)
    return p


async def _live_doc(pol, doc, fz, tables, knobs, streamer, counter, rows, decisions, meta, lags):
    t0 = time.monotonic()
    inflight = counter.n
    hold = config.hold()
    if hold > 0:                                     # amendment 15: the cell is read at hold
        counter.open(doc.doc_id, hold)
    state = {}

    def settle(reading):
        cell = calibrate.cell_of(doc.bucket, reading, tables.split_value)
        stub = co.Case(doc.doc_id, doc.label, doc.bucket, cell, {}, {})
        state.update(reading=reading, cell=cell, p=params_for(pol, tables, stub), cap=tables.cap(stub))
        return state["p"], state["cap"]

    if hold <= 0:
        settle(inflight)
    q, tasks = asyncio.Queue(), []
    meta = {**meta, "doc_id": doc.doc_id, "split": doc.split, "family": doc.family, "label": doc.label,
            "rule": doc.rule, "form": doc.form, "bucket": doc.bucket, "words": doc.words, "inflight": inflight,
            "inflight_arrival": inflight}

    def on_event(role, v):
        q.put_nowait((time.monotonic() - t0, role, v))

    def dispatch(kind, role, variant):
        tasks.append(asyncio.create_task(_call(streamer, role, variant, doc.text, {**meta, "kind": kind}, counter,
                                               rows, t0, on_event)))

    if hold <= 0 and pol != "B4" and not state["p"].admitted:
        dec = (co.DEFER, 0.0, "envelope", (), False)
    else:
        for role, variant, _, _ in recording.calls("initial", doc, fz):
            dispatch("initial", role, variant)
        dec = await _coordinate(pol, state.get("p"), state.get("cap"), knobs, q, t0,
                                lambda c: dispatch("backup", config.BACKUP[c], fz["backup_variant"][c]), lags,
                                pending=lambda: sum(not t.done() for t in tasks),
                                hold=hold if pol != "B4" else 0.0,
                                resolve=lambda: settle(counter.reading(doc.doc_id)))
    if "p" not in state:                             # decided before the window closed (or B4): read it at its end
        await asyncio.sleep(max(0.0, t0 + hold - time.monotonic()))
        settle(counter.reading(doc.doc_id))
    p, cap, cell = state["p"], state["cap"], state["cell"]
    meta = {**meta, "inflight": state["reading"], "cell": f"{cell[0]}/{cell[1]}"}
    decisions.append({**meta, "decision": dec[0], "time": dec[1], "reason": dec[2], "backups": ",".join(dec[3]),
                      "watchdog": dec[4], "cap": cap, "admitted": p.admitted,
                      **{f"D_{c}": p.D[c] for c in config.CONDITIONS}, **{f"Db_{c}": p.Db[c] for c in config.CONDITIONS},
                      **{f"sub_{c}": p.substitute[c] for c in config.CONDITIONS}})
    await asyncio.gather(*tasks)


async def _run(u, docs, rate, fz, tables, knobs, tag):
    streamer = serving.make_streamer(tag)
    counter = _LoadCounter()
    rows, decisions, lags, tasks = [], [], [], []
    sched = record.arrivals(len(docs), rate, seed_of(u))
    t_start = time.monotonic()
    for doc, at in zip(docs, sched):
        delay = t_start + at - time.monotonic()
        if delay > 0:
            await asyncio.sleep(delay)
        meta = {"pass": name(u), "policy": u[0], "stream": u[1], "block": u[2], "rate": rate,
                "t_arrival": time.monotonic() - t_start}
        tasks.append(asyncio.create_task(_live_doc(u[0], doc, fz, tables, knobs, streamer, counter, rows, decisions,
                                                   meta, lags)))
    await asyncio.gather(*tasks)
    return rows, decisions, lags


def run_unit(u, docs, rate, fz, tables, knobs, tag) -> tuple:
    with ThreadPoolExecutor(1) as ex:
        rows, decisions, lags = ex.submit(lambda: asyncio.run(_run(u, docs, rate, fz, tables, knobs, tag))).result()
    calls = pd.DataFrame(rows).sort_values(["doc_id", "kind", "role"]).reset_index(drop=True)
    dec = pd.DataFrame(decisions).sort_values("doc_id").reset_index(drop=True)
    return calls, dec, lags


def run_all(server, card, rates, fz, tables, knobs, rate_scale: float = 1.0, log=print) -> int:
    docs = live_docs()
    tag = fz["model_tag"]
    n = 0
    for u in todo():
        bd = block_docs(u, docs)
        for attempt in (1, 2):
            t0 = time.time()
            calls, dec, lags = run_unit(u, bd, rates[u[1]] * rate_scale, fz, tables, knobs, tag)
            if not recording.failed(calls):
                break
            log(f"{name(u)}: {recording.server_failures(calls)} server failures in {len(calls)} calls; restarting")
            server.stop()
            server.ensure(tag)
        else:
            raise RuntimeError(f"{name(u)} failed twice")
        info = {"rows": len(calls), "seconds": round(time.time() - t0, 1), "rate": rates[u[1]], "card": card,
                "attempt": attempt, "timer_lag_max": max(lags) if lags else 0.0, "timers": len(lags)}
        record.save(STORE, name(u), calls.assign(prompt_version=config.PROMPT_VERSION), info)
        record.save(STORE, name(u) + "_decisions", dec, info)
        n += 1
        log(f"{name(u)}: {len(bd)} documents, {len(calls)} calls, {time.time() - t0:.0f} s | decisions "
            f"{dec.decision.value_counts().to_dict()} | backups {int((dec.backups != '').sum())} | watchdog "
            f"{int(dec.watchdog.sum())} | timer lag max {info['timer_lag_max']:.3f} s")
    return n


# ---------- loading ----------
def load() -> tuple:
    calls, decs, infos = [], [], []
    for u in units():
        if not done(u):
            continue
        calls.append(record.load(STORE, name(u)))
        d = pd.read_json(record.store_dir(STORE) / f"{name(u)}_decisions.jsonl", lines=True)
        for col in ("time", "cap", *[f"{k}_{c}" for k in ("D", "Db") for c in config.CONDITIONS]):
            d[col] = pd.to_numeric(d[col], errors="coerce").fillna(INF)
        d["backups"] = d["backups"].fillna("").astype(str)
        decs.append(d)
        infos.append({"unit": name(u), **record.info(STORE, name(u))})
    if not calls:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    return pd.concat(calls, ignore_index=True), pd.concat(decs, ignore_index=True), pd.DataFrame(infos)


def _T(v, t):
    return INF if v == config.MALFORMED or t > config.T_CEIL else t


def live_cases(calls: pd.DataFrame, decs: pd.DataFrame, clean_bak: pd.DataFrame) -> list:
    """(policy, live decision row, Case from the live times). A backup not sent live takes its clean recording."""
    cb = {(d, r): (v, _T(v, t)) for d, r, v, t in zip(clean_bak.doc_id, clean_bak.role, clean_bak.verdict, clean_bak.t)}
    by = {k: g for k, g in calls.groupby(["policy", "doc_id"])}
    out = []
    for _, d in decs.iterrows():
        g = by.get((d.policy, d.doc_id))
        arr, backs = {}, {}
        if g is not None:
            ini, bak = g[g.kind == "initial"], g[g.kind == "backup"]
            arr = {r: (v, _T(v, s + t)) for r, v, s, t in zip(ini.role, ini.verdict, ini.sent_at, ini.t)}
            live_b = {r: (v, _T(v, t)) for r, v, t in zip(bak.role, bak.verdict, bak.t)}
            for c in config.CONDITIONS:
                br = config.BACKUP[c]
                backs[c] = live_b.get(br, cb.get((d.doc_id, br), (config.MALFORMED, INF)))
        for r in config.INITIAL_ROLES:
            arr.setdefault(r, (config.MALFORMED, INF))
        cell = tuple(d.cell.split("/"))
        out.append((d.policy, d, co.Case(d.doc_id, d.label, d.bucket, cell, arr, backs, d.family)))
    return out


def agreement(calls, decs, clean_ini, clean_bak, tables, knobs) -> tuple:
    """Each live decision against (a) its replay on the live times and (b) the record-once replay on the clean
    recording of notebook 02. Returns (per-document table, summary per policy)."""
    clean_cases = {c.doc_id: c for c in replay.cases(clean_ini, clean_bak, tables.split_value, SPLIT)}
    rows = []
    for pol, d, case in live_cases(calls, decs, clean_bak):
        o_live = co.decide(pol, case, tables.params(case), knobs)
        cc = clean_cases.get(d.doc_id)
        o_clean = co.decide(pol, cc, tables.params(cc), knobs) if cc is not None else None
        rows.append({"policy": pol, "doc_id": d.doc_id, "label": d.label, "stream": d.stream, "cell": d.cell,
                     "clean_cell": f"{cc.cell[0]}/{cc.cell[1]}" if cc is not None else None,
                     "live": d.decision, "live_time": d.time, "live_reason": d.reason, "cap": d.cap,
                     "replay_live": o_live.decision, "replay_live_time": o_live.time,
                     "replay_clean": o_clean.decision if o_clean else None,
                     "replay_clean_time": o_clean.time if o_clean else None,
                     "lag": d.time - o_live.time if o_live.time < INF else None,
                     "over_cap": d.time - d.cap, "watchdog": bool(d.watchdog)})
    t = pd.DataFrame(rows)
    summ = []
    for pol, g in t.groupby("policy"):
        lag = g.lag.dropna()
        summ.append({"policy": pol, "documents": len(g),
                     "same_as_replay_live": int((g.live == g.replay_live).sum()),
                     "same_as_replay_clean": int((g.live == g.replay_clean).sum()),
                     "same_cell_as_clean": int((g.cell == g.clean_cell).sum()),
                     "lag_median": float(lag.median()) if len(lag) else None,
                     "lag_max": float(lag.max()) if len(lag) else None,
                     "max_over_cap": float(g.over_cap.max()), "watchdog": int(g.watchdog.sum()),
                     **{f"live_{k}": int((g.live == k).sum()) for k in (co.RELEASE, co.BLOCK, co.DEFER)},
                     **{f"clean_{k}": int((g.replay_clean == k).sum()) for k in (co.RELEASE, co.BLOCK, co.DEFER)}})
    return t, pd.DataFrame(summ)


def verdict_changes(calls: pd.DataFrame, clean_ini: pd.DataFrame) -> pd.DataFrame:
    """Live initial verdicts against the clean recording of the same document and role, by policy, stream and role."""
    c = clean_ini[clean_ini.split == SPLIT][["doc_id", "role", "verdict", "inflight", "t"]].rename(
        columns={"verdict": "v_clean", "inflight": "inflight_clean", "t": "t_clean"})
    m = calls[calls.kind == "initial"].merge(c, on=["doc_id", "role"], how="left")
    rows = []
    for (pol, stream, role), g in m.groupby(["policy", "stream", "role"]):
        rows.append({"policy": pol, "stream": stream, "role": role, "n": len(g),
                     "changed": int((g.verdict != g.v_clean).sum()),
                     "median_inflight_live": float(g.inflight.median()),
                     "median_inflight_clean": float(g.inflight_clean.median()),
                     "median_t_live": pilot._q(g.t.tolist(), 0.5), "median_t_clean": pilot._q(g.t_clean.tolist(), 0.5)})
    return pd.DataFrame(rows)


AMENDMENT_8 = """## Amendment 8 (notebook 06): live validation

Written before notebook 06 runs anything. Plan v2, Section 6.2 and Section 7: VetoKeep, B9 and B4 run live with real
timers and a watchdog on 100 test documents.

1. **Documents and order.** The first 50 documents of each stream of the in-distribution test split, in blocks of 25
   at the rates of notebook 02, on the locked card. The three policies use the same documents and arrival times
   (paired); their blocks are interleaved so they share the same hours of the session.
2. **Live coordinator.** The deadlines, backup windows, certificates, envelope and B4 timeout frozen in notebook 03.
   Each document's cell is read from the live in-flight count at admission. A verdict counts the moment its field is
   complete in the reviewer's stream; timers are real; a backup is sent when its condition's deadline passes, only in
   a certified group (VetoKeep). Batch rule as in replay. A watchdog at the cap Lambda_k (B4: at its timeout) defers
   any document still open. Every call is let finish and recorded. Documents outside the envelope are deferred at
   admission and send no calls.
3. **Outputs.** Agreement of each live decision with (a) its replay on its own live times and (b) the record-once
   replay on the clean recording of notebook 02; lag = live decision time minus the replayed time; omega = the
   largest timer lag (fire time minus scheduled time) in the run; the largest live decision time past the cap;
   watchdog firings; verdict changes against the clean recording of the same document and role. Notebook 07 checks
   C5 (every live VetoKeep decision by Lambda_k plus omega).
4. **Calls.** 1,500 initial calls (100 documents, 5 roles, 3 policies) plus the backups VetoKeep sends, at most 200.
"""
