"""Score Icarus and UMASEP-10 the way Nunez (2022, Universe 8, 35) scored UMASEP-10 v2 over solar cycles 22-24.

Rules taken from that paper:
- a storm (>10 MeV protons above 10 pfu) is a hit if it was forecast with a warning time of at least 1 minute,
  warning time being the storm's start time minus the time the forecast was issued;
- a forecast with no storm after it is a false alarm; POD = H/(H+M), FAR = F/(F+H);
- the paper reports the mean (AWT) and median (MWT) warning time, and CSI = (1/POD + 1/(1-FAR) - 1)^-1.
The paper gives no forecast window. Here a forecast is an episode of warnings (warnings no more than 3 h apart),
and it counts for a storm that starts at least 1 minute after its first warning and no more than 24 h after its
last one; the paper's longest warning times are about 22 h. Warnings issued during a storm, or when protons are
already at 10 pfu, are left out for both models, as in the main comparison.

Part 1 scores live UMASEP and Icarus over 2020-2025 (Scoreboard archive). Part 2 scores Icarus, each solar cycle
held out, over cycles 22-24, the cycles of the paper. Results go to results/scoreboard/ (not published).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare_scoreboard as cs  # noqa: E402

MIN_WARN = pd.Timedelta(minutes=1)
WINDOW = pd.Timedelta(hours=24)
GAP = pd.Timedelta(hours=3)
# the paper's own numbers, for the table (Nunez 2022, Universe 8, 35)
PAPER = {"cycles 22-24 (paper)": {"storms": 213, "hits": 175, "forecasts": 223, "false": 48, "POD": 0.8216,
                                  "FAR": 0.2152, "AWT_h": 3 + 15 / 60, "MWT_h": 1 + 20 / 60},
         "cycle 24 (paper)": {"storms": 45, "hits": 41, "forecasts": 47, "false": 6, "POD": 41 / 45, "FAR": 6 / 47,
                              "AWT_h": 2 + 46 / 60}}


def nunez(times: pd.Series, starts: pd.Series) -> dict:
    times = pd.Series(sorted(times)).reset_index(drop=True)
    starts = pd.Series(sorted(starts)).reset_index(drop=True)
    eps = []
    if len(times):
        g = (times.diff() > GAP).cumsum()
        eps = [(grp.iloc[0], grp.iloc[-1]) for _, grp in times.groupby(g)]
    used, warn_h, false = set(), [], 0
    for first, last in eps:
        ok = starts[(starts >= first + MIN_WARN) & (starts <= last + WINDOW)]
        if ok.empty:
            false += 1
    for i, s in starts.items():
        w = [first for first, last in eps if first <= s - MIN_WARN and s <= last + WINDOW]
        if w:
            used.add(i)
            warn_h.append((s - min(w)) / pd.Timedelta(hours=1))
    H, n, F = len(used), len(starts), false
    pod = H / n if n else np.nan
    far = F / (F + H) if (F + H) else np.nan
    csi = 1 / (1 / pod + 1 / (1 - far) - 1) if pod and far < 1 else np.nan
    return {"storms": n, "hits": H, "forecasts": len(eps), "false": F, "POD": pod, "FAR": far,
            "AWT_h": float(np.mean(warn_h)) if warn_h else np.nan,
            "MWT_h": float(np.median(warn_h)) if warn_h else np.nan, "CSI": csi}


def part1() -> pd.DataFrame:
    df = cs.load_listings()
    preds = pd.read_csv(cs.ROOT / "results" / "predictions_protons_only.csv.gz", index_col=0, parse_dates=True)
    ev = pd.read_csv(cs.ROOT / "data" / "processed" / "events.csv", parse_dates=["start", "end"])
    thr = {r["horizon_h"]: r["threshold"] for r in
           json.loads((cs.ROOT / "results" / "key_numbers.json").read_text())["protons_only"]
           if r["model"].startswith("Gradient")}
    p = preds.loc[cs.START:]
    ran, _ = cs.hourly(df, p.index)
    idx = p.index[ran]
    t0, t1 = idx.min(), idx.max()
    cover = pd.Series(ran, index=p.index)
    hourly_d = pd.read_parquet(cs.ROOT / "data" / "processed" / "hourly.parquet")
    high = (10 ** hourly_d["p10_now"]) >= 10
    # storms with UMASEP running for at least 90% of the 24 h before onset
    starts = pd.Series([s for s in ev.start if s - WINDOW >= t0 and s <= t1
                        and cover.loc[s - WINDOW: s].mean() >= 0.9])
    wt = df.issued[df.bytes >= cs.SMALL]
    at_level = high.reindex(pd.DatetimeIndex(wt.dt.floor("h")), fill_value=False).values
    wt = wt[~cs.in_storm(wt, ev) & ~at_level & (wt >= t0) & (wt <= t1)]
    rows = [{"part": "2020-2025, live archive", "model": "UMASEP-10 (Scoreboard, real time)", **nunez(wt, starts)}]
    ok = ran & ~high.reindex(p.index, fill_value=False).values
    for h in (24, 6):
        w = p.index[ok & (p[f"gbm_{h}"].values >= thr[h])].to_series()
        w = w[~cs.in_storm(w, ev)]
        rows.append({"part": "2020-2025, live archive", "model": f"Icarus ({h} h model, re-run on archived data)",
                     **nunez(w, starts)})
        r = p.index[ok & p[f"rising_{h}"].values].to_series()
        r = r[~cs.in_storm(r, ev)]
        rows.append({"part": "2020-2025, live archive", "model": f"Rising-flux rule ({h} h)", **nunez(r, starts)})
    return pd.DataFrame(rows)


def part2() -> pd.DataFrame:
    f = cs.ROOT / "results" / "cycles_predictions_22_24.parquet"
    if not f.exists():
        return pd.DataFrame()
    cp = pd.read_parquet(f)
    ev = pd.read_csv(cs.ROOT / "data" / "processed" / "events.csv", parse_dates=["start", "end"])
    hourly_d = pd.read_parquet(cs.ROOT / "data" / "processed" / "hourly.parquet")
    high = ((10 ** hourly_d["p10_now"]) >= 10).reindex(cp.index, fill_value=False).values
    rows = []
    groups = [(c, cp[cp.cycle == c]) for c in ("22", "23", "24")] + [("22-24", cp)]
    for name, g in groups:
        hi = high[cp.index.get_indexer(g.index)]
        starts = ev.start[(ev.start >= g.index.min() + WINDOW) & (ev.start <= g.index.max())]
        for h in (24, 6):
            w = g.index[(g[f"p{h}"].values >= g[f"thr{h}"].values) & ~hi].to_series()
            w = w[~cs.in_storm(w, ev)]
            rows.append({"part": f"cycle {name}, held out", "model": f"Icarus ({h} h model)", **nunez(w, starts)})
            r = g.index[g[f"rule{h}"].values & ~hi].to_series()
            r = r[~cs.in_storm(r, ev)]
            rows.append({"part": f"cycle {name}, held out", "model": f"Rising-flux rule ({h} h)", **nunez(r, starts)})
    for k, v in PAPER.items():
        v = {**v, "CSI": 1 / (1 / v["POD"] + 1 / (1 - v["FAR"]) - 1)}
        rows.append({"part": k, "model": "UMASEP-10 v2 (Nunez 2022, published)", **v})
    return pd.DataFrame(rows)


def main():
    out = pd.concat([part1(), part2()], ignore_index=True)
    cs.OUT.mkdir(parents=True, exist_ok=True)
    out.to_csv(cs.OUT / "nunez2022_rules.csv", index=False)
    print(out.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
