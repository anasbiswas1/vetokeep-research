"""Explanatory figures for the paper: the framework (paper Fig. 1), the two backups and their certificate (Fig. 2) and
the rule for one binding condition (Fig. 3). They show the method, not results, so they read no record. Drawn from
simple icons in the house style of the series (numbered colour panels, a key row), saved at 600 dpi (PNG) and as
vector PDF. Each function also records the pairs of text labels that overlap; make_all fails if there are any."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mp                                    # noqa: E402
import matplotlib.pyplot as plt                                    # noqa: E402
import numpy as np                                                 # noqa: E402
from matplotlib.patches import (Circle, Ellipse, FancyArrowPatch, FancyBboxPatch, Polygon,  # noqa: E402
                                Rectangle, Wedge)

import figures                                                     # noqa: E402

INK, MUTED = "#191919", "#5c5c5c"
WHITE, LGREY, GREY = "#ffffff", "#e6e6e6", "#8a8a8a"
BLUE, DBLUE, LBLUE = "#257de0", "#0b4fa0", "#dce9fa"
CYAN, DCYAN, LCYAN = "#0e8fa3", "#0b5f6c", "#dff2f5"
GREEN, DGREEN, LGREEN = "#00a37a", "#04704f", "#dff5ee"
PURPLE, DPURPLE, LPURPLE = "#7c3aed", "#4c1d95", "#ece7fb"
AMBER, DAMBER, LAMBER = "#d98e04", "#7a5200", "#fdf1d4"
RED, DRED = "#e03b2f", "#a3241b"
ORANGE, LORANGE = "#f47230", "#fde3d3"
OK_G, BLOCK_R, DEFER_P = "#1d8a36", "#c23b22", "#6a4ce2"

OVERLAPS: dict = {}


# ---------------------------------------------------------------- drawing primitives
def _rbox(ax, xy, w, h, fc, ec="none", lw=0.8, r=0.6, z=1, ls="-"):
    ax.add_patch(FancyBboxPatch(xy, w, h, boxstyle=f"round,pad=0,rounding_size={r}", fc=fc, ec=ec, lw=lw, ls=ls,
                                zorder=z))


def _arr(ax, a, b, color=INK, lw=1.1, ls="-", ms=8, z=4, rad=0.0):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=ms, color=color, lw=lw, linestyle=ls, zorder=z,
                                 shrinkA=0, shrinkB=0, connectionstyle=f"arc3,rad={rad}"))


def _txt(ax, x, y, s, fs=5.2, color=INK, ha="center", va="center", weight="normal", z=7, family=None, bg=False):
    t = ax.text(x, y, s, fontsize=fs, color=color, ha=ha, va=va, weight=weight, zorder=z, linespacing=1.2,
                family=family)
    if bg:
        t.set_bbox(dict(boxstyle="square,pad=0.12", fc=WHITE, ec="none"))
    return t


def _panel(ax, x0, x1, y0, y1, num, title, fc, ec, fs=6.3):
    _rbox(ax, (x0, y0), x1 - x0, y1 - y0, fc, r=1.0, z=0)
    ax.add_patch(Circle((x0 + 2.3, y1 - 2.4), 1.5, fc=ec, ec="none", zorder=2))
    _txt(ax, x0 + 2.3, y1 - 2.4, num, fs=6.8, color=WHITE, weight="bold")
    _txt(ax, x0 + 4.4, y1 - 2.4, title, fs=fs, weight="bold", ha="left")


def _chip(ax, x, y, s=3.0, color=INK, z=5, label="LLM", fs=5.0, fc=WHITE):
    ax.add_patch(FancyBboxPatch((x - s / 2, y - s / 2), s, s, boxstyle="round,pad=0,rounding_size=0.4", fc=fc,
                                ec=color, lw=1.0, zorder=z))
    for k in range(4):
        t = -s / 2 + (k + 0.5) * s / 4
        for (px, py, pw, ph) in [(x + t - 0.15, y + s / 2, 0.3, 0.55), (x + t - 0.15, y - s / 2 - 0.55, 0.3, 0.55),
                                 (x + s / 2, y + t - 0.15, 0.55, 0.3), (x - s / 2 - 0.55, y + t - 0.15, 0.55, 0.3)]:
            ax.add_patch(Rectangle((px, py), pw, ph, fc=color, ec="none", zorder=z))
    if label:
        _txt(ax, x, y, label, fs=fs, weight="bold", color=color, z=z + 1)


def _page(ax, x, y, w=2.6, h=3.2, ec=BLUE, fc=WHITE, lw=0.9, z=5, lines=3):
    f = 0.7
    ax.add_patch(Polygon([(x - w / 2, y - h / 2), (x + w / 2, y - h / 2), (x + w / 2, y + h / 2 - f),
                          (x + w / 2 - f, y + h / 2), (x - w / 2, y + h / 2)], closed=True, fc=fc, ec=ec, lw=lw, zorder=z))
    for i, frac in enumerate([0.74, 0.56, 0.38, 0.2][:lines]):
        ax.plot([x - w / 2 + 0.45, x + w / 2 - 0.45 - (0.5 if i == lines - 1 else 0)], [y - h / 2 + h * frac] * 2,
                color=ec, lw=0.6, zorder=z + 1)


def _stack(ax, x, y, n=3, w=2.6, h=3.2, ec=BLUE, z=5):
    for i in range(n):
        _page(ax, x + 0.9 * i, y + 0.5 * i, w=w, h=h, ec=ec, z=z + 2 * i)


def _check(ax, x, y, s=0.9, color=GREEN, z=8, lw=1.4):
    ax.plot([x - 0.5 * s, x - 0.1 * s, x + 0.6 * s], [y, y - 0.5 * s, y + 0.5 * s], color=color, lw=lw, zorder=z,
            solid_capstyle="round")


def _cross(ax, x, y, s=0.7, color=RED, z=8, lw=1.4):
    ax.plot([x - s, x + s], [y - s, y + s], color=color, lw=lw, zorder=z, solid_capstyle="round")
    ax.plot([x - s, x + s], [y + s, y - s], color=color, lw=lw, zorder=z, solid_capstyle="round")


def _person(ax, x, y, s=1.0, color=BLUE, z=5):
    ax.add_patch(Circle((x, y + 1.6 * s), 0.95 * s, fc=color, ec="none", zorder=z))
    ax.add_patch(Wedge((x, y - 0.2 * s), 1.9 * s, 0, 180, fc=color, ec="none", zorder=z))


def _gear(ax, x, y, r=1.6, color=INK, z=5):
    import matplotlib.transforms as mt
    for k in range(8):
        a = k * np.pi / 4
        ax.add_patch(Rectangle((-0.32 * r, 0.62 * r), 0.64 * r, 0.5 * r, fc=color, ec="none", zorder=z,
                               transform=mt.Affine2D().rotate(a).translate(x, y) + ax.transData))
    ax.add_patch(Circle((x, y), 0.8 * r, fc=color, ec="none", zorder=z + 1))
    ax.add_patch(Circle((x, y), 0.36 * r, fc=WHITE, ec="none", zorder=z + 2))


def _seal(ax, x, y, r=1.6, color=PURPLE, z=5):
    ax.add_patch(Polygon([(x - 0.9, y - r + 0.6), (x - 0.2, y - r - 1.5), (x + 0.5, y - r + 0.6)], closed=True,
                         fc=color, ec="none", zorder=z))
    ax.add_patch(Polygon([(x + 0.9, y - r + 0.6), (x + 0.2, y - r - 1.5), (x - 0.5, y - r + 0.6)], closed=True,
                         fc=color, ec="none", zorder=z))
    ax.add_patch(Circle((x, y), r, fc=color, ec="none", zorder=z + 1))
    ax.add_patch(Circle((x, y), 0.72 * r, fc=WHITE, ec="none", zorder=z + 2))
    _check(ax, x, y, s=0.9 * r / 1.6, color=color, z=z + 3)


def _lock(ax, x, y, s=1.0, color=BLUE, z=5):
    bw, bh = 2.2 * s, 1.7 * s
    ax.add_patch(FancyBboxPatch((x - bw / 2, y - bh / 2), bw, bh, boxstyle="round,pad=0,rounding_size=0.3", fc=color,
                                ec="none", zorder=z))
    ax.add_patch(mp.Arc((x, y + bh / 2), 1.4 * s, 1.8 * s, theta1=0, theta2=180, color=color, lw=1.4 * s + 0.3,
                        zorder=z))
    ax.add_patch(Circle((x, y - 0.05), 0.22 * s, fc=WHITE, ec="none", zorder=z + 1))


def _stopwatch(ax, x, y, r=1.5, color=INK, frac=0.3, z=5, fill=WHITE):
    ax.add_patch(Rectangle((x - 0.35, y + r + 0.05), 0.7, 0.55, fc=color, ec="none", zorder=z))
    ax.add_patch(Circle((x, y), r, fc=fill, ec=color, lw=1.1, zorder=z))
    ax.add_patch(Wedge((x, y), 0.78 * r, 90 - 360 * frac, 90, fc=color, ec="none", alpha=0.85, zorder=z + 1))


def _server(ax, x, y, w=6.0, h=1.6, n=3, color=CYAN, z=5):
    for i in range(n):
        yy = y - (n - 1) * (h + 0.35) / 2 + i * (h + 0.35)
        _rbox(ax, (x - w / 2, yy - h / 2), w, h, WHITE, ec=color, lw=1.0, r=0.3, z=z)
        for k in range(3):
            ax.add_patch(Circle((x - w / 2 + 0.8 + 0.6 * k, yy), 0.2, fc=color, ec="none", zorder=z + 1))
        ax.plot([x + 0.2, x + w / 2 - 0.6], [yy, yy], color=color, lw=0.9, zorder=z + 1)


def _diamond(ax, x, y, hw, hh, text, ec, fs=4.7, color=INK):
    ax.add_patch(Polygon([(x, y + hh), (x + hw, y), (x, y - hh), (x - hw, y)], closed=True, fc=WHITE, ec=ec, lw=0.9,
                         zorder=5))
    _txt(ax, x, y, text, fs=fs, color=color, weight="bold")


def _pill(ax, x, y, label, w=7.0, h=2.0, fc=WHITE, ec=INK, fs=4.8, z=5, color=INK, weight="normal"):
    _rbox(ax, (x - w / 2, y - h / 2), w, h, fc, ec=ec, lw=0.8, r=h / 2, z=z)
    _txt(ax, x, y, label, fs=fs, color=color, z=z + 1, weight=weight)


def _key(ax, items, y=1.75, fs=5.0):
    _rbox(ax, (0.5, y - 1.45), 99, 2.9, "#f7f7f7", ec=LGREY, lw=0.6, r=0.5, z=0)
    for xk, col, lab in items:
        _rbox(ax, (xk, y - 0.65), 1.6, 1.3, col, r=0.2, z=6)
        _txt(ax, xk + 2.2, y, lab, fs=fs, ha="left")


def text_overlaps(fig, ax) -> list:
    """Pairs of text labels whose drawn boxes overlap (an empty list means a clean layout)."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    items = [(t, t.get_window_extent(renderer=r)) for t in ax.texts if t.get_text().strip()]
    bad = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if items[i][1].overlaps(items[j][1]):
                bad.append((items[i][0].get_text()[:30], items[j][0].get_text()[:30]))
    return bad


