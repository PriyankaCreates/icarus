"""Draw the figures in figures/ from results/."""
from __future__ import annotations

import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from _common import ROOT

RES, FIG = ROOT / "results", ROOT / "figures"
NOTES = True  # panel titles and in-chart notes; the paper build turns them off and uses captions
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True,
                     "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
                     "axes.spines.right": False, "figure.dpi": 150, "savefig.bbox": "tight"})
SHORT = {"Climatology": "Climatology", "Rising-flux rule": "Rising-flux rule",
         "Big-flare rule": "Big-flare rule", "Flare or rising-flux rule": "Flare or rising flux",
         "Logistic regression": "Logistic regression", "Gradient boosting (calibrated)": "Gradient boosting"}


def load_hourly():
    return pd.read_parquet(ROOT / "data" / "processed" / "hourly.parquet")


def timeline(d, ev, preds, start, end, fname, title):
    sl = d.loc[start:end]
    p = preds.loc[start:end]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 4.6), sharex=True, height_ratios=[1.4, 1])
    a1.semilogy(sl.index, 10 ** sl["p10_now"], color=BLUE, lw=1.4)
    a1.axhline(10, color=INK2, ls="--", lw=1)
    a1.text(sl.index[0], 13, "storm level, 10 pfu", color=INK2, fontsize=9)
    a1.set_ylabel(">10 MeV protons (pfu)")
    for s in ev.start[(ev.start >= start) & (ev.start <= end)]:
        for a in (a1, a2):
            a.axvline(s, color=ORANGE, lw=1, alpha=0.8)
    a2.fill_between(p.index, 0, p["gbm_24"], color=YELLOW, alpha=0.35, lw=0)
    a2.plot(p.index, p["gbm_24"], color=YELLOW, lw=1.4)
    a2.set_ylim(0, 1); a2.set_ylabel("Chance of a storm\nstarting in 24 h")
    if NOTES:
        a1.set_title(title, loc="left", color=INK, fontsize=11)
        a2.text(1.0, -0.32, "Orange lines: storm onsets from the CLEAR list. Gaps in the forecast: storm already in progress.",
                transform=a2.transAxes, ha="right", fontsize=8, color=INK2)
    fig.savefig(FIG / fname); plt.close(fig)


def tradeoff(res, fname, subtitle):
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.2), sharey=True)
    for ax, h in zip(axes, (6, 24)):
        r = res[(res.horizon_h == h) & (res.model != "Climatology")].copy()
        r["x"], r["y"] = r.false_episodes_per_year, r.event_POD * 100
        placed = []
        for _, row in r.sort_values("x").iterrows():
            ml = row.model.startswith(("Gradient", "Logistic"))
            col = BLUE if row.model.startswith("Gradient") else (AQUA if ml else INK2)
            ax.scatter(row.x, row.y, s=70, color=col, edgecolor="white", linewidth=1.5, zorder=3)
            near = [q for q in placed if abs(q[0] - row.x) < 0.6 and abs(q[1] - row.y) < 4]
            if near and abs(near[0][0] - row.x) < 0.05 and abs(near[0][1] - row.y) < 0.5:
                continue  # identical point, already labelled
            others = r[(abs(r.x - row.x) < 0.8) & (abs(r.y - row.y) < 5) & (abs(r.y - row.y) >= 0.5)]
            dy = -14 if (others.y > row.y).any() else 5
            dy = {(6, "Gradient"): -16, (24, "Logistic"): -16}.get((h, row.model.split()[0]), dy)
            same = r[(abs(r.x - row.x) < 0.05) & (abs(r.y - row.y) < 0.5)]
            label = " / ".join(SHORT[m] for m in same.model)
            ax.annotate(label, (row.x, row.y), xytext=(7, dy), textcoords="offset points", fontsize=9, color=INK)
            placed.append((row.x, row.y))
        ax.set_xlabel(f"False alarms per year (no storm within {h} h)")
        ax.set_xlim(0, r.x.max() * 1.45); ax.set_ylim(0, 105)
        ax.set_title(f"{h}-hour warnings", loc="left", color=INK, fontsize=11)
    axes[0].set_ylabel("Storms warned at least once beforehand (%)")
    if NOTES:
        fig.suptitle(subtitle, x=0.07, ha="left", color=INK2, fontsize=9, y=0.99)
    fig.savefig(FIG / fname); plt.close(fig)


def cycles(per, fname, h=6):
    per = per[per.horizon_h == h]
    names = ["Rising-flux rule", "Logistic regression", "Gradient boosting (calibrated)"]
    cols = [INK2, AQUA, BLUE]
    cyc = sorted(per.test_cycle.astype(str).unique())
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.5, 3.8))
    x = np.arange(len(cyc)); w = 0.26
    for j, (m, c) in enumerate(zip(names, cols)):
        g = per[per.model == m].set_index(per.test_cycle.astype(str)[per.model == m]).reindex(cyc)
        a1.bar(x + (j - 1) * w, 100 * g.storms_warned / g.storms, w - 0.03, color=c, label=SHORT[m])
        a2.bar(x + (j - 1) * w, g.false_episodes_per_year, w - 0.03, color=c)
    n = per[per.model == names[0]].set_index(per.test_cycle.astype(str)[per.model == names[0]]).reindex(cyc).storms
    a1.set_xticks(x, [f"Cycle {c}\n{int(k)} storms" for c, k in zip(cyc, n)])
    a2.set_xticks(x, [f"Cycle {c}" for c in cyc])
    a1.set_ylim(0, 100); a1.set_ylabel("Storms warned beforehand (%)")
    a2.set_ylabel("False alarms per year")
    fig.legend(*a1.get_legend_handles_labels(), frameon=False, fontsize=9, ncol=3, loc="upper right", bbox_to_anchor=(0.98, 1.04))
    if NOTES:
        a1.set_title(f"Each solar cycle held out in turn, {h}-hour warnings", loc="left", color=INK, fontsize=11, pad=14)
    a2.grid(axis="x", visible=False); a1.grid(axis="x", visible=False)
    fig.savefig(FIG / fname); plt.close(fig)


