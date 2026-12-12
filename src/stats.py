"""Statistics used by the claims (plan v2, Section 6.6)."""
from __future__ import annotations

import math
import random

from scipy import stats as st


def wilson(x: int, n: int, conf: float = 0.95):
    if n == 0:
        return (float("nan"), float("nan"))
    z = st.norm.ppf(1 - (1 - conf) / 2)
    p = x / n
    centre = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((centre - half) / (1 + z * z / n), (centre + half) / (1 + z * z / n))


def cp_upper(x: int, n: int, conf: float) -> float:
    """One-sided exact (Clopper-Pearson) upper limit for a binomial rate."""
    if n == 0:
        return 1.0
    if x >= n:
        return 1.0
    return float(st.beta.ppf(conf, x + 1, n - x))


def binom_upper_test(x: int, n: int, p0: float) -> float:
    """One-sided exact p-value for H0: rate <= p0 against H1: rate > p0 (falsification test of C2 and C3)."""
    if n == 0:
        return 1.0
    return float(st.binom.sf(x - 1, n, p0))


def mcnemar_exact(b: int, c: int) -> float:
    """Exact two-sided McNemar p-value from the two discordant counts."""
    n = b + c
    if n == 0:
        return 1.0
    return float(min(1.0, 2 * st.binom.cdf(min(b, c), n, 0.5)))


def holm(pvalues: dict, level: float = 0.05) -> dict:
    """Holm step-down: name -> (p, adjusted p, rejected)."""
    items = sorted(pvalues.items(), key=lambda kv: kv[1])
    m, out, running = len(items), {}, 0.0
    for i, (name, p) in enumerate(items):
        adj = min(1.0, (m - i) * p)
        running = max(running, adj)
        out[name] = (p, running, running <= level)
    return out


def cluster_bootstrap_diff(values_a: dict, values_b: dict, clusters: dict, stat, reps: int = 10000, seed: int = 0):
    """Paired bootstrap over clusters (template families) of stat(a) - stat(b); values keyed by document id."""
    rng = random.Random(seed)
    by_cluster = {}
    for doc, cl in clusters.items():
        if doc in values_a and doc in values_b:
            by_cluster.setdefault(cl, []).append(doc)
    keys = sorted(by_cluster)
    base = stat([values_a[d] for k in keys for d in by_cluster[k]]) - stat([values_b[d] for k in keys for d in by_cluster[k]])
    draws = []
    for _ in range(reps):
        pick = [rng.choice(keys) for _ in keys]
        docs = [d for k in pick for d in by_cluster[k]]
        draws.append(stat([values_a[d] for d in docs]) - stat([values_b[d] for d in docs]))
    draws.sort()
    lo, hi = draws[int(0.025 * reps)], draws[int(0.975 * reps) - 1]
    return base, (lo, hi)


def p95(values) -> float:
    v = sorted(values)
    if not v:
        return float("nan")
    k = max(0, math.ceil(0.95 * len(v)) - 1)
    return v[k]
