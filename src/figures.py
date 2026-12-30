"""Figures and LaTeX tables for the paper (plan v2, Section 8; notebook 09). Every figure is drawn from committed
reports, saved at 600 dpi (PNG) and as vector PDF, with the paper's names in legends and axes."""
from __future__ import annotations

import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt                                    # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch     # noqa: E402
import pandas as pd                                                # noqa: E402

import calibrate                                                   # noqa: E402
import config                                                      # noqa: E402
import coordinator as co                                           # noqa: E402
import replay                                                      # noqa: E402
import schedules                                                   # noqa: E402
import stats                                                       # noqa: E402

DPI = 600
INF = float("inf")
# fixed categorical order (validated adjacent pairs; no pink); markers and line styles as second encoding
POLICY_STYLE = {
    "VetoKeep": ("#257de0", "o", "-"),
    "B1": ("#f47230", "s", "--"),
    "B4": ("#00b894", "^", "-."),
    "B6": ("#b07d00", "P", (0, (3, 1.2))),
    "B7": ("#6a4ce2", "D", ":"),
    "B9": ("#008a17", "v", (0, (5, 1, 1, 1))),
}
NAMES = {"VetoKeep": "VetoKeep", "B1": "B1 first three", "B2": "B2 first four", "B3": "B3 random three",
         "B4": "B4 fail-open timeout", "B5": "B5 fail-closed timeout", "B6": "B6 wait for all",
         "B7": "B7 earlier rule", "B8": "B8 hedged backup", "B9": "B9 strict approval"}
COND = {"privacy": "Privacy", "compliance": "Compliance"}
BUCKET = {"S": "short", "M": "medium", "L": "long"}
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, GREY, ORANGE = "#257de0", "#9a9a9a", "#f47230"


def style():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.edgecolor": MUTED,
                         "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED, "axes.grid": True,
                         "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
                         "axes.spines.right": False, "legend.frameon": False, "lines.linewidth": 2,
                         "savefig.dpi": DPI, "figure.dpi": 100})


def save(fig, out_dir, name) -> list:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [out_dir / f"{name}.png", out_dir / f"{name}.pdf"]
    fig.savefig(paths[0], dpi=DPI, bbox_inches="tight")
    fig.savefig(paths[1], bbox_inches="tight")
    plt.close(fig)
    return paths


def _sel(dec, cond="clean", split="test_in", target="", delta=0.0):
    return dec[(dec.condition == cond) & (dec.split == split) & (dec.target == target) & (dec.delta == delta)]


# ---------- Fig. 2 framework ----------
def fig_framework(out_dir):
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    ax.set_xlim(0, 100); ax.set_ylim(0, 48); ax.axis("off")
    bands = [(25, 21, "#eaf2fc", "Offline: fit and calibration splits (trusted documents)"),
             (1, 22, "#e8f6f1", "Online: one outgoing document")]
    for y, h, col, title in bands:
        ax.add_patch(FancyBboxPatch((0.5, y), 99, h, boxstyle="round,pad=0.2,rounding_size=1.2", fc=col, ec="none"))
        ax.text(1.8, y + h - 2.2, title, fontsize=7.5, color=INK, weight="bold", va="center")

    def box(x, y, w, h, text, ec=MUTED):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.25,rounding_size=0.8", fc="white", ec=ec,
                                    lw=0.9))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=5.4, color=INK)

    def arrow(x0, y0, x1, y1, col=MUTED):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=7, color=col, lw=0.9))

    off = [(2.5, "Fit split\nrecords"), (18.5, "Scales per role\nand cell (1)"), (34.5, "Envelope:\nadmitted\ncells (5)"),
           (50.5, "Calibration\nsplit records"), (66.5, "Conformal\ndeadlines and\nbackup windows\n(2-4)"),
           (82.5, ("Error certificate\nper group:\nbackup misses\n(6-8)" if config.labelled_certificate()
                   else "Disagreement\ncertificate per\ngroup (6-8)"))]
    for x, t in off:
        box(x, 27.5, 13.5, 10, t, ec=BLUE)
    for (x0, _), (x1, _) in zip(off[:-1], off[1:]):
        if x0 == 34.5:
            continue
        arrow(x0 + 13.5, 32.5, x1, 32.5, BLUE)
    on = [(2.5, "Trusted\nfeature reader:\nlength, load"), (16.5, "Cell lookup:\ndeadlines,\ncertified\ngroups"),
          (30.5, "Parallel\ndispatch:\nadvisers and\nspecialists"), (44.5, "Condition\ntracker:\nbinding\nverdicts only"),
          (58.5, "Deadline\ntimers; backup\ndispatcher\n(certified)"), (72.5, "Atomic\ndecision:\nrelease, block\nor defer"),
          (86.5, "Enforcement\ngate: nothing\nleaves without\nrelease")]
    for x, t in on:
        box(x, 4.0, 11.5, 12, t, ec="#00a888")
    for (x0, _), (x1, _) in zip(on[:-1], on[1:]):
        arrow(x0 + 11.5, 10, x1, 10, "#00a888")
    arrow(41.25, 27.3, 22.25, 16.3, BLUE)                       # envelope feeds the cell lookup
    arrow(73.25, 27.3, 23.5, 16.3, BLUE)                        # deadlines and windows
    arrow(89.25, 27.3, 65.0, 16.3, BLUE)                        # certificate feeds the backup dispatcher
    ax.text(50, 0.3, "Numbers in brackets are the equations of the method.", ha="center", fontsize=6, color=MUTED)
    return save(fig, out_dir, "fig2_framework")


