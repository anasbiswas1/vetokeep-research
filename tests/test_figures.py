"""Figures (notebook 09): drawn at 600 dpi as PNG and PDF from report-shaped inputs."""
import pandas as pd
from PIL import Image

import config
import figures as F


def test_framework_and_authority(tmp_path):
    F.style()
    paths = F.fig_framework(tmp_path)
    cert = pd.DataFrame([{"condition": c, "bucket": b, "n": 150, "disagree": 3 + i, "upper": 0.05 + 0.03 * i,
                          "certified": 0.05 + 0.03 * i <= config.EPSILON}
                         for i, (c, b) in enumerate((c, b) for c in config.CONDITIONS for b, _, _ in config.LENGTH_BUCKETS)])
    paths += F.fig_authority(tmp_path, cert)
    for p in paths:
        assert p.exists() and p.stat().st_size > 1000
    for p in [q for q in paths if q.suffix == ".png"]:
        assert round(Image.open(p).info["dpi"][0]) >= 600


def test_tables():
    cl = {"verdicts": {"C1": True, "C2": None, "C3": True, "C4": False, "C5": True}}
    t = F.table_claims(cl)
    assert "not testable" in t and "does not hold" in t and t.count(r"\\") == 6
    assert "pink" not in str(F.POLICY_STYLE).lower() and "#e377c2" not in str(F.POLICY_STYLE).lower()


def test_delay_figure_with_the_complete_review_and_table_schedules(tmp_path):
    import coordinator as co
    import cycle4
    F.style()
    rows = []
    for i, d in enumerate(sorted(set(config.DELAYS) | {60, 120})):
        for tgt in (("violated", "all_primaries") if d else ("",)):
            for j, pol in enumerate(co.POLICIES):
                rows.append({"condition": "clean", "split": "test_in", "target": tgt, "delta": float(d), "policy": pol,
                             "TIR": i + j, "ref_block": 100, "UR": j, "violating": 200, "CC": 60 - i - j, "UD": i,
                             "compliant": 100, "p95_time": 10.0 + i * (j + 1)})
    out = pd.DataFrame(rows)
    assert set(cycle4.ATTACK_POLICIES) <= set(F.POLICY_STYLE) and "B6" in cycle4.ATTACK_POLICIES
    assert len({v[0] for v in F.POLICY_STYLE.values()}) == len(F.POLICY_STYLE)          # one colour per policy
    paths = F.fig_attack(tmp_path, out, policies=cycle4.ATTACK_POLICIES)
    assert round(Image.open([q for q in paths if q.suffix == ".png"][0]).info["dpi"][0]) >= 600
    t = F.table_main(out, sched=cycle4.TABLE_SCHEDULES)
    assert "Targeted delay 60 s" in t and t.count(r"\\") == 1 + 4 * len(co.POLICIES)
    assert "Targeted delay 60 s" not in F.table_main(out) and F.table_main(out).count(r"\\") == 1 + 3 * len(co.POLICIES)


def test_coverage_figure_with_zero_counts(tmp_path):
    F.style()
    import stats
    rows = []
    for a_, x, n, d in ((0.05, 0, 300, 0), (0.10, 26, 300, 2), (0.20, 60, 300, 0), (0.30, 0, 0, 0)):
        lo, hi = stats.wilson(x, n); dlo, dhi = stats.wilson(d, n)
        rows.append({"alpha": a_, "miss_rate": F._rate(x, n), "miss_lo": lo - 1e-17, "miss_hi": hi,
                     "defer_admitted_rate": F._rate(d, n), "defer_admitted_lo": dlo + 1e-17, "defer_admitted_hi": dhi})
    paths = F.fig_coverage(tmp_path, pd.DataFrame(rows))
    assert all(p.exists() for p in paths)
