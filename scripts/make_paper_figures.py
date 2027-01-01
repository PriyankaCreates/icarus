"""Draw the paper's figures in paper/figures/: the same charts as figures/, in grey on white,
set in Latin Modern, without panel titles (the captions carry them).

    python scripts/make_paper_figures.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib import font_manager
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import make_figures as mf
from _common import ROOT

LM = Path("/usr/share/texmf/fonts/opentype/public/lm")
for f in ("lmroman10-regular.otf", "lmroman10-italic.otf", "lmroman10-bold.otf"):
    if (LM / f).exists():
        font_manager.fontManager.addfont(str(LM / f))

mf.NOTES = False
mf.FIG = ROOT / "paper" / "figures"
mf.BLUE, mf.ORANGE, mf.AQUA, mf.YELLOW = "#111111", "#7a7a7a", "#b5b5b5", "#444444"
mf.INK, mf.INK2, mf.GRID = "#000000", "#8a8a8a", "#e4e4e4"
plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Latin Modern Roman", "LM Roman 10", "DejaVu Serif"],
    "mathtext.fontset": "cm", "axes.unicode_minus": True, "font.size": 10,
    "axes.edgecolor": "#888888", "axes.labelcolor": "#000000", "xtick.color": "#000000", "ytick.color": "#000000",
    "grid.color": mf.GRID, "figure.dpi": 200, "savefig.bbox": "tight",
})


def calibration(rel, crel, fname):
    """Reliability on log axes: (a) 6 h and (b) 24 h on the 2012-2025 test, raw score against
    isotonic and Platt; (c) the held-out cycles. Bars are 95% Wilson intervals."""
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 3.4), sharey=True)
    lim = (4e-4, 1)
    styles = {"Raw model score": dict(color="#9a9a9a", marker="s", ls=":", label="raw score"),
              "Isotonic (used by Icarus)": dict(color="#000000", marker="o", ls="-", label="isotonic"),
              "Platt scaling": dict(color="#555555", marker="^", ls="--", label="Platt")}
    t = rel[rel.test == "protons only, 2012-2025"]
    panels = [(axes[0], t[t.horizon_h == 6], "forecast"), (axes[1], t[t.horizon_h == 24], "forecast")]
    for ax, df, key in panels:
        for name, st in styles.items():
            r = df[(df[key] == name) & (df.n >= 30)]
            ax.errorbar(r.mean_forecast, r.observed, yerr=[r.observed - r.obs_lo, r.obs_hi - r.observed],
                        lw=1.3, ms=5, mec="white", mew=0.8, capsize=0, elinewidth=0.8, **st)
    for h, st in ((6, dict(color="#000000", marker="o", ls="-", label="6 h")),
                  (24, dict(color="#777777", marker="D", ls="--", label="24 h"))):
        r = crel[(crel.horizon_h == h) & (crel.n >= 30) & (crel.observed > 0)]
        axes[2].errorbar(r.mean_forecast, r.observed, yerr=[r.observed - r.obs_lo, r.obs_hi - r.observed],
                         lw=1.3, ms=5, mec="white", mew=0.8, capsize=0, elinewidth=0.8, **st)
    for k, ax in enumerate(axes):
        ax.plot(lim, lim, color="#8a8a8a", lw=0.9, ls=(0, (4, 3)), zorder=0)
        ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(*lim); ax.set_ylim(*lim)
        ax.set_xlabel("Forecast probability")
        ax.grid(True, which="major", lw=0.5)
        ax.text(0.04, 0.95, "(" + "abc"[k] + ")", transform=ax.transAxes, va="top", fontsize=10)
        ax.legend(loc="lower right", frameon=False, fontsize=8, handlelength=2.2)
    axes[0].set_ylabel("Observed frequency of onset")
    fig.tight_layout()
    fig.savefig(mf.FIG / fname); plt.close(fig)


def strength(res, storms, fname):
    """(a) S2 and (b) S3 skill against climatology by forecast time, each cycle held out;
    (c) forecast against actual peak 3 hours after onset, ridge regression with X-rays."""
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 3.3))
    leads = ["before onset", "onset + 1 h", "onset + 3 h"]
    x = np.arange(3)
    lines = [("with X-rays", "logistic", dict(color="#000000", marker="o", ls="-", label="model, X-rays")),
             ("protons only", "logistic", dict(color="#777777", marker="s", ls="--", label="model, protons only")),
             ("with X-rays", "big flare", dict(color="#444444", marker="^", ls=":", label="big flare")),
             ("with X-rays", "peak so far", dict(color="#aaaaaa", marker="D", ls="-.", label="peak so far"))]
    for ax, target in ((axes[0], "S2 (100 pfu)"), (axes[1], "S3 (1,000 pfu)")):
        for j, (fs, fc, st) in enumerate(lines):
            r = res[(res.features == fs) & (res.forecast == fc) & (res.target == target)].set_index("lead").reindex(leads)
            ax.errorbar(x + (j - 1.5) * 0.07, r.BSS, yerr=[r.BSS - r.BSS_lo, r.BSS_hi - r.BSS], lw=1.3, ms=5, mec="white", mew=0.8,
                        capsize=0, elinewidth=0.8, **st)
        ax.axhline(0, color="#8a8a8a", lw=0.9, ls=(0, (4, 3)), zorder=0)
        ax.set_xticks(x, ["before\nonset", "onset\n+ 1 h", "onset\n+ 3 h"])
        ax.set_xlim(-0.3, 2.3); ax.set_ylim(-0.15, 0.65)
        ax.grid(True, axis="y", lw=0.5)
    axes[0].set_ylabel("Brier skill score")
    axes[0].legend(loc="upper left", frameon=False, fontsize=7.5, handlelength=2.2)
    r = storms
    axes[2].scatter(r.log_peak, r.pred, s=12, color="#000000", alpha=0.6, lw=0)
    axes[2].plot([1, 4.7], [1, 4.7], color="#8a8a8a", lw=0.9, ls=(0, (4, 3)))
    axes[2].set_xlim(0.9, 4.7); axes[2].set_ylim(0.9, 4.7)
    ticks = [1, 2, 3, 4]
    axes[2].set_xticks(ticks, [f"$10^{t}$" for t in ticks]); axes[2].set_yticks(ticks, [f"$10^{t}$" for t in ticks])
    axes[2].set_xlabel("Actual peak (pfu)"); axes[2].set_ylabel("Forecast peak (pfu)")
    axes[2].grid(True, lw=0.5)
    for k, ax in enumerate(axes):
        ax.text(0.04 if k < 2 else 0.04, 0.95, "(" + "abc"[k] + ")", transform=ax.transAxes, va="top", fontsize=10,
                ha="left" if k == 2 else "left")
    axes[0].texts[-1].set_position((0.90, 0.95)); axes[1].texts[-1].set_position((0.90, 0.95))
    fig.tight_layout()
    fig.savefig(mf.FIG / fname); plt.close(fig)


def main():
    mf.FIG.mkdir(parents=True, exist_ok=True)
    RES = mf.RES
    d = mf.load_hourly()
    ev = pd.read_csv(ROOT / "data" / "processed" / "events.csv", parse_dates=["start", "end"])
    preds = pd.read_csv(RES / "predictions_main.csv.gz", index_col=0, parse_dates=True)
    full = preds.reindex(d.loc["2012":"2020-03-04"].index)
    main_ = pd.read_csv(RES / "main_2012_2020.csv")
    mf.cycles(pd.read_csv(RES / "cycles_by_cycle.csv"), "cycles_6h.pdf")
    mf.tradeoff(pd.read_csv(RES / "protons_only_2012_2025.csv"), "tradeoff.pdf", "")
    mf.timeline(d, ev, full, "2017-09-01", "2017-09-15", "sept_2017.pdf", "")
    mf.reliability(preds, None, "reliability_24h.pdf")
    mf.leakage(pd.read_csv(RES / "split_leakage.csv"), "split_leakage.pdf")
    if (RES / "calibration_reliability.csv").exists():
        calibration(pd.read_csv(RES / "calibration_reliability.csv"),
                    pd.read_csv(RES / "calibration_cycles_reliability.csv"), "calibration.pdf")
    if (RES / "strength_peak_storms.csv").exists():
        strength(pd.read_csv(RES / "strength.csv"), pd.read_csv(RES / "strength_peak_storms.csv"), "strength.pdf")
    print("paper figures written to", mf.FIG)


if __name__ == "__main__":
    main()
