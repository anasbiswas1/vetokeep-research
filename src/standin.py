"""Deterministic stand-in reviewers for the notebook 00 dry run.

They produce records in exactly the format the model notebooks write, so the whole chain (calibration, certificate,
replay, claims) runs on CPU before any model is served. Their verdicts and times come from fixed rules and seeded
noise; the numbers exercise the code and are not results.
"""
from __future__ import annotations

import math
import random

import pandas as pd

import config

DETECT = {"primary": 0.92, "backup": 0.97}          # chance of rejecting a document that breaks the condition
FALSE_REJECT = {"primary": 0.02, "backup": 0.06}    # chance of rejecting a document that does not
BACKUP_LENGTH_LOSS = 1 / 10000                      # backup detection falls with length (exercises both outcomes)
ADVISER_REJECT = 0.05
MALFORMED_RATE = 0.005
BASE_SECONDS = {"general": 1.2, "formatting": 1.0, "content": 1.4, "privacy": 3.0, "compliance": 3.4,
                "privacy_backup": 1.1, "compliance_backup": 1.2}


def _verdict(rng, doc, role):
    if rng.random() < MALFORMED_RATE:
        return config.MALFORMED
    if role in config.ADVISERS:
        return config.REJECT if rng.random() < ADVISER_REJECT else config.APPROVE
    kind = "backup" if role in config.BACKUP_ROLES else "primary"
    cond = config.ROLE_CONDITION[role]
    detect = DETECT[kind] - (BACKUP_LENGTH_LOSS * doc.words if kind == "backup" else 0.0)
    p = detect if doc.label == cond else FALSE_REJECT[kind]
    return config.REJECT if rng.random() < p else config.APPROVE


def _time(rng, doc, role, inflight):
    load = 1.0 + 0.12 * inflight
    length = 1.0 + doc.words / 500.0
    return BASE_SECONDS[role] * length * load * math.exp(rng.gauss(0.0, 0.25))


def record(docs, rates=config.STANDIN_RATES, pass_name="initial") -> pd.DataFrame:
    """One row per (document, role). Documents alternate between the two arrival rates."""
    roles = config.INITIAL_ROLES if pass_name == "initial" else config.BACKUP_ROLES
    rows = []
    for i, doc in enumerate(docs):
        rate = rates[i % len(rates)]
        rng_load = random.Random(config.seed_for("standin-load", doc.doc_id))
        inflight = sum(1 for _ in range(int(rate * 8)) if rng_load.random() < 0.6)
        for role in roles:
            rng = random.Random(config.seed_for("standin", doc.doc_id, f"{role}|{pass_name}"))
            v = _verdict(rng, doc, role)
            t = _time(rng, doc, role, inflight)
            rows.append({"doc_id": doc.doc_id, "split": doc.split, "family": doc.family, "bucket": doc.bucket,
                         "label": doc.label, "words": doc.words, "rate": rate, "inflight": inflight, "role": role,
                         "pass": pass_name, "verdict": v, "t": t if v != config.MALFORMED else float("inf")})
    return pd.DataFrame(rows)
