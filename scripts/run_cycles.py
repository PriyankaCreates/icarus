"""Hold out each solar cycle in turn, so nearly every storm in the CLEAR list
is a test storm once.

Protons-only features (the X-ray archive used here stops in March 2020, so
cycle 25 has no X-rays). For each held-out cycle the models are trained on the
other three cycles, with a 3-day gap at each edge, and every choice (rule
threshold, calibration, warning threshold) is made on the training cycles only.
Training on later cycles is not a real-time forecast; the past-to-future test
is the 2012-2025 one in run_experiments.py.

Writes results/cycles_*.csv/.md and results/cycles_key_numbers.json.
"""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd

from _common import ROOT
from run_experiments import EMBARGO, LAST, RES, load, to_md, tune_rule, apply_rule
from sepcast import metrics, models
from sepcast.labels import HORIZONS

CYCLES = {"22": ("1986-02-01", "1996-08-01"), "23": ("1996-08-01", "2008-12-01"),
          "24": ("2008-12-01", "2019-12-01"), "25": ("2019-12-01", "2025-09-10")}
FEATS = models.PROTON_FEATURES


def fit_calibrated(train, y, block_years=5):
    oof = np.full(len(train), np.nan)
    yrs = train.index.year
    for b0 in range(yrs.min(), yrs.max() + 1, block_years):
        val = (yrs >= b0) & (yrs < b0 + block_years)
        if not val.any():
            continue
        lo, hi = train.index[val].min() - EMBARGO, train.index[val].max() + EMBARGO
        tr = ~((train.index >= lo) & (train.index <= hi))
        m = models.gbm().fit(train.loc[tr, FEATS], train.loc[tr, y])
        oof[val] = m.predict_proba(train.loc[val, FEATS])[:, 1]
    iso = models.fit_isotonic(oof, train[y].values)
    thr = metrics.best_threshold(train[y].values, iso.predict(oof), "HSS")
    full = models.gbm().fit(train[FEATS], train[y])
    return models.Calibrated(full, iso, FEATS), thr


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def main():
    t0 = time.time()
    d, ev = load()
    d = d.loc[:LAST]
    rows = []
    for cyc, (a, b) in CYCLES.items():
        test = d.loc[a:pd.Timestamp(b) - pd.Timedelta("1h")]
        lo, hi = pd.Timestamp(a) - EMBARGO, pd.Timestamp(b) + EMBARGO
        train = d[~((d.index >= lo) & (d.index <= hi))]
        years = (test.index.max() - test.index.min()) / pd.Timedelta(days=365.25)
        for h in HORIZONS:
            y = f"y{h}"
            arg = tune_rule(train, h, "rising")
            w_rule = apply_rule(test, h, "rising", arg)
            lr = models.logistic().fit(train[FEATS], train[y])
            thr_lr = metrics.best_threshold(train[y].values, lr.predict_proba(train[FEATS])[:, 1], "HSS")
            w_lr = lr.predict_proba(test[FEATS])[:, 1] >= thr_lr
            cal, thr = fit_calibrated(train, y)
            p = cal.predict(test)
            for name, w, prob in (("Rising-flux rule", w_rule, None), ("Logistic regression", w_lr, None),
                                  ("Gradient boosting (calibrated)", p >= thr, p)):
                r = {"test_cycle": cyc, "model": name, "horizon_h": h, "years": years,
                     **metrics.scores(test[y].values, w),
                     **metrics.event_level(test.index, w, np.ones(len(test), bool), ev, h)}
                if prob is not None:
                    r.update(metrics.prob_scores(test[y].values, prob, train[y].mean()))
                rows.append(r)
            print(f"  cycle {cyc} {h}h done ({time.time()-t0:.0f}s)", flush=True)
    per = pd.DataFrame(rows)
    per.to_csv(RES / "cycles_by_cycle.csv", index=False)

    pooled = []
    for (m, h), g in per.groupby(["model", "horizon_h"], sort=False):
        k, n = int(g.storms_warned.sum()), int(g.storms.sum())
        lo, hi = wilson(k, n)
        fe, yrs = int(g.false_episodes.sum()), g.years.sum()
        pooled.append({"model": m, "horizon_h": h, "storms": n, "storms_warned": k,
                       "event_POD": k / n, "POD_95lo": lo, "POD_95hi": hi,
                       "false_alarms": fe, "years": yrs, "false_per_year": fe / yrs,
                       "episode_FAR": fe / g.warning_episodes.sum(),
                       "hourly_TSS_mean": g.TSS.mean(), "hourly_TSS_sd": g.TSS.std(),
                       "hourly_HSS_mean": g.HSS.mean(), "hourly_HSS_sd": g.HSS.std(),
                       "BSS_mean": g.BSS.mean() if "BSS" in g else np.nan})
    pooled = pd.DataFrame(pooled).sort_values(["horizon_h", "model"])
    pooled.to_csv(RES / "cycles_pooled.csv", index=False)
    cols = ["model", "horizon_h", "storms", "storms_warned", "event_POD", "POD_95lo", "POD_95hi",
            "false_per_year", "episode_FAR", "hourly_TSS_mean", "hourly_HSS_mean"]
    (RES / "cycles_pooled.md").write_text(to_md(pooled, cols))
    (RES / "cycles_by_cycle.md").write_text(to_md(per, ["test_cycle", "model", "horizon_h", "storms",
        "storms_warned", "false_episodes_per_year", "episode_FAR", "TSS", "HSS", "BSS"]))
    (RES / "cycles_key_numbers.json").write_text(json.dumps(
        {"pooled": pooled.to_dict("records"), "by_cycle": per.to_dict("records")}, indent=1, default=float))
    print(to_md(pooled, cols))
    print(f"done in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
