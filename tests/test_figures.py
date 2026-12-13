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
