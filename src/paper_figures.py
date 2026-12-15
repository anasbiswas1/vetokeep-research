"""Explanatory figures for the paper (notebook 10c): the framework in bands, the rule for one condition, and how the
two backups are built and certified. They show the method, not results, so they read no record. Saved at 600 dpi
(PNG) and as vector PDF, with the paper's names."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt                                    # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch     # noqa: E402

import figures                                                     # noqa: E402

INK, MUTED = "#191919", "#5c5c5c"
# band fills and box edges (no pink); identity also carried by band titles
OFF_FILL, OFF_EDGE = "#eaf2fc", "#257de0"
ON_FILL, ON_EDGE = "#e6f6f1", "#00916e"
ATT_FILL, ATT_EDGE = "#fff1e6", "#e0661c"
GREY_FILL, GREY_EDGE = "#f2f2f2", "#8a8a8a"
DEC = {"RELEASE": ("#e3f4e6", "#1d8a36"), "BLOCK": ("#fdeaea", "#c23b22"), "DEFER": ("#f3eefc", "#6a4ce2")}


def _box(ax, x, y, w, h, text, edge, fill="white", size=7.2, bold=False, lw=1.3, ls="-", color=INK):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.004,rounding_size=0.012", fc=fill, ec=edge,
                                lw=lw, ls=ls, zorder=3))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, color=color, zorder=4,
            fontweight="bold" if bold else "normal", linespacing=1.25)


def _band(ax, x, y, w, h, title, fill, edge, title_at="top"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.006,rounding_size=0.02", fc=fill, ec=edge,
                                lw=0.9, zorder=1))
    if title_at == "top":
        ax.text(x + 0.012, y + h - 0.022, title, ha="left", va="top", fontsize=8.6, fontweight="bold", color=edge,
                zorder=2)
    else:
        ax.text(x + 0.012, y + 0.014, title, ha="left", va="bottom", fontsize=8.6, fontweight="bold", color=edge,
                zorder=2)


def _arrow(ax, p, q, color=INK, ls="-", lw=1.1, rad=0.0, head=8):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=head, color=color, lw=lw, ls=ls,
                                 connectionstyle=f"arc3,rad={rad}", zorder=5, shrinkA=1, shrinkB=1))


def _canvas(w_in, h_in):
    figures.style()
    fig = plt.figure(figsize=(w_in, h_in))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    return fig, ax


# ---------- Fig. A (paper Fig. 1): the framework in three bands ----------
def fig_architecture(out_dir):
    fig, ax = _canvas(7.2, 5.6)
    # offline band: three rows feeding the frozen tables
    _band(ax, 0.01, 0.675, 0.98, 0.315, "Offline: set once on trusted, labelled documents", OFF_FILL, OFF_EDGE)
    h = 0.065
    rows = (0.87, 0.78, 0.69)
    c1, c2, c3, w1, w2, w3 = 0.03, 0.245, 0.515, 0.175, 0.225, 0.2
    _box(ax, c1, rows[0], w1, h, "Fit documents\n(timed replies)", OFF_EDGE, OFF_FILL)
    _box(ax, c2, rows[0], w2, h, "Time scale per reviewer\nand cell (1)", OFF_EDGE)
    _box(ax, c3, rows[0], w3, h, "Admitted cells:\nthe envelope (5)", OFF_EDGE)
    _box(ax, c1, rows[1], w1, h, "Calibration\ndocuments", OFF_EDGE, OFF_FILL)
    _box(ax, c2, rows[1], w2, h, "Deadlines and backup\nwindows (2) to (4)", OFF_EDGE)
    _box(ax, c1, rows[2], w1, h, "Backup verdicts on\ncalibration documents", OFF_EDGE)
    _box(ax, c2, rows[2], w2 + 0.04, h, "Certificate per group: breaches\nthe backup lets through (6) to (8)",
         OFF_EDGE, size=6.8)
    _box(ax, 0.775, 0.69, 0.195, 0.245, "Frozen tables\n\nadmitted cells,\ndeadlines and\nbackup windows,\n"
         "certified groups", OFF_EDGE, OFF_FILL, bold=False)
    for r in rows[:2]:
        _arrow(ax, (c1 + w1, r + h / 2), (c2, r + h / 2), OFF_EDGE)
    _arrow(ax, (c2 + w2, rows[0] + h / 2), (c3, rows[0] + h / 2), OFF_EDGE)
    _arrow(ax, (c3 + w3, rows[0] + h / 2), (0.775, rows[0] + h / 2), OFF_EDGE)
    _arrow(ax, (c2 + w2, rows[1] + h / 2), (0.775, rows[1] + h / 2), OFF_EDGE)
    _arrow(ax, (c2 + w2 + 0.04, rows[2] + h / 2), (0.775, rows[2] + h / 2), OFF_EDGE)
    _arrow(ax, (c2 + w2 / 2, rows[0]), (c2 + w2 / 2, rows[1] + h), OFF_EDGE)
    _arrow(ax, (c1 + w1 / 2, rows[1]), (c1 + w1 / 2, rows[2] + h), OFF_EDGE)

    # online band
    _band(ax, 0.01, 0.255, 0.98, 0.405, "Online: the coordinator decides one document", ON_FILL, ON_EDGE)
    y, h2 = 0.455, 0.14
    _box(ax, 0.03, y + 0.02, 0.11, 0.1, "Outgoing\ndocument", ON_EDGE, ON_FILL, bold=True)
    _box(ax, 0.165, y + 0.02, 0.13, 0.1, "Trusted features:\nword count, load\nin the first 5 s", ON_EDGE, size=6.8)
    _box(ax, 0.32, y + 0.02, 0.14, 0.1, "Look-up: cell,\ndeadlines, group\ncertified or not", ON_EDGE, size=6.8)
    _box(ax, 0.49, y + 0.08, 0.15, 0.06, "Privacy specialist", ON_EDGE, size=6.8)
    _box(ax, 0.49, y, 0.15, 0.06, "Compliance specialist", ON_EDGE, size=6.8)
    _box(ax, 0.665, y, 0.15, h2, "Condition tracker:\ndeadline timers,\nbackup only in a\ncertified group (9)",
         ON_EDGE, size=6.8)
    for lab, yy in (("RELEASE", y + 0.1), ("BLOCK", y + 0.045), ("DEFER", y - 0.01)):
        fc, ec = DEC[lab]
        _box(ax, 0.85, yy, 0.12, 0.045, lab.lower(), ec, fc, size=7, bold=True, color=ec)
        _arrow(ax, (0.815, y + h2 / 2), (0.85, yy + 0.0225), ON_EDGE, lw=0.9, head=6)
    _arrow(ax, (0.14, y + 0.07), (0.165, y + 0.07), ON_EDGE)
    _arrow(ax, (0.295, y + 0.07), (0.32, y + 0.07), ON_EDGE)
    _arrow(ax, (0.46, y + 0.07), (0.49, y + 0.11), ON_EDGE)
    _arrow(ax, (0.46, y + 0.07), (0.49, y + 0.03), ON_EDGE)
    _arrow(ax, (0.64, y + 0.11), (0.665, y + 0.11), ON_EDGE)
    _arrow(ax, (0.64, y + 0.03), (0.665, y + 0.03), ON_EDGE)
    _box(ax, 0.35, 0.29, 0.13, 0.095, "Advisers: general,\nformatting, content;\nlogged, never decide", GREY_EDGE,
         GREY_FILL, size=6.3, color=MUTED)
    _arrow(ax, (0.415, y + 0.02), (0.415, 0.385), GREY_EDGE, ls="--")
    _box(ax, 0.665, 0.30, 0.15, 0.085, "Quick backup, sent\nonly when its specialist\nis late (Fig. 2)", ON_EDGE,
         size=6.5)
    _arrow(ax, (0.74, 0.385), (0.74, y), ON_EDGE)
    _arrow(ax, (0.8725, 0.69), (0.40, y + 0.12), OFF_EDGE, ls="--", rad=0.0)

    # attacker band
    _band(ax, 0.01, 0.015, 0.98, 0.225, "Attacker: slows or crowds reviewers and writes the document",
          ATT_FILL, ATT_EDGE, title_at="bottom")
    yb, hb = 0.08, 0.09
    _box(ax, 0.03, yb, 0.215, hb, "Padding: filler moves the\ndocument to a longer bucket", ATT_EDGE, size=6.7)
    _box(ax, 0.27, yb, 0.215, hb, "Server load: bursts of junk\nrequests on the shared model", ATT_EDGE, size=6.7)
    _box(ax, 0.51, yb, 0.215, hb, "Route delay: one specialist's\ninput (or all) arrives late", ATT_EDGE, size=6.7)
    _box(ax, 0.75, yb, 0.22, hb, "Evasive wording: the breach is\nphrased to slip past a backup", ATT_EDGE, size=6.7)
    _arrow(ax, (0.1375, yb + hb), (0.21, y + 0.02), ATT_EDGE, ls=":")
    _arrow(ax, (0.3775, yb + hb), (0.25, y + 0.02), ATT_EDGE, ls=":")
    _arrow(ax, (0.5675, yb + hb), (0.5675, y), ATT_EDGE, ls=":")
    _arrow(ax, (0.86, yb + hb), (0.76, 0.30), ATT_EDGE, ls=":")
    return figures.save(fig, out_dir, "figA_architecture")


# ---------- Fig. B (paper Fig. 3): the rule for one binding condition ----------
def fig_condition_rule(out_dir):
    fig, ax = _canvas(7.2, 3.3)
    _box(ax, 0.02, 0.42, 0.17, 0.16, "Specialist of\ncondition c\nis asked", ON_EDGE, ON_FILL, bold=True)
    _box(ax, 0.26, 0.42, 0.17, 0.16, "Wait until the\ndeadline, at least\n5 s (cell known)", ON_EDGE)
    _box(ax, 0.50, 0.70, 0.2, 0.13, "Approves in time:\ncondition c satisfied", DEC["RELEASE"][1], DEC["RELEASE"][0])
    _box(ax, 0.50, 0.10, 0.2, 0.13, "Rejects (at any time):\nblock the document", DEC["BLOCK"][1], DEC["BLOCK"][0])
    _box(ax, 0.50, 0.42, 0.2, 0.16, "Silent at the deadline:\nis group (c, length)\ncertified?", ON_EDGE)
    _box(ax, 0.77, 0.55, 0.21, 0.22, "Yes: send the quick backup\nand wait one backup window;\nits approval satisfies c,\n"
         "its reject blocks", ON_EDGE, size=6.8)
    _box(ax, 0.77, 0.22, 0.21, 0.18, "No, or the backup is\nsilent too: defer the\ndocument to people", DEC["DEFER"][1],
         DEC["DEFER"][0], size=6.8)
    _arrow(ax, (0.19, 0.5), (0.26, 0.5), ON_EDGE)
    _arrow(ax, (0.43, 0.54), (0.50, 0.765), DEC["RELEASE"][1])
    _arrow(ax, (0.43, 0.46), (0.50, 0.165), DEC["BLOCK"][1])
    _arrow(ax, (0.43, 0.5), (0.50, 0.5), ON_EDGE)
    _arrow(ax, (0.70, 0.53), (0.77, 0.66), ON_EDGE)
    _arrow(ax, (0.70, 0.47), (0.77, 0.31), DEC["DEFER"][1])
    _arrow(ax, (0.875, 0.55), (0.875, 0.40), DEC["DEFER"][1], ls="--")
    ax.text(0.5, 0.965, "The document is released only when every binding condition is satisfied; any binding reject "
            "blocks it, from a specialist or a backup.", ha="center", va="top", fontsize=7.4, color=INK)
    ax.text(0.5, 0.03, "Advisers are never waited for and never decide. Timers, rejects and approvals at the same "
            "instant are handled in a fixed order: rejects, then approvals, then timers.", ha="center", va="bottom",
            fontsize=6.6, color=MUTED)
    return figures.save(fig, out_dir, "figB_condition_rule")


# ---------- Fig. C (paper Fig. 2): the two backups and their certificate ----------
def fig_backups(out_dir):
    fig, ax = _canvas(7.2, 3.6)
    _band(ax, 0.01, 0.52, 0.62, 0.46, "Privacy backup", ON_FILL, ON_EDGE)
    _box(ax, 0.03, 0.56, 0.27, 0.3, "Short checklist (LLM)\n\n4 items: personal contact\ndetails, ID numbers,\n"
         "health, an employee's\npay or discipline", ON_EDGE, size=6.6)
    _box(ax, 0.33, 0.56, 0.28, 0.3, "Never a reason to reject:\nteam mailboxes, office\naddresses, group pay,\n"
         "leave with no reason\n\nReject only on an exact\nquote not on this list", ON_EDGE, size=6.6)
    _band(ax, 0.01, 0.03, 0.62, 0.46, "Compliance backup", ON_FILL, ON_EDGE)
    _box(ax, 0.03, 0.07, 0.25, 0.3, "Short checklist (LLM)\n\nguaranteed claims,\ninternal markings or\nprices, "
         "figures not\nyet public", ON_EDGE, size=6.6)
    _box(ax, 0.33, 0.07, 0.28, 0.3, "Notice check (code)\n\nthe closing notice needs\n(a) an information-only\n"
         "statement and (b) a\ncontact for errors", ON_EDGE, size=6.6)
    ax.text(0.305, 0.225, "or", ha="center", va="center", fontsize=7.5, fontweight="bold", color=ON_EDGE)
    ax.text(0.32, 0.405, "Either part's reject rejects; the backup answers when its checklist answers.",
            ha="center", va="center", fontsize=6.3, color=MUTED)
    _band(ax, 0.65, 0.03, 0.34, 0.95, "Certificate (offline)", OFF_FILL, OFF_EDGE)
    _box(ax, 0.67, 0.73, 0.30, 0.16, "Per group (condition x length):\nx = calibration documents that\nbreak c and "
         "the backup approves", OFF_EDGE, size=6.5)
    _box(ax, 0.67, 0.47, 0.30, 0.16, "U = exact one-sided upper\nlimit of x / n at confidence\n1 \u2212 \u03b7 / 6", OFF_EDGE,
         size=6.5)
    _box(ax, 0.67, 0.21, 0.30, 0.16, "Certified if U \u2264 \u03b5:\nonly then may the backup\nstand in for a late specialist",
         OFF_EDGE, size=6.5)
    _box(ax, 0.67, 0.06, 0.30, 0.1, "Not certified: wait or defer", DEC["DEFER"][1], DEC["DEFER"][0], size=6.6)
    _arrow(ax, (0.82, 0.73), (0.82, 0.63), OFF_EDGE)
    _arrow(ax, (0.82, 0.47), (0.82, 0.37), OFF_EDGE)
    _arrow(ax, (0.82, 0.21), (0.82, 0.16), DEC["DEFER"][1], ls="--")
    _arrow(ax, (0.61, 0.71), (0.67, 0.81), OFF_EDGE, ls="--")
    _arrow(ax, (0.61, 0.33), (0.67, 0.76), OFF_EDGE, ls="--")
    return figures.save(fig, out_dir, "figC_backups")


def make_all(out_dir) -> list:
    out = []
    for f in (fig_architecture, fig_condition_rule, fig_backups):
        out += f(out_dir)
    return out