def reliability(preds, base, fname):
    y, p = preds["y24"].values, preds["gbm_24"].values
    ok = ~np.isnan(p)
    y, p = y[ok], p[ok]
    bins = np.array([0, .005, .01, .02, .05, .1, .2, .4, .7, 1.0])
    k = np.digitize(p, bins[1:-1])
    xs, ys, ns = [], [], []
    for i in range(len(bins) - 1):
        m = k == i
        if m.sum() >= 30:
            xs.append(p[m].mean()); ys.append(y[m].mean()); ns.append(m.sum())
    fig, ax = plt.subplots(figsize=(4.6, 4.4))
    ax.plot([0, 1], [0, 1], color=INK2, ls="--", lw=1)
    ax.plot(xs, ys, color=BLUE, lw=2, marker="o", ms=7, mec="white", mew=1.5)
    for x_, y_, n_ in zip(xs, ys, ns):
        if x_ < 0.1:
            continue
        ax.annotate(f"{n_:,}", (x_, y_), xytext=(5, -10), textcoords="offset points", fontsize=7, color=INK2)
    ax.set_xlabel("Forecast chance (24 h)"); ax.set_ylabel("How often a storm actually started")
    ax.set_xlim(0, 0.6); ax.set_ylim(0, 0.6)
    if NOTES:
        ax.set_title("Calibration on the 2012-2020 test years", loc="left", color=INK, fontsize=11)
        ax.text(0.02, 0.56, "Numbers: forecast hours in each bin", fontsize=8, color=INK2)
    fig.savefig(FIG / fname); plt.close(fig)


def leakage(leak, fname):
    fig, ax = plt.subplots(figsize=(6.2, 3.2))
    labels = ["Shuffled hours\n(random 5-fold)", "Blocked by 2-year\nchunks"]
    x = np.arange(2); w = 0.36
    for j, (m, c) in enumerate((("TSS", BLUE), ("HSS", ORANGE))):
        vals = leak[m].values
        ax.bar(x + (j - 0.5) * w, vals, w - 0.02, color=c, label=m)
        for xi, v in zip(x, vals):
            ax.text(xi + (j - 0.5) * w, v + 0.02, f"{v:.2f}", ha="center", fontsize=9, color=INK)
    ax.set_xticks(x, labels); ax.set_ylim(0, 1); ax.legend(frameon=False)
    if NOTES:
        ax.set_title("Same model, same data: the split changes the score", loc="left", color=INK, fontsize=11)
        ax.text(0, -0.28, "24-hour forecasts, 1986-2020, out-of-fold scores", transform=ax.transAxes, fontsize=8, color=INK2)
    fig.savefig(FIG / fname); plt.close(fig)


def importance(fname):
    imp = pd.read_csv(RES / "importance_main.csv", index_col=0).iloc[:, 0].head(12)[::-1]
    fig, ax = plt.subplots(figsize=(5.6, 3.8))
    ax.barh(imp.index, imp.values * 100, color=BLUE, height=0.7)
    ax.set_xlabel("Share of total split gain (%)")
    if NOTES:
        ax.set_title("What the 24-hour model leans on", loc="left", color=INK, fontsize=11)
    ax.grid(axis="y", visible=False)
    fig.savefig(FIG / fname); plt.close(fig)


def main():
    FIG.mkdir(exist_ok=True)
    d = load_hourly()
    ev = pd.read_csv(ROOT / "data" / "processed" / "events.csv", parse_dates=["start", "end"])
    preds = pd.read_csv(RES / "predictions_main.csv.gz", index_col=0, parse_dates=True)
    full = preds.reindex(d.loc["2012":"2020-03-04"].index)
    main = pd.read_csv(RES / "main_2012_2020.csv")
    timeline(d, ev, full, "2017-09-01", "2017-09-15", "sept_2017.png",
             "September 2017: the model's 24-hour storm chance before two big storms")
    timeline(d, ev, full, "2012-01-15", "2012-03-20", "early_2012.png",
             "January to March 2012: three storms and the quiet weeks between them")
    tradeoff(pd.read_csv(RES / "protons_only_2012_2025.csv"), "tradeoff.png",
             "Trained on 1986-2011, tested on 2012-2025: 77 storms (proton data only)")
    tradeoff(main, "tradeoff_xray_2012_2020.png",
             "With X-ray flare data, tested on 2012-2020: 36 storms")
    if (RES / "cycles_by_cycle.csv").exists():
        cycles(pd.read_csv(RES / "cycles_by_cycle.csv"), "cycles_6h.png")
    reliability(preds, main.query("model=='Climatology' and horizon_h==24").iloc[0], "reliability_24h.png")
    leakage(pd.read_csv(RES / "split_leakage.csv"), "split_leakage.png")
    importance("importance_24h.png")
    print("figures written")


if __name__ == "__main__":
    main()
