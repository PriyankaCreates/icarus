"""Write the static data the live page needs besides the daily forecast:

  docs/data/replay_2017.json  hourly replay of 3-15 September 2017
  docs/data/results.json      headline test results, read from results/
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from _common import ROOT
from sepcast import features, live
from sepcast.labels import HORIZONS

DOCS = ROOT / "docs" / "data"


def replay():
    s = pd.read_csv(ROOT / "data" / "sample" / "sept2017_5min.csv.gz", index_col=0, parse_dates=True)
    f = features.build_features(s[["p10", "p30", "p50", "p100"]], s[["xl", "xs"]])
    f = f.loc["2017-09-03":"2017-09-15 23:00"]
    storm = (f["p10_last"] >= 1).values
    out = {"time": [t.strftime("%Y-%m-%dT%H:%MZ") for t in f.index],
           "p10_pfu": [round(float(10 ** v), 3) for v in f["p10_last"]],
           "xray_wm2": [float(f"{10 ** v:.3e}") for v in f["xl_max30m"]],
           "storm_in_progress": storm.astype(int).tolist()}
    for h in HORIZONS:
        m = live.PortableModel(ROOT / "models" / f"sepcast_{h}h.json")
        p = m.predict(f)
        out[f"prob{h}"] = [None if st else round(float(v), 4) for v, st in zip(p, storm)]
        out[f"threshold{h}"] = round(m.threshold, 4)
    ev = pd.read_csv(ROOT / "data" / "processed" / "events.csv", parse_dates=["start", "peak_time"])
    ev = ev[(ev.start >= "2017-09-03") & (ev.start <= "2017-09-15")]
    out["onsets"] = [t.strftime("%Y-%m-%dT%H:%MZ") for t in ev.start]
    return out


def results():
    cyc = pd.read_csv(ROOT / "results" / "cycles_pooled.csv")
    p25 = pd.read_csv(ROOT / "results" / "protons_only_2012_2025.csv")
    g = lambda df, m, h: df[(df.model == m) & (df.horizon_h == h)].iloc[0]
    gb, rule = "Gradient boosting (calibrated)", "Rising-flux rule"
    a, b = g(cyc, gb, 6), g(cyc, rule, 6)
    c, d = g(p25, gb, 6), g(p25, rule, 6)
    return {
        "cycles_6h": {"storms": int(a.storms), "warned": int(a.storms_warned), "false_per_year": round(a.false_per_year, 1),
                      "rule_warned": int(b.storms_warned), "rule_false_per_year": round(b.false_per_year, 1)},
        "test_2012_2025_6h": {"storms": int(c.storms), "warned": int(c.storms_warned),
                              "false_per_year": round(c.false_episodes_per_year, 1),
                              "rule_warned": int(d.storms_warned), "rule_false_per_year": round(d.false_episodes_per_year, 1),
                              "median_lead_h": round(c.median_lead_h, 1)},
    }


def main():
    DOCS.mkdir(parents=True, exist_ok=True)
    (DOCS / "replay_2017.json").write_text(json.dumps(replay()))
    (DOCS / "results.json").write_text(json.dumps(results(), indent=1))
    print(json.dumps(results(), indent=1))


if __name__ == "__main__":
    main()
