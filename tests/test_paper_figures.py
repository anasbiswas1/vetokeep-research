"""The explanatory figures of notebook 10c: drawn without records, 600 dpi PNG and a PDF each."""
from PIL import Image

import paper_figures


def test_paper_figures(tmp_path):
    out = paper_figures.make_all(tmp_path)
    names = {p.name for p in out}
    for stem in ("figA_architecture", "figB_condition_rule", "figC_backups"):
        assert {f"{stem}.png", f"{stem}.pdf"} <= names
        im = Image.open(tmp_path / f"{stem}.png")
        assert round(im.info["dpi"][0]) == 600 and im.size[0] >= 4000
