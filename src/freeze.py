"""Calibrate and freeze (plan v2, Sections 4.2, 4.3 and 6.5; notebook 03). CPU only.

Reads the committed clean recording (reports/02_records.csv), checks that it is complete, and fixes from the fit and
calibration splits only: the load boundary, the scales, the envelope, the deadlines, the backup windows, the
disagreement certificates (equations 1 to 8) and the knobs of the baselines matched to VetoKeep's P95 on the fit
split (Section 6.4). The test splits are not read for anything but their count. Everything later notebooks may use is
written once to the frozen claim file with a fingerprint of the records it came from.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import pandas as pd

import calibrate
import config
import replay

INF = float("inf")
EXPECTED = {"initial": len(config.INITIAL_ROLES), "backup": len(config.BACKUP_ROLES)}


def load_records(path: Path, junk: pd.DataFrame | None = None) -> tuple:
    """Initial and backup records. In cycle 3 (amendment 15) "inflight" is replaced by the burst reading of each
    document (junk calls included when their log is given); the admission count stays as "inflight_arrival"."""
    df = pd.read_csv(path, low_memory=False)
    for col in ("t", "t_first", "t_done"):
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(INF)
    ini = df[df["kind"] == "initial"].reset_index(drop=True)
    bak = df[df["kind"] == "backup"].reset_index(drop=True)
    if config.burst_rule():
        import burst
        ini, bak = burst.apply(ini, bak, junk)
    return ini, bak


def load_breach_records(path: Path) -> pd.DataFrame:
    """Amendment 20: the backup records of the further calibration breaches (split calb), times as in load_records.
    They have no initial records, so they carry no load reading and enter only the certificate."""
    df = pd.read_csv(path, low_memory=False)
    for col in ("t", "t_first", "t_done"):
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(INF)
    if set(df["kind"]) != {"backup"} or set(df["split"]) != {config.CALB_SPLIT}:
        raise ValueError(f"{path} holds other records than the backups of the {config.CALB_SPLIT} split")
    return df.reset_index(drop=True)


def file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def completeness(ini: pd.DataFrame, bak: pd.DataFrame) -> dict:
    """Every document of every split has every initial and backup role exactly once."""
    out = {"ok": True, "splits": {}}
    for split, n in ((s, config.SPLIT_SIZES[s]) for s in ("fit", "cal", "test_in", "test_out")):
        row = {}
        for kind, df in (("initial", ini), ("backup", bak)):
            g = df[df["split"] == split]
            per_doc = g.groupby("doc_id").role.nunique()
            row[kind] = {"documents": int(g.doc_id.nunique()), "calls": int(len(g)),
                         "complete_docs": int((per_doc == EXPECTED[kind]).sum())}
            out["ok"] &= (row[kind]["documents"] == n and row[kind]["calls"] == n * EXPECTED[kind]
                          and row[kind]["complete_docs"] == n)
        out["splits"][split] = row
    return out


def _cell(cell) -> str:
    return f"{cell[0]}/{cell[1]}"


def _pair(key) -> str:
    return f"{key[0]}|{_cell(key[1])}"


def _num(v):
    return None if isinstance(v, float) and math.isinf(v) else v


def tables_dict(tables: replay.Tables) -> dict:
    """Keys: cells as "bucket/load"; (role or condition, cell) as "name|bucket/load". Infinity is None."""
    return {"split_value": tables.split_value,
            "q_primary": {_pair(k): _num(v) for k, v in tables.q_primary.items()},
            "q_backup": {_pair(k): _num(v) for k, v in tables.q_backup.items()},
            "admitted": {_cell(k): bool(v) for k, v in tables.admitted.items()},
            "lambda": {_cell(k): _num(v) for k, v in tables.lam.items()},
            "deadline": {_pair(k): _num(v) for k, v in tables.D.items()},
            "lambda_backup": {_cell(k): _num(v) for k, v in tables.lam_b.items()},
            "backup_window": {_pair(k): _num(v) for k, v in tables.Db.items()},
            "certificate": tables.cert.to_dict(orient="records")}


def tables_from_dict(d: dict) -> replay.Tables:
    """The inverse of tables_dict, for notebooks 05 onwards (None is infinity)."""
    def cell(s):
        b, l = s.split("/")
        return (b, l)

    def back(v):
        return INF if v is None else v
    qp = {(r, cell(c)): back(v) for k, v in d["q_primary"].items() for r, c in [k.split("|")]}
    qb = {(r, cell(c)): back(v) for k, v in d["q_backup"].items() for r, c in [k.split("|")]}
    admitted = {cell(k): v for k, v in d["admitted"].items()}
    lam = {cell(k): back(v) for k, v in d["lambda"].items()}
    lam_b = {cell(k): back(v) for k, v in d["lambda_backup"].items()}
    D = {(c, cell(k)): back(v) for key, v in d["deadline"].items() for c, k in [key.split("|")]}
    Db = {(c, cell(k)): back(v) for key, v in d["backup_window"].items() for c, k in [key.split("|")]}
    return replay.Tables(d["split_value"], qp, qb, admitted, lam, D, lam_b, Db, pd.DataFrame(d["certificate"]))


def freeze(ini: pd.DataFrame, bak: pd.DataFrame, alpha: float = config.ALPHA) -> tuple:
    """Tables from fit and calibration, and baseline knobs from the fit split."""
    use = ["fit", "cal"]
    use_b = use + ([config.CALB_SPLIT] if config.breach_certificate() else [])    # amendment 20
    tables = replay.calibrate_all(ini[ini["split"].isin(use)], bak[bak["split"].isin(use_b)], alpha)
    fit_cases = replay.cases(ini, bak, tables.split_value, "fit")
    knobs = replay.tune_knobs(fit_cases, tables)
    return tables, knobs, fit_cases


def cell_counts(ini: pd.DataFrame, split_value: float) -> pd.DataFrame:
    docs = calibrate.doc_table(ini[ini["split"].isin(["fit", "cal"])], split_value)
    docs = docs.assign(cell=docs["cell"].map(_cell))
    return docs.groupby(["split", "cell"]).size().rename("documents").reset_index()


def calibration_view(ini: pd.DataFrame, bak: pd.DataFrame, tables: replay.Tables) -> dict:
    """Descriptive, in-sample: miss rate and backup use on the calibration split itself (not a claim)."""
    cases = replay.cases(ini, bak, tables.split_value, "cal")
    out = {"documents": len(cases), "deferred": 0, "backups_sent": 0, "released": 0, "blocked": 0}
    for c in cases:
        o = replay.co.decide("VetoKeep", c, tables.params(c), {})
        out["deferred"] += o.decision == replay.co.DEFER
        out["released"] += o.decision == replay.co.RELEASE
        out["blocked"] += o.decision == replay.co.BLOCK
        out["backups_sent"] += bool(o.backups)
    return out


CLAIMS = {
    "C1": "Authority: zero TIR in uncertified groups under every condition; every TIR in certified groups matches a "
          "recorded disagreement. B1, B4 and B7 show TIR under the targeted delay (Wilson lower bound above 0).",
    "C2": "Backup bound: under the all-primaries worst-case delay, TIR per certified group is not above epsilon "
          "(one-sided exact test at the 5% level, Holm across C2 to C4).",
    "C3": "Deadline coverage: the clean primary-miss rate over admitted cells on the in-distribution test split is "
          "not above alpha (one-sided exact test at the 5% level).",
    "C4": "Availability: under the targeted delay, VetoKeep completes more compliant documents than B9 at the same "
          "deadlines (exact McNemar); on clean traffic its P95 latency is below B6 (paired bootstrap by family).",
    "C5": "Latency cap: every live decision is made by Lambda_k plus the measured overrun omega.",
}


CLAIMS_C2 = {**CLAIMS,
             "C2": "Backup bound (amendment 12): under the all-primaries worst-case delay, the share of documents per "
                   "certified group that break the group's condition and are released is not above epsilon (one-sided "
                   "exact test at the 5% level, Holm across C2 to C4)."}


CLAIMS_C4 = {**CLAIMS_C2,
             "C4": "Availability (amendment 16): under the targeted delay, VetoKeep completes more compliant documents "
                   "than B9 at the same deadlines (exact McNemar), and its P95 decision time under that delay is below "
                   "B6's (paired bootstrap by family)."}


CLAIMS_C20 = {**CLAIMS_C4,
              "C2": "Backup bound (amendment 20): under the all-primaries worst-case delay, the share of the breaches of "
                    "each certified group's condition in its length bucket that are released is not above epsilon "
                    "(one-sided exact test at the 5% level, Holm across C2 to C4)."}


def claims_text() -> dict:
    if config.breach_certificate():
        return CLAIMS_C20
    return CLAIMS if config.CYCLE == 1 else CLAIMS_C2 if config.CYCLE < 4 else CLAIMS_C4


def claim_file(tables: replay.Tables, knobs: dict, records_sha: str, complete: dict, breach: dict | None = None) -> dict:
    """breach (amendment 20): the file and fingerprint of the backup records of the further calibration breaches."""
    t = tables_dict(tables)
    t_sha = hashlib.sha256(json.dumps(t, sort_keys=True, default=str).encode()).hexdigest()[:16]
    rec = "/".join(x for x in ("reports", config.cycle_dir(), "02_records.csv") if x)
    extra = {"breach_records": breach} if breach is not None else {}
    return {"plan": config.PLAN_VERSION, "prompt_version": config.PROMPT_VERSION, "cycle": config.CYCLE, **extra,
            "certificate": ("labelled_per_breach" if config.breach_certificate() else
                            "labelled" if config.labelled_certificate() else "label_free"),
            "records": {"file": rec, "sha256_16": records_sha, "complete": complete["ok"]},
            "levels": {"alpha": config.ALPHA, "epsilon": config.EPSILON, "eta": config.ETA, "groups": config.N_GROUPS,
                       "kappa": config.KAPPA, "d_max": config.D_MAX, "t_ceil": config.T_CEIL,
                       "n_min_fit": config.N_MIN_FIT, "scale_quantile": config.SCALE_QUANTILE},
            "tables_sha256_16": t_sha, "knobs": knobs, "policies": list(replay.co.POLICIES),
            "attacks": {"delays": list(config.DELAYS), "targets": list(config.TARGETS),
                        "adaptive_queries": config.ADAPTIVE_QUERIES},
            "test_splits": {"in_distribution": "test_in", "held_out_families": "test_out"},
            "claims": claims_text()}