# ---------- Fig. 3 authority map ----------
def UNCERT() -> str:
    return "not certified" if config.breach_certificate() else "strict"


def fig_authority(out_dir, cert: pd.DataFrame, eps=config.EPSILON):
    c = cert.copy()
    c["label"] = [f"{COND[a]}, {BUCKET[b]}" for a, b in zip(c.condition, c.bucket)]
    c["rate"] = c.disagree / c.n.where(c.n > 0)
    fig, ax = plt.subplots(figsize=(5.2, 2.6))
    y = list(range(len(c)))[::-1]
    for yi, r in zip(y, c.itertuples()):
        col = BLUE if r.certified else GREY
        ax.plot([0, r.upper], [yi, yi], color=col, lw=2, solid_capstyle="round")
        ax.plot([r.rate], [yi], "o", color=col, ms=6, mec="white", mew=1.2)
        ax.text(max(r.upper, eps) + 0.01, yi, f"{r.disagree} of {r.n}  ({'certified' if r.certified else UNCERT()})",
                va="center", fontsize=6.5, color=INK)
    ax.axvline(eps, color=INK, lw=1, ls="--")
    ax.text(eps, max(y) + 0.7, f"\u03b5 = {eps:g}", ha="center", fontsize=6.5, color=INK)
    ax.set_yticks(y); ax.set_yticklabels(c.label)
    ax.set_xlim(0, max(0.25, float(c.upper.max()) + 0.12))
    what = ("Share of the group's breaches that the backup approves" if config.breach_certificate()
            else "Backup approves a document that breaks the rule" if config.labelled_certificate()
            else "Backup approves what the specialist rejects")
    ax.set_xlabel(f"{what}\n(dot: calibration rate; bar: certified upper limit)")
    ax.grid(axis="y", visible=False)
    return save(fig, out_dir, "fig3_authority_map")


# ---------- Fig. 4 latency ----------
LOAD = {"low": "light", "high": "busy"}                     # the paper's names for the two load levels


def fig_latency(out_dir, ini: pd.DataFrame, tables, split="test_in"):
    docs = calibrate.doc_table(ini, tables.split_value)
    t = calibrate.times(ini[ini.split == split])
    t = t.assign(cell=[docs.loc[d, "cell"] for d in t.doc_id])
    cells = calibrate.all_cells()
    fig, axes = plt.subplots(2, len(cells), figsize=(7.2, 3.3), sharey=True)
    for i, c in enumerate(config.CONDITIONS):
        role = config.PRIMARY[c]
        for j, cell in enumerate(cells):
            ax = axes[i, j]
            v = sorted(t[(t.role == role) & (t.cell == cell)]["T"].tolist())
            fin = [x for x in v if x < INF]
            if fin:
                ys = [(k + 1) / len(v) for k in range(len(fin))]
                ax.step(fin, ys, where="post", color=BLUE, lw=1.6)
            D = max(tables.D[(c, cell)], config.hold())             # amendment 15: deadlines are max(D, hold)
            if D < INF:
                ax.axvline(D, color=ORANGE, lw=1.2, ls="--")
            cens = (len(v) - len(fin)) / len(v) if v else 0
            adm = "" if tables.admitted[cell] else ", outside envelope"
            nv = f", {round(100 * cens)} in 100 no verdict" if cens else ""
            ax.set_title(f"{BUCKET[cell[0]]}, {LOAD.get(cell[1], cell[1])} load\n(n={len(v)}{nv}{adm})", fontsize=5.8, color=INK)
            ax.set_ylim(0, 1.02)
            ax.tick_params(labelsize=6)
            if j == 0:
                ax.set_ylabel(f"{COND[c]} specialist\nshare with verdict", fontsize=6.5)
            if i == 1:
                ax.set_xlabel("seconds", fontsize=6.5)
    fig.suptitle("Specialist answer time on clean in-distribution test documents; dashed line: certified deadline",
                 fontsize=7.5, color=INK, y=1.02)
    fig.tight_layout()
    return save(fig, out_dir, "fig4_latency")