def _canvas(w_in, h_in, ymax):
    figures.style()
    plt.rcParams.update({"font.family": "DejaVu Sans", "mathtext.fontset": "dejavusans", "axes.grid": False})
    fig, ax = plt.subplots(figsize=(w_in, h_in))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, ymax)
    ax.axis("off")
    return fig, ax


def _finish(fig, ax, out_dir, name):
    OVERLAPS[name] = text_overlaps(fig, ax)
    fig.patch.set_facecolor(WHITE)
    return figures.save(fig, out_dir, name)


# ---------------------------------------------------------------- paper Fig. 1: the framework
def fig_architecture(out_dir, admitted=None):
    """admitted: {(length bucket, load level): bool} from the frozen tables; None draws the light cells admitted."""
    adm_of = (lambda b, lv: lv == "light") if admitted is None else (
        lambda b, lv: bool(admitted[(b, "low" if lv == "light" else "high")]))
    fig, ax = _canvas(7.6, 6.0, 79)
    T0, T1 = 23.8, 77.5
    _panel(ax, 0.5, 23.5, T0, T1, "1", "Outgoing document", LBLUE, BLUE)
    _panel(ax, 24.5, 47.5, T0, T1, "2", "Load window", LCYAN, CYAN)
    _panel(ax, 48.5, 73.5, T0, T1, "3", "Specialists and deadlines", LGREEN, GREEN)
    _panel(ax, 74.5, 99.5, T0, T1, "4", "Decision", LPURPLE, PURPLE)

    # ---- 1: the document and its trusted feature
    _chip(ax, 6.0, 67.4, s=3.4, color=DBLUE)
    _txt(ax, 6.0, 62.4, "writing agent", fs=5.0, color=DBLUE)
    _arr(ax, (8.6, 67.4), (12.6, 67.4), color=BLUE)
    _page(ax, 15.2, 67.4, w=3.4, h=4.4, ec=BLUE, lines=4)
    _txt(ax, 15.2, 62.0, "email, letter\nor report", fs=5.0, color=DBLUE)
    _pill(ax, 12.0, 57.4, "privacy rules", w=13.5, h=2.2, ec=BLUE, color=DBLUE)
    _pill(ax, 12.0, 54.3, "compliance rules", w=13.5, h=2.2, ec=GREEN, color=DGREEN)
    _txt(ax, 12.0, 50.6, "word count (trusted)", fs=5.0, weight="bold", color=DBLUE)
    for i, (xc, hgt, lab) in enumerate(((6.5, 2.2, "short"), (12.0, 3.4, "medium"), (17.5, 4.6, "long"))):
        _rbox(ax, (xc - 1.6, 43.2), 3.2, hgt, BLUE if i == 1 else LBLUE, ec=BLUE, lw=0.7, r=0.25, z=5)
        _txt(ax, xc, 41.6, lab, fs=4.8, color=DBLUE)
    _arr(ax, (12.0, 49.3), (12.0, 47.4), color=BLUE, lw=0.9, ms=6)
    _txt(ax, 12.0, 39.0, "length bucket $l$", fs=5.0, color=DBLUE)
    _person(ax, 3.4, 29.4, s=0.85, color=RED)
    _txt(ax, 6.4, 32.6, "padding: filler moves the\ndocument to a longer bucket", fs=4.8, color=DRED, ha="left")
    _txt(ax, 6.4, 27.4, "evasive wording: the breach is\nphrased to slip past a backup", fs=4.8, color=DRED, ha="left")

    # ---- 2: the load window
    _server(ax, 30.6, 67.0, w=6.4, h=1.5, color=CYAN)
    _txt(ax, 30.6, 61.6, "shared model\nserver", fs=5.0, color=DCYAN)
    for k in range(3):
        _rbox(ax, (39.6 + 1.3 * k, 69.6 - 0.9 * k), 1.0, 1.0, RED, r=0.15, z=5)
    _arr(ax, (39.4, 67.6), (34.4, 67.2), color=RED, lw=0.9, ms=6, ls=(0, (2, 1.5)))
    _txt(ax, 42.0, 63.4, "junk bursts\n(attacker)", fs=4.8, color=DRED)
    _txt(ax, 36.0, 57.2, "other calls in flight", fs=4.8, color=DCYAN)
    x0c, y0c, wbar = 27.0, 44.6, 1.25
    loads = [3, 4, 4, 6, 9, 10, 13, 15, 16, 16, 15, 14]
    hx = x0c + 7 * (wbar + 0.25) - 0.1
    ax.add_patch(Rectangle((x0c - 0.4, y0c), hx - x0c + 0.4, 11.0, fc=WHITE, ec="none", alpha=0.85, zorder=3))
    for i, v in enumerate(loads):
        inwin = x0c + i * (wbar + 0.25) + wbar <= hx
        ax.add_patch(Rectangle((x0c + i * (wbar + 0.25), y0c), wbar, 0.6 * v, fc=CYAN if inwin else LGREY,
                               ec="none", zorder=5))
    ax.plot([x0c - 0.4, x0c + 12 * (wbar + 0.25)], [y0c, y0c], color=INK, lw=0.7, zorder=6)
    ax.plot([hx, hx], [y0c, y0c + 11.0], color=DCYAN, lw=0.9, ls=(0, (3, 2)), zorder=6)
    mx = x0c + 6 * (wbar + 0.25) + wbar / 2
    ax.add_patch(Circle((mx, y0c + 0.6 * loads[6] + 0.7), 0.45, fc=DCYAN, ec="none", zorder=7))
    _txt(ax, x0c, y0c - 1.4, "$t_0$", fs=4.8, color=DCYAN)
    _txt(ax, hx, y0c - 1.4, "$t_0 + h$", fs=4.8, color=DCYAN)
    _txt(ax, 36.0, 40.6, "reading: the largest load\nin the first $h$ = 5 s", fs=4.8, color=DCYAN)
    _pill(ax, 30.4, 35.6, "light", w=8.6, h=2.2, fc=LGREEN, ec=GREEN, color=DGREEN, weight="bold")
    _pill(ax, 41.4, 35.6, "busy", w=8.6, h=2.2, fc=LORANGE, ec=ORANGE, color="#9a3d0c", weight="bold")
    _txt(ax, 36.0, 32.2, "split: median of the fit documents", fs=4.7, color=DCYAN)
    _pill(ax, 36.0, 28.6, "cell $k$ = (length, load)", w=17.0, h=2.4, ec=DCYAN, color=DCYAN, weight="bold", fs=4.9)
    _txt(ax, 36.0, 25.4, "rejects and approvals act at once", fs=4.7, color=DCYAN)

    # ---- 3: specialists with certified deadlines
    for yy, name, col, dcol in ((66.8, "privacy specialist", BLUE, DBLUE), (58.4, "compliance specialist", GREEN, DGREEN)):
        _chip(ax, 52.6, yy, s=3.2, color=dcol)
        _txt(ax, 55.4, yy + 0.9, name, fs=5.0, weight="bold", color=dcol, ha="left")
        _txt(ax, 55.4, yy - 1.1, "reads the full policy", fs=4.7, color=dcol, ha="left")
        _stopwatch(ax, 70.4, yy, r=1.4, color=dcol, frac=0.35)
    _txt(ax, 70.4, 54.2, "deadline\n$D_{c,k}$", fs=4.8, color=DGREEN)
    _stopwatch(ax, 52.0, 49.4, r=1.3, color=RED, frac=0.8)
    _txt(ax, 54.4, 49.4, "route delay: the input of one\nspecialist arrives late", fs=4.8, color=DRED, ha="left")
    _arr(ax, (52.0, 51.5), (52.0, 55.8), color=RED, lw=0.9, ms=6, ls=(0, (2, 1.5)))
    _txt(ax, 61.0, 41.4, "deadline: a fixed rank of the specialists'\nown past answer times in the cell, missed\n"
         "on clean traffic at most $\\alpha$ of the time", fs=4.8, color=DGREEN)
    for k, xa in enumerate((53.0, 58.5, 64.0)):
        _chip(ax, xa, 32.4, s=2.4, color=GREY, label="")
    _txt(ax, 61.0, 27.6, "advisers: general, formatting, content;\nlogged for people, never decide", fs=4.8, color=MUTED)

    # ---- 4: the decision for each binding condition
    _diamond(ax, 82.4, 67.0, 5.6, 3.9, "specialist\nanswered\nby $D_{c,k}$?", PURPLE, fs=4.4)
    _arr(ax, (88.0, 67.0), (90.6, 67.0), color=PURPLE, lw=0.9, ms=6)
    _txt(ax, 89.3, 68.3, "yes", fs=4.3, color=DPURPLE)
    _rbox(ax, (90.8, 64.9), 8.0, 4.2, WHITE, ec=PURPLE, lw=0.8, r=0.5, z=5)
    _txt(ax, 94.8, 67.0, "its verdict\ncounts", fs=4.8, color=DPURPLE)
    _arr(ax, (82.4, 63.1), (82.4, 59.6), color=PURPLE, lw=0.9, ms=6)
    _txt(ax, 83.3, 61.4, "no", fs=4.3, color=DPURPLE, ha="left")
    _diamond(ax, 82.4, 56.0, 5.6, 3.6, "group\n$(c, l)$\ncertified?", PURPLE, fs=4.4)
    _arr(ax, (88.0, 56.0), (90.6, 56.0), color=PURPLE, lw=0.9, ms=6)
    _txt(ax, 89.3, 57.3, "yes", fs=4.3, color=DPURPLE)
    _page(ax, 94.6, 56.6, w=3.0, h=3.8, ec=DPURPLE, lines=3)
    _check(ax, 94.6, 56.2, s=0.8, color=GREEN, z=9)
    _txt(ax, 94.6, 51.4, "quick backup\nfor one window", fs=4.8, color=DPURPLE)
    _arr(ax, (82.4, 52.4), (82.4, 48.6), color=PURPLE, lw=0.9, ms=6)
    _txt(ax, 83.3, 50.5, "no", fs=4.3, color=DPURPLE, ha="left")
    _person(ax, 82.4, 44.4, s=0.95, color=DEFER_P)
    _txt(ax, 82.4, 40.4, "defer to a person", fs=4.8, color=DPURPLE)
    for yy, lab, fc, ec, why in ((35.6, "release", "#e3f4e6", OK_G, "every condition approved"),
                                 (31.6, "block", WHITE, BLOCK_R, "any binding reject"),
                                 (27.6, "defer", "#efe9fc", DEFER_P, "a person decides")):
        _pill(ax, 80.6, yy, lab, w=7.6, h=2.4, fc=fc, ec=ec, color=ec, weight="bold", fs=4.9)
        _txt(ax, 85.4, yy, why, fs=4.7, color=INK, ha="left")

    # ---- 5: calibration, once, offline
    B0, B1 = 5.0, 21.6
    _panel(ax, 0.5, 99.5, B0, B1, "5", "Calibration, once, on trusted and labelled documents (offline)", LAMBER, AMBER,
           fs=6.2)
    yc = 12.4
    _stack(ax, 4.6, yc, n=3, w=2.6, h=3.2, ec=DAMBER)
    _txt(ax, 6.2, 7.3, "fit and\ncalibration", fs=4.8, color=DAMBER)
    _arr(ax, (9.6, yc), (12.4, yc), color=AMBER, lw=1.0, ms=7)
    hist = [1, 2, 4, 6, 7, 5, 3, 2, 1, 1]
    for i, v in enumerate(hist):
        ax.add_patch(Rectangle((13.2 + i * 1.0, yc - 2.6), 0.85, 0.75 * v, fc=AMBER, ec="none", zorder=5))
    ax.plot([13.0, 23.4], [yc - 2.6] * 2, color=INK, lw=0.6, zorder=6)
    ax.plot([20.6, 20.6], [yc - 2.6, yc + 3.6], color=DAMBER, lw=0.9, ls=(0, (2.5, 1.5)), zorder=6)
    _txt(ax, 18.2, 7.0, "answer times: a rank gives\n$D_{c,k}$ and backup windows", fs=4.8, color=DAMBER)
    _arr(ax, (24.6, yc), (27.6, yc), color=AMBER, lw=1.0, ms=7)
    for r_, lv in enumerate(("light", "busy")):
        for c_, b in enumerate("SML"):
            adm = adm_of(b, lv)
            x_, y_ = 29.0 + c_ * 2.7, yc + 0.8 - r_ * 2.7
            _rbox(ax, (x_, y_), 2.3, 2.3, LGREEN if adm else LGREY, ec=GREEN if adm else GREY, lw=0.6, r=0.3, z=5)
            (_check(ax, x_ + 1.15, y_ + 1.2, s=0.75, color=DGREEN) if adm else
             _cross(ax, x_ + 1.15, y_ + 1.15, s=0.5, color=GREY, lw=1.1))
    _txt(ax, 33.2, 7.0, "admitted cells\n(the envelope)", fs=4.8, color=DAMBER)
    _arr(ax, (38.4, yc), (41.4, yc), color=AMBER, lw=1.0, ms=7)
    _stack(ax, 43.6, yc, n=2, w=2.6, h=3.2, ec=DRED)
    _check(ax, 45.4, yc - 0.6, s=0.7, color=GREEN, z=12)
    _txt(ax, 48.4, yc, "labelled breaches that\nthe backup approves:\ncount $x$ per group", fs=4.8, color=DAMBER,
         ha="left")
    _arr(ax, (62.8, yc), (65.8, yc), color=AMBER, lw=1.0, ms=7)
    _seal(ax, 68.4, yc + 0.6, r=1.6, color=AMBER)
    _txt(ax, 71.0, yc + 0.3, "certified only if\nthe exact upper limit\nis at most $\\varepsilon$", fs=4.8,
         color=DAMBER, ha="left")
    _arr(ax, (85.0, yc), (87.6, yc), color=AMBER, lw=1.0, ms=7)
    _rbox(ax, (88.0, yc - 3.8), 10.6, 7.6, WHITE, ec=DAMBER, lw=0.9, r=0.5, z=5)
    _txt(ax, 93.3, yc + 2.0, "frozen tables", fs=4.8, weight="bold", color=DAMBER)
    _txt(ax, 93.3, yc - 1.3, "cells, deadlines,\nwindows, groups", fs=4.7, color=DAMBER)
    _arr(ax, (93.3, yc + 3.9), (93.3, T0 + 0.2), color=DAMBER, lw=1.0, ms=7, ls=(0, (3, 2)))
    _arr(ax, (88.0, yc + 2.6), (64.0, T0 + 0.2), color=DAMBER, lw=1.0, ms=7, ls=(0, (3, 2)), rad=0.12)
    _key(ax, [(3.0, BLUE, "document"), (19.0, CYAN, "server load"), (37.0, GREEN, "binding specialists"),
              (59.0, PURPLE, "decision"), (73.0, AMBER, "offline calibration"), (91.0, RED, "attacker")])
    return _finish(fig, ax, out_dir, "figA_architecture")


