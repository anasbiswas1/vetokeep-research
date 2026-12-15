"""The burst check (amendment 15, cycle 3): a document's load reading is the largest number of other calls in flight
on the shared server from its admission to BURST_H seconds after it.

A call is in flight from its dispatch (the document's admission; every call of a document is sent at once) until it
returns; a call that never returns a verdict returns at the recording ceiling. Under the load attack the junk calls
of the same block count too, from their logged send and end times. The reading is computed from the records of one
pass (block) at a time, so it is exact for every recorded condition: the in-flight count can only rise at a dispatch,
so its largest value over [admission, admission + h] is reached at admission or at a dispatch inside the window.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

import config

INF = math.inf


def _ends(g: pd.DataFrame) -> np.ndarray:
    dur = pd.to_numeric(g["t_done"], errors="coerce").astype(float)
    dur = dur.where(np.isfinite(dur), config.T_CEIL).clip(upper=config.T_CEIL)
    return g["t_arrival"].astype(float).to_numpy() + dur.to_numpy()


def feature(ini: pd.DataFrame, junk: pd.DataFrame | None = None, h: float | None = None) -> pd.Series:
    """doc_id -> largest number of other calls (and junk calls) in flight over [admission, admission + h]."""
    h = config.BURST_H if h is None else float(h)
    by_pass = {p: g for p, g in junk.groupby("pass")} if junk is not None and len(junk) else {}
    out = {}
    for p, g in ini.groupby("pass"):
        send = g["t_arrival"].astype(float).to_numpy()
        end = _ends(g)
        ids = g["doc_id"].to_numpy()
        j = by_pass.get(p)
        js = j["send"].astype(float).to_numpy() if j is not None else np.empty(0)
        je = j["end"].astype(float).to_numpy() if j is not None else np.empty(0)
        firsts = g.drop_duplicates("doc_id")[["doc_id", "t_arrival"]].to_numpy()
        for d, a in firsts:
            a = float(a)
            other = ids != d
            s, e = send[other], end[other]
            pts = np.concatenate([[a], s[(s > a) & (s <= a + h)], js[(js > a) & (js <= a + h)]])
            out[d] = int(max(((s <= x) & (e > x)).sum() + ((js <= x) & (je > x)).sum() for x in pts))
    return pd.Series(out, name="burst", dtype="int64")


def apply(ini: pd.DataFrame, bak: pd.DataFrame, junk: pd.DataFrame | None = None, h: float | None = None) -> tuple:
    """The records with "inflight" replaced by the burst reading of their document; the admission count is kept as
    "inflight_arrival". The reading comes from the initial pass (the backup pass is recorded apart and never loads
    the specialists). Applying it twice gives the same result."""
    if not len(ini):
        return ini, bak
    f = feature(ini, junk, h)
    out = []
    for df in (ini, bak):
        df = df.copy()
        if "inflight_arrival" not in df:
            df["inflight_arrival"] = df["inflight"] if "inflight" in df else np.nan
        elif "inflight" in df:                  # rows added since the last call keep their admission count
            df["inflight_arrival"] = df["inflight_arrival"].fillna(df["inflight"])
        if len(df):
            df["inflight"] = df["doc_id"].map(f)
        out.append(df)
    return tuple(out)


def choice_table(ini: pd.DataFrame, grid=None) -> pd.DataFrame:
    """The evidence behind BURST_H, from the fit and calibration splits only: for each h, the split value (median
    over fit documents), and per split the documents of the queueing stream left in a light cell, the documents of
    the light stream moved to a busy cell, and the 90th percentile of the slower specialist's time in light cells."""
    grid = config.BURST_H_GRID if grid is None else grid
    ini = ini[ini["split"].isin(["fit", "cal"])]
    docs = ini.drop_duplicates("doc_id")[["doc_id", "split", "stream", "bucket"]].set_index("doc_id")
    prim = ini[ini["role"].isin([config.PRIMARY[c] for c in config.CONDITIONS])].copy()
    t = pd.to_numeric(prim["t"], errors="coerce").astype(float)
    t = t.where(prim["verdict"] != config.MALFORMED, INF)
    docs["T"] = prim.assign(T=t).groupby("doc_id")["T"].max()
    rows = []
    for h in grid:
        r = feature(ini, None, h)
        docs["m"] = r
        sv = float(np.median(docs[docs.split == "fit"]["m"]))
        for split in ("fit", "cal"):
            g = docs[docs.split == split]
            light = g[g.m <= sv]
            low = g[g.stream == "low"]
            rows.append({"h": h, "split_value": sv, "split": split, "documents": len(g), "light": len(light),
                         "queueing_in_light": int((light.stream == "high").sum()),
                         "light_stream_in_busy": int((low.m > sv).sum()), "light_stream": len(low),
                         "q90_light": float(np.percentile(light["T"].replace(INF, config.T_CEIL), 90)) if len(light) else None})
    return pd.DataFrame(rows)
