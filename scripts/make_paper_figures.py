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
    print("paper figures written to", mf.FIG)


if __name__ == "__main__":
    main()