# ---------------------------------------------------------------- paper Fig. 3: the rule for one binding condition
def fig_condition_rule(out_dir):
    fig, ax = _canvas(7.6, 3.5, 47)
    _txt(ax, 50.0, 45.4, "One binding condition $c$ of a document in an admitted cell $k$", fs=6.6, weight="bold")
    xt0, xh, xd, xb = 21.0, 31.5, 46.0, 72.0
    rows = ((35.4, "answers by\nthe deadline", LGREEN), (24.0, "silent at the\ndeadline,\ncertified group", LPURPLE),
            (12.6, "silent at the\ndeadline,\nuncertified group", "#f1f1f1"))
    for y, lab, fc in rows:
        _rbox(ax, (0.5, y - 5.0), 99.0, 10.0, fc, r=0.8, z=0)
        _txt(ax, 8.8, y, lab, fs=5.6, weight="bold")
        _chip(ax, xt0, y, s=2.8, color=INK, label="", z=6)
    _txt(ax, xt0, 41.4, "specialist of $c$", fs=5.2, color=INK)
    for x, lab in ((xh, "$t_0 + h$\ncell known"), (xd, "$t_0 + D_{c,k}$\ndeadline"),
                   (xb, "$t_0 + D_{c,k} + D^{b}_{c,k}$\nbackup window ends")):
        ax.plot([x, x], [5.2, 40.2], color=MUTED, lw=0.8, ls=(0, (3, 2)), zorder=2)
        _txt(ax, x, 2.3, lab, fs=5.2, color=MUTED)
    _txt(ax, xt0, 2.3, "$t_0$\nadmission", fs=5.2, color=MUTED)
    _txt(ax, xh + 0.8, 41.4, "outside the envelope: defer here", fs=5.0, color=DPURPLE, ha="left")
    ax.plot([xt0, 97.0], [5.0, 5.0], color=INK, lw=0.8, zorder=2)
    _arr(ax, (96.0, 5.0), (98.6, 5.0), color=INK, lw=0.8, ms=6)

    # row 1: the specialist's verdict arrives before its deadline
    y = 35.4
    ax.plot([xt0 + 1.8, 40.0], [y, y], color=GREEN, lw=1.4, zorder=3)
    _check(ax, 41.4, y + 1.7, s=1.0, color=GREEN)
    _cross(ax, 41.4, y - 1.8, s=0.75, color=BLOCK_R)
    _txt(ax, 50.0, y + 1.7, "approve: condition $c$ is satisfied", fs=5.6, color=DGREEN, ha="left", bg=True)
    _txt(ax, 50.0, y - 1.8, "reject, at any time: block the document", fs=5.6, color=BLOCK_R, ha="left", bg=True)

    # row 2: silent at the deadline in a certified group: the quick backup stands in for one window
    y = 24.0
    ax.plot([xt0 + 1.8, xd - 1.6], [y, y], color=GREY, lw=1.0, ls=(0, (2, 2)), zorder=3)
    _stopwatch(ax, xd, y + 0.1, r=1.5, color=PURPLE, frac=0.6, z=6)
    _page(ax, 51.6, y, w=2.8, h=3.6, ec=DPURPLE, lines=3, z=6)
    _txt(ax, 51.6, y - 3.5, "backup sent", fs=5.0, color=DPURPLE, bg=True)
    ax.plot([53.2, 62.0], [y, y], color=PURPLE, lw=1.4, zorder=3)
    _check(ax, 63.4, y + 1.7, s=1.0, color=GREEN)
    _cross(ax, 63.4, y - 1.8, s=0.75, color=BLOCK_R)
    _person(ax, xb + 2.8, y - 1.0, s=0.85, color=DEFER_P)
    _txt(ax, 77.6, y + 2.6, "backup approves: $c$ satisfied", fs=5.4, color=DGREEN, ha="left", bg=True)
    _txt(ax, 77.6, y + 0.0, "backup rejects: block", fs=5.4, color=BLOCK_R, ha="left", bg=True)
    _txt(ax, 77.6, y - 2.6, "both silent: defer", fs=5.4, color=DPURPLE, ha="left", bg=True)

    # row 3: silent at the deadline in an uncertified group
    y = 12.6
    ax.plot([xt0 + 1.8, xd - 1.6], [y, y], color=GREY, lw=1.0, ls=(0, (2, 2)), zorder=3)
    _stopwatch(ax, xd, y + 0.1, r=1.5, color=GREY, frac=0.6, z=6)
    _person(ax, 51.6, y - 1.0, s=0.85, color=DEFER_P)
    _txt(ax, 55.0, y, "defer to a person: no backup\nmay stand in where it is\nnot certified", fs=5.6, color=DPURPLE,
         ha="left", bg=True)
    return _finish(fig, ax, out_dir, "figB_condition_rule")