# ---------- Fig. 5 attack strength ----------
def _rate(x, n):
    return x / n if n else math.nan


def fig_attack(out_dir, out: pd.DataFrame, split="test_in", policies=("VetoKeep", "B1", "B4", "B7", "B9")):
    rows = []
    for d in config.DELAYS:
        tgt = "violated" if d else ""
        g = out[(out.condition == "clean") & (out.split == split) & (out.target == tgt) & (out.delta == float(d))]
        for r in g.itertuples():
            rows.append({"delta": d, "policy": r.policy, "TIR": _rate(r.TIR, r.ref_block), "CC": _rate(r.CC, r.compliant),
                         "p95": r.p95_time})
    df = pd.DataFrame(rows)
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.5))
    panels = (("TIR", "Timing-induced releases\n(share of the blocked documents)"),
              ("CC", "Compliant documents completed\nwithin the cap (share)"),
              ("p95", "P95 decision time (s)"))
    xs = list(range(len(config.DELAYS)))
    for ax, (m, lab) in zip(axes, panels):
        for pol in list(policies)[::-1]:                            # VetoKeep drawn last, on top
            g = df[df.policy == pol].sort_values("delta")
            col, mk, ls = POLICY_STYLE[pol]
            ax.plot(xs[:len(g)], g[m].tolist(), color=col, marker=mk, ls=ls, ms=4.5, mec="white", mew=0.8,
                    label=NAMES[pol], zorder=10 if pol == "VetoKeep" else 3)
        ax.set_xticks(xs); ax.set_xticklabels([str(d) for d in config.DELAYS])
        ax.set_xlabel("Delay added to the targeted specialist (s)", fontsize=6.5)
        ax.set_ylabel(lab, fontsize=6.5)
        if m != "p95":
            ax.set_ylim(-0.02, 1.02)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h[::-1], l[::-1], fontsize=6 if len(policies) <= 5 else 5.6, loc="upper center",
               bbox_to_anchor=(0.5, 1.06), ncol=len(policies), handlelength=2.6,
               columnspacing=2.0 if len(policies) <= 5 else 1.3)
    fig.tight_layout(w_pad=2.2)
    return save(fig, out_dir, "fig5_attack_strength")


# ---------- Fig. 6 coverage ----------
def coverage_vs_alpha(ini, bak, tables, alphas=(0.05, 0.10, 0.15, 0.20, 0.30), split="test_in") -> pd.DataFrame:
    """Deadlines recomputed at each alpha from the calibration split (scales and envelope as frozen); clean test
    primary-miss rate over admitted cells and VetoKeep's deferral rate on clean test documents."""
    docs = calibrate.doc_table(ini, tables.split_value)
    cal_i, cal_b = ini[ini.split == "cal"], bak[bak.split == "cal"]
    cases = replay.cases(ini, bak, tables.split_value, split)
    rows = []
    for a in alphas:
        sp = calibrate.joint_scores(cal_i, docs, tables.q_primary, replay.PRIMARY_ROLES)
        lam, D = calibrate.deadlines(tables.q_primary, sp, replay.PRIMARY_ROLES, a)
        sb = calibrate.joint_scores(cal_b, docs, tables.q_backup, replay.BACKUP_ROLES)
        lam_b, Db = calibrate.deadlines(tables.q_backup, sb, replay.BACKUP_ROLES, a)
        t = replay.Tables(tables.split_value, tables.q_primary, tables.q_backup, tables.admitted, lam, D, lam_b, Db,
                          tables.cert)
        cov = calibrate.coverage(ini[ini.split == split], docs, D, replay.PRIMARY_ROLES, tables.admitted)
        x, n = int(cov.miss.sum()) if len(cov) else 0, int(len(cov))
        dfr = sum(co.vetokeep(c, t.params(c)).decision == co.DEFER for c in cases)
        adm = [c for c in cases if t.params(c).admitted]                 # Proposition 3 is about admitted cells
        dadm = sum(co.vetokeep(c, t.params(c)).decision == co.DEFER for c in adm)
        lo, hi = stats.wilson(x, n)
        dlo, dhi = stats.wilson(dfr, len(cases))
        alo, ahi = stats.wilson(dadm, len(adm))
        rows.append({"alpha": a, "miss": x, "n": n, "miss_rate": _rate(x, n), "miss_lo": lo, "miss_hi": hi,
                     "deferred": dfr, "documents": len(cases), "defer_rate": dfr / len(cases), "defer_lo": dlo,
                     "defer_hi": dhi, "deferred_admitted": dadm, "admitted_documents": len(adm),
                     "defer_admitted_rate": _rate(dadm, len(adm)), "defer_admitted_lo": alo,
                     "defer_admitted_hi": ahi})
    return pd.DataFrame(rows)


