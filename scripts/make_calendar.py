"""Write docs/data/calendar.json: for every day from 2012 to 2025, whether a storm started that day and whether
the 6-hour model warned of it, and the days that held a false alarm. The forecasts are the strictly past-to-future
test (model trained on 1986-2011), not live ones; live days come from docs/data/track.json on the page itself.

Rules (the same as the repository's event scores): a storm is warned if a warning was issued in the 6 hours before
its onset. Warnings no more than 3 hours apart form one episode, and an episode is a false alarm if no storm starts
within 6 hours of its last warning; it is placed on the day it began. Warnings issued during a storm, or when the
>10 MeV flux was already at 10 pfu, are not counted.

    python scripts/make_calendar.py
"""
from __future__ import annotations

import json

import pandas as pd

from _common import ROOT

H = 6
GAP = pd.Timedelta(hours=3)


def main() -> None:
    p = pd.read_csv(ROOT / "results" / "predictions_protons_only.csv.gz", index_col=0, parse_dates=True)
    ev = pd.read_csv(ROOT / "data" / "processed" / "events.csv", parse_dates=["start", "end"])
    thr = next(r["threshold"] for r in json.loads((ROOT / "results" / "key_numbers.json").read_text())["protons_only"]
               if r["model"].startswith("Gradient") and r["horizon_h"] == H)
    hourly = pd.read_parquet(ROOT / "data" / "processed" / "hourly.parquet")
    high = ((10 ** hourly["p10_now"]) >= 10).reindex(p.index, fill_value=False)
    t0, t1 = p.index.min(), p.index.max()
    ev = ev[(ev.start >= t0 + pd.Timedelta(hours=H)) & (ev.start <= t1)]
    in_storm = pd.Series(False, index=p.index)
    for s, e in zip(ev.start, ev.end):
        in_storm.loc[s:e] = True
    warn = p.index[(p[f"gbm_{H}"] >= thr) & ~high & ~in_storm].to_series()

    storms = []
    for s in ev.start:
        w = warn[(warn >= s - pd.Timedelta(hours=H)) & (warn < s)]
        storms.append({"onset": s.strftime("%Y-%m-%dT%H:%MZ"), "warned": bool(len(w)),
                       "lead_h": round((s - w.iloc[0]) / pd.Timedelta(hours=1), 1) if len(w) else None})
    false = []
    if len(warn):
        for _, g in warn.groupby((warn.diff() > GAP).cumsum()):
            nxt = ev.start[ev.start > g.iloc[0]]
            if nxt.empty or nxt.iloc[0] - g.iloc[-1] > pd.Timedelta(hours=H):
                false.append(g.iloc[0].strftime("%Y-%m-%dT%H:%MZ"))
    out = {"model": "6-hour model, trained on 1986-2011, tested on 2012-2025", "threshold": thr,
           "from": t0.strftime("%Y-%m-%d"), "to": t1.strftime("%Y-%m-%d"), "storms": storms, "false_alarms": false}
    (ROOT / "docs" / "data" / "calendar.json").write_text(json.dumps(out, indent=0))
    print(len(storms), "storms,", sum(s["warned"] for s in storms), "warned,", len(false), "false alarms")


if __name__ == "__main__":
    main()