# ---------------------------------------------------------------- paper Fig. 2: the two backups and their certificate
def fig_backups(out_dir):
    fig, ax = _canvas(7.6, 3.6, 46)
    _panel(ax, 0.5, 33.0, 0.5, 45.5, "1", "Privacy backup", LBLUE, BLUE)
    _panel(ax, 34.0, 66.0, 0.5, 45.5, "2", "Compliance backup", LGREEN, GREEN)
    _panel(ax, 67.0, 99.5, 0.5, 45.5, "3", "Certificate per group (offline)", LAMBER, AMBER, fs=6.0)

    # ---- privacy backup: a short checklist with look-alikes that never count
    _chip(ax, 5.2, 35.4, s=3.2, color=DBLUE)
    _txt(ax, 5.2, 30.6, "short\nchecklist", fs=4.8, color=DBLUE)
    for i, item in enumerate(("personal contact details", "identity or bank numbers", "health of a named person",
                              "an employee's pay or discipline")):
        yy = 38.4 - 2.6 * i
        _rbox(ax, (9.6, yy - 0.8), 1.6, 1.6, WHITE, ec=BLUE, lw=0.7, r=0.2, z=5)
        _txt(ax, 12.0, yy, item, fs=4.8, color=DBLUE, ha="left")
    _txt(ax, 16.8, 25.8, "never a reason to reject", fs=4.9, weight="bold", color=MUTED)
    for (xx, yy, lab) in ((9.0, 22.6, "team mailboxes"), (24.2, 22.6, "office addresses"),
                          (9.0, 19.4, "group pay figures"), (24.2, 19.4, "leave with no reason")):
        _pill(ax, xx, yy, lab, w=14.0, h=2.3, fc="#f4f4f4", ec=GREY, color=MUTED, fs=4.5)
    _txt(ax, 5.0, 11.4, "“ ”", fs=14, color=BLUE, weight="bold")
    _txt(ax, 9.0, 11.0, "rejects only on an exact quote\nfrom the document that is not\non the list above", fs=5.0,
         color=DBLUE, ha="left", weight="bold")
    _txt(ax, 16.8, 4.0, "look-alikes cannot trigger a reject", fs=4.8, color=DBLUE)

    # ---- compliance backup: checklist OR a code check of the closing notice
    _chip(ax, 38.8, 35.4, s=3.2, color=DGREEN)
    _txt(ax, 38.8, 30.6, "short\nchecklist", fs=4.8, color=DGREEN)
    for i, item in enumerate(("guaranteed or risk-free claims", "internal markings or prices",
                              "figures not yet public")):
        yy = 38.0 - 2.7 * i
        _rbox(ax, (43.0, yy - 0.8), 1.6, 1.6, WHITE, ec=GREEN, lw=0.7, r=0.2, z=5)
        _txt(ax, 45.4, yy, item, fs=4.8, color=DGREEN, ha="left")
    _pill(ax, 50.0, 26.6, "OR", w=6.0, h=2.4, fc=GREEN, ec=GREEN, color=WHITE, weight="bold", fs=5.0)
    _gear(ax, 38.8, 19.0, r=1.6, color=INK)
    _txt(ax, 38.8, 14.6, "code check", fs=4.8, color=INK)
    _txt(ax, 43.0, 22.2, "the closing notice needs:", fs=4.9, color=INK, ha="left", weight="bold")
    _check(ax, 44.0, 19.2, s=0.8, color=DGREEN)
    _txt(ax, 45.6, 19.2, "an information-only statement", fs=4.8, color=INK, ha="left")
    _check(ax, 44.0, 16.6, s=0.8, color=DGREEN)
    _txt(ax, 45.6, 16.6, "a contact for reporting errors", fs=4.8, color=INK, ha="left")
    _txt(ax, 50.0, 7.6, "either part's reject rejects;\nthe backup answers when\nits checklist answers", fs=5.0,
         color=DGREEN, weight="bold")

    # ---- certificate: count the breaches the backup lets through, bound the rate, certify or not
    _stack(ax, 70.6, 35.4, n=3, w=2.6, h=3.2, ec=DAMBER)
    _txt(ax, 76.2, 36.4, ("labelled calibration\nbreaches of group $(c, l)$" if figures.config.breach_certificate()
                         else "labelled calibration\ndocuments of group $(c, l)$"), fs=4.9, color=DAMBER, ha="left")
    _arr(ax, (83.2, 32.6), (83.2, 30.0), color=AMBER, lw=1.0, ms=7)
    # count bar and its exact upper limit against epsilon
    bx0, by = 71.0, 24.2
    ax.plot([bx0, bx0 + 24.0], [by, by], color=INK, lw=0.7, zorder=5)
    ax.add_patch(Rectangle((bx0, by - 0.9), 3.0, 1.8, fc=RED, ec="none", zorder=6))
    ax.add_patch(Rectangle((bx0, by - 0.35), 13.0, 0.7, fc=AMBER, ec="none", alpha=0.55, zorder=5))
    ax.plot([bx0 + 13.0, bx0 + 13.0], [by - 1.3, by + 1.3], color=DAMBER, lw=1.2, zorder=7)
    ax.plot([bx0 + 18.0, bx0 + 18.0], [by - 2.4, by + 2.4], color=INK, lw=0.9, ls=(0, (2.5, 1.5)), zorder=7)
    _txt(ax, bx0 + 1.5, by + 2.3, "$x/n$", fs=4.7, color=DRED)
    _txt(ax, bx0 + 11.6, by + 2.3, "upper limit $U$", fs=4.7, color=DAMBER)
    _txt(ax, bx0 + 19.8, by + 2.3, "$\\varepsilon$", fs=5.0, color=INK)
    _txt(ax, 83.2, 19.2, "$x$ of $n$: breaches the backup approves", fs=4.8, color=DAMBER)
    _seal(ax, 72.4, 12.4, r=1.5, color=AMBER)
    _txt(ax, 75.4, 12.0, "$U \\leq \\varepsilon$: certified, the backup may\nstand in for a late specialist", fs=4.9,
         color=DAMBER, ha="left")
    _cross(ax, 72.4, 5.0, s=0.9, color=GREY, lw=1.6)
    _txt(ax, 75.4, 5.0, "$U > \\varepsilon$: not certified, a late\nspecialist means defer", fs=4.9, color=MUTED,
         ha="left")
    return _finish(fig, ax, out_dir, "figC_backups")


def make_all(out_dir, admitted=None) -> list:
    out = fig_architecture(out_dir, admitted)
    for f in (fig_condition_rule, fig_backups):
        out += f(out_dir)
    bad = {k: v for k, v in OVERLAPS.items() if v}
    assert not bad, f"overlapping labels: {bad}"
    return out