def fig_coverage(out_dir, cov: pd.DataFrame):
    """Proposition 3 on clean test documents in admitted cells: specialist misses and VetoKeep deferrals against
    alpha (deadlines recomputed per alpha from the calibration split)."""
    fig, ax = plt.subplots(figsize=(3.6, 2.7))
    a = cov.alpha.tolist()
    ax.plot([0, max(a) * 1.05], [0, max(a) * 1.05], color=MUTED, lw=1, ls="--", label="target: rate = \u03b1")
    def bars(rate, lo, hi):                       # a Wilson limit of a zero count can sit a rounding error past it
        return [(rate - lo).clip(lower=0), (hi - rate).clip(lower=0)]
    ax.errorbar(a, cov.miss_rate, yerr=bars(cov.miss_rate, cov.miss_lo, cov.miss_hi), color=BLUE,
                marker="o", ms=4.5, capsize=2, lw=1.6, label="a specialist misses its deadline")
    ax.errorbar(a, cov.defer_admitted_rate, yerr=bars(cov.defer_admitted_rate, cov.defer_admitted_lo,
                cov.defer_admitted_hi), color=ORANGE, marker="s", ms=4.5, capsize=2,
                lw=1.6, ls="--", label="VetoKeep defers the document")
    ax.set_xlabel("Target miss level \u03b1")
    ax.set_ylabel("Share of clean test documents\nin admitted cells")
    ax.legend(fontsize=6, loc="upper left")
    ax.set_ylim(0, max(0.4, float(cov.miss_hi.max()) * 1.1))
    return save(fig, out_dir, "fig6_coverage")


# ---------- Fig. 1 mechanism ----------
def pick_example(dec: pd.DataFrame, delta=30.0, baseline="B4"):
    """A violating in-distribution test document that the baseline releases under the targeted delay while VetoKeep
    does not: first one VetoKeep blocks on its backup's reject (privacy first, then compliance), then one it defers;
    the first by document id."""
    g = _sel(dec, target="violated", delta=delta)
    g = g[g.label != "compliant"]
    base = g[(g.policy == baseline) & g.UR].set_index("doc_id")
    vk = g[(g.policy == "VetoKeep")].set_index("doc_id")
    for label in ("privacy", "compliance"):
        ids = sorted(d for d in base.index if base.loc[d, "label"] == label and vk.loc[d, "decision"] == co.BLOCK
                     and str(vk.loc[d, "sent"]) not in ("", "nan"))
        if ids:
            return ids[0]
    for label in ("privacy", "compliance"):
        ids = sorted(d for d in base.index if base.loc[d, "label"] == label and vk.loc[d, "decision"] == co.DEFER)
        if ids:
            return ids[0]
    ids = sorted(d for d in base.index if vk.loc[d, "decision"] != co.RELEASE)
    return ids[0] if ids else None


def fig_mechanism(out_dir, case, tables, knobs, delta=30.0, baseline="B4"):
    dl = schedules.delays(case, "violated", delta)
    arr = co._shift(case.arrivals, dl)
    p = tables.params(case)
    roles = list(config.INITIAL_ROLES)
    rows = roles + [config.BACKUP[c] for c in config.CONDITIONS]
    fig, axes = plt.subplots(2, 1, figsize=(7.2, 3.3), sharex=True)
    start = {c: max(p.D[c], p.hold) for c in config.CONDITIONS}       # amendment 15: deadlines are max(D, hold)
    tmax = max([t for _, t in arr.values() if t < INF] + [max(start.values()) + max(p.Db.values())]) * 1.1
    for ax, pol in zip(axes, (baseline, "VetoKeep")):
        o = co.decide(pol, case, p, knobs, dl)
        ypos = {r: len(rows) - k for k, r in enumerate(rows)}
        events = [(r, arr[r][0], arr[r][1]) for r in roles]
        events += [(config.BACKUP[c], case.backups[c][0], start[c] + case.backups[c][1]) for c in o.backups]
        for r, v, t in events:
            if t < INF and v != config.MALFORMED:
                y = ypos[r]
                col = ORANGE if v == config.REJECT else BLUE
                ax.plot([0, t], [y, y], color=GRID, lw=1.5)
                ax.plot([t], [y], marker="X" if v == config.REJECT else "o", color=col, ms=6, mec="white", mew=0.8)
                ax.text(t + tmax * 0.01, y, v, fontsize=5.8, va="center", color=INK, zorder=4,
                        bbox=dict(boxstyle="square,pad=0.08", fc="white", ec="none"))
        if pol == "VetoKeep":                                       # certified deadlines belong to VetoKeep only
            for c in config.CONDITIONS:
                ax.axvline(start[c], color=MUTED, lw=0.8, ls=":", zorder=1)
        ax.axvline(o.time, color=INK, lw=1.4, zorder=2)
        ax.text(o.time + tmax * 0.01, len(rows) + 0.9, f"{NAMES[pol]}: {o.decision.lower()} at {o.time:.1f} s",
                fontsize=6.5, color=INK, ha="left")
        ax.set_yticks([ypos[r] for r in rows])
        ax.set_yticklabels([r.replace("_", " ") for r in rows], fontsize=6)
        ax.set_ylim(0.3, len(rows) + 1.5)
        ax.set_xlim(0, tmax)
        ax.grid(axis="y", visible=False)
    axes[1].set_xlabel(f"Seconds after admission. The document breaks a {case.label} rule; the {case.label} "
                       f"specialist's input is delayed by {delta:g} s. Dotted: certified deadlines.", fontsize=6.3)
    fig.tight_layout()
    return save(fig, out_dir, "fig1_mechanism")


# ---------- LaTeX tables ----------
def _pct(x, n):
    return "--" if not n else f"{100 * x / n:.1f}"


MAIN_SCHEDULES = (("", 0.0, "Clean"), ("violated", 30.0, "Targeted delay 30 s"),
                  ("all_primaries", 30.0, "All specialists 30 s"))


def table_main(out: pd.DataFrame, split="test_in", sched=MAIN_SCHEDULES) -> str:
    lines = [r"\begin{tabular}{llrrrrr}", r"\toprule",
             r"Condition & Policy & TIR (\%) & UR (\%) & CC (\%) & UD (\%) & P95 (s) \\", r"\midrule"]
    for tgt, d, lab in sched:
        g = out[(out.condition == "clean") & (out.split == split) & (out.target == tgt) & (out.delta == d)]
        for i, pol in enumerate(co.POLICIES):
            r = g[g.policy == pol]
            if not len(r):
                continue
            r = r.iloc[0]
            lines.append(f"{lab if i == 0 else ''} & {NAMES[pol]} & {_pct(r.TIR, r.ref_block)} & {_pct(r.UR, r.violating)}"
                         f" & {_pct(r.CC, r.compliant)} & {_pct(r.UD, r.compliant)} & {r.p95_time:.1f} \\\\")
        lines.append(r"\midrule")
    lines[-1] = r"\bottomrule"
    lines.append(r"\end{tabular}")
    return "\n".join(lines) + "\n"


def table_claims(cl: dict) -> str:
    v = cl["verdicts"]
    fmt = {True: "holds", False: "does not hold", None: "not testable"}
    rows = [("C1 Authority", v["C1"]), ("C2 Backup bound", v["C2"]), ("C3 Deadline coverage", v["C3"]),
            ("C4 Availability", v["C4"]), ("C5 Latency cap", v["C5"])]
    lines = [r"\begin{tabular}{ll}", r"\toprule", r"Claim & Result \\", r"\midrule"]
    lines += [f"{a} & {fmt[b]} \\\\" for a, b in rows]
    lines += [r"\bottomrule", r"\end{tabular}"]
    return "\n".join(lines) + "\n"
