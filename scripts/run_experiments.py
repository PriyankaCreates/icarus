"""Run every experiment and write the tables in results/.

Main protocol (strictly time-ordered):
  * train  1986-02 to 2011-12  (solar cycles 22, 23 and the rise of 24)
  * test   2012-01 to 2020-03  (peak and decline of cycle 24), never touched
           while choosing anything
  * inside the training years, out-of-fold predictions from 2-year blocks with
    a 3-day embargo give the isotonic calibration and the warning threshold
"""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd

from _common import ROOT
from sepcast import metrics, models
from sepcast.labels import HORIZONS

RES = ROOT / "results"
TRAIN_END = "2011-12-31 23:00"
TEST_START = "2012-01-01 00:00"
XRS_END = "2020-03-04 23:00"
LAST = "2025-09-09 23:00"
EMBARGO = pd.Timedelta(days=3)
CYCLES = {"22": ("1986-09-01", "1996-08-01"), "23": ("1996-08-01", "2008-12-01"),
          "24": ("2008-12-01", "2019-12-01")}


def load():
    d = pd.read_parquet(ROOT / "data" / "processed" / "hourly.parquet")
    ev = pd.read_csv(ROOT / "data" / "processed" / "events.csv", parse_dates=["start", "end", "peak_time"])
    return d[d.eligible], ev


def blocked_oof(df: pd.DataFrame, feats, y: str, block_years: int = 2, seed: int = 0) -> np.ndarray:
    """Out-of-fold raw scores; each block is predicted by a model that never saw
    it or the 3 days on either side of it."""
    oof = np.full(len(df), np.nan)
    years = df.index.year
    for b0 in range(years.min(), years.max() + 1, block_years):
        val = (years >= b0) & (years < b0 + block_years)
        if not val.any():
            continue
        lo, hi = df.index[val].min() - EMBARGO, df.index[val].max() + EMBARGO
        tr = ~((df.index >= lo) & (df.index <= hi))
        m = models.gbm(seed).fit(df.loc[tr, feats], df.loc[tr, y])
        oof[val] = m.predict_proba(df.loc[val, feats])[:, 1]
    return oof


def fit_calibrated(train: pd.DataFrame, feats, y: str, seed: int = 0):
    oof = blocked_oof(train, feats, y, seed=seed)
    iso = models.fit_isotonic(oof, train[y].values)
    p_oof = iso.predict(oof)
    thr = metrics.best_threshold(train[y].values, p_oof, "HSS")
    full = models.gbm(seed).fit(train[feats], train[y])
    return models.Calibrated(full, iso, feats), thr, p_oof


def tune_rule(train, horizon, kind):
    y = train[f"y{horizon}"].values
    flare_grid = np.log10([1e-5, 2e-5, 5e-5, 1e-4, 2e-4, 5e-4])  # M1 .. X5
    pfu_grid = np.log10([0.5, 1, 2, 3, 5])
    best, arg = -1, None
    if kind == "flare":
        for a in flare_grid:
            s = metrics.scores(y, models.flare_rule(train, horizon, a))["HSS"]
            if s > best: best, arg = s, (a,)
    elif kind == "rising":
        for b in pfu_grid:
            s = metrics.scores(y, models.rising_flux_rule(train, b))["HSS"]
            if s > best: best, arg = s, (b,)
    else:
        for a in flare_grid:
            for b in pfu_grid:
                s = metrics.scores(y, models.combined_rule(train, horizon, a, b))["HSS"]
                if s > best: best, arg = s, (a, b)
    return arg


def apply_rule(df, horizon, kind, arg):
    if kind == "flare":
        return models.flare_rule(df, horizon, *arg)
    if kind == "rising":
        return models.rising_flux_rule(df, *arg)
    return models.combined_rule(df, horizon, *arg)


def evaluate(name, test, h, warn, prob, base, events, extra=None):
    y = test[f"y{h}"].values
    row = {"model": name, "horizon_h": h, **metrics.scores(y, warn)}
    if prob is not None:
        row.update(metrics.prob_scores(y, prob, base))
    row.update(metrics.event_level(test.index, warn, np.ones(len(test), bool), events, h))
    row.update(extra or {})
    return row


def main_experiment(d, ev, feats, test_end, tag):
    train = d.loc[:TRAIN_END]
    test = d.loc[TEST_START:test_end]
    rows, preds = [], pd.DataFrame(index=test.index)
    for h in HORIZONS:
        y = f"y{h}"
        base = train[y].mean()
        preds[y] = test[y].values
        rows.append(evaluate("Climatology", test, h, np.zeros(len(test), bool),
                             np.full(len(test), base), base, ev))
        kinds = ["rising"] + (["flare", "combined"] if "xl_max6" in feats else [])
        for kind in kinds:
            arg = tune_rule(train, h, kind)
            label = {"rising": "Rising-flux rule", "flare": "Big-flare rule", "combined": "Flare or rising-flux rule"}[kind]
            w = apply_rule(test, h, kind, arg)
            rows.append(evaluate(label, test, h, w, None, base, ev,
                                 {"rule_params": ";".join(f"{v:.2f}" for v in arg)}))
            preds[f"{kind}_{h}"] = w
        lr = models.logistic().fit(train[feats], train[y])
        lr_oof_thr_p = lr.predict_proba(train[feats])[:, 1]
        thr_lr = metrics.best_threshold(train[y].values, lr_oof_thr_p, "HSS")
        p_lr = lr.predict_proba(test[feats])[:, 1]
        rows.append(evaluate("Logistic regression", test, h, p_lr >= thr_lr, None, base, ev))
        cal, thr, _ = fit_calibrated(train, feats, y)
        p = cal.predict(test)
        preds[f"gbm_{h}"] = p
        rows.append(evaluate("Gradient boosting (calibrated)", test, h, p >= thr, p, base, ev,
                             {"threshold": thr}))
        if h == 24:
            imp = pd.Series(cal.model.booster_.feature_importance("gain"), index=feats)
            (imp / imp.sum()).sort_values(ascending=False).round(4).to_csv(RES / f"importance_{tag}.csv")
        print(f"  [{tag}] {h}h done")
    out = pd.DataFrame(rows)
    preds.to_csv(RES / f"predictions_{tag}.csv.gz")
    return out


def cycle_cv(d, ev, feats):
    rows = []
    for cyc, (a, b) in CYCLES.items():
        test = d.loc[a:b]
        lo, hi = pd.Timestamp(a) - EMBARGO, pd.Timestamp(b) + EMBARGO
        train = d.loc[:XRS_END]
        train = train[~((train.index >= lo) & (train.index <= hi))]
        cal, thr, _ = fit_calibrated(train, feats, "y24")
        p = cal.predict(test)
        r = evaluate("Gradient boosting (calibrated)", test, 24, p >= thr, p, train["y24"].mean(), ev)
        r["test_cycle"] = cyc
        rows.append(r)
        print(f"  cycle {cyc} done")
    return pd.DataFrame(rows)


def random_split_leak(d, feats):
    """What happens with the shuffled k-fold split many SEP papers use."""
    from sklearn.model_selection import KFold
    sub = d.loc[:XRS_END]
    y = sub["y24"].values
    rows = []
    for scheme in ("random 5-fold (shuffled hours)", "blocked by 2-year chunks"):
        if scheme.startswith("random"):
            oof = np.zeros(len(sub))
            for tr, va in KFold(5, shuffle=True, random_state=0).split(sub):
                m = models.gbm().fit(sub.iloc[tr][feats], y[tr])
                oof[va] = m.predict_proba(sub.iloc[va][feats])[:, 1]
        else:
            oof = blocked_oof(sub, feats, "y24")
        thr = metrics.best_threshold(y, oof, "HSS")
        r = {"split": scheme, **metrics.scores(y, oof >= thr), **metrics.prob_scores(y, oof, y.mean())}
        rows.append(r)
    return pd.DataFrame(rows)


def to_md(df: pd.DataFrame, cols) -> str:
    t = df[cols].copy()
    for c in t.columns:
        if t[c].dtype.kind == "f":
            t[c] = t[c].map(lambda v: "" if pd.isna(v) else f"{v:.2f}")
    head = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    return head + "\n".join("| " + " | ".join(str(v) for v in r) + " |" for r in t.values) + "\n"


def main():
    t0 = time.time()
    RES.mkdir(exist_ok=True)
    d, ev = load()
    cols = ["model", "horizon_h", "POD", "FAR", "TSS", "HSS", "BSS", "storms", "storms_warned",
            "median_lead_h", "false_episodes_per_year"]

    main_res = main_experiment(d.loc[:XRS_END], ev, models.ALL_FEATURES, XRS_END, "main")
    main_res.to_csv(RES / "main_2012_2020.csv", index=False)
    (RES / "main_2012_2020.md").write_text(to_md(main_res, cols))

    pr = main_experiment(d, ev, models.PROTON_FEATURES, LAST, "protons_only")
    pr.to_csv(RES / "protons_only_2012_2025.csv", index=False)
    (RES / "protons_only_2012_2025.md").write_text(to_md(pr, cols))

    cc = cycle_cv(d, ev, models.ALL_FEATURES)
    cc.to_csv(RES / "cycle_cv.csv", index=False)
    (RES / "cycle_cv.md").write_text(to_md(cc, ["test_cycle", "POD", "FAR", "TSS", "HSS", "BSS", "storms", "storms_warned"]))

    leak = random_split_leak(d, models.ALL_FEATURES)
    leak.to_csv(RES / "split_leakage.csv", index=False)
    (RES / "split_leakage.md").write_text(to_md(leak, ["split", "POD", "FAR", "TSS", "HSS", "BSS", "ROC_AUC"]))

    key = {"main_2012_2020": main_res.to_dict("records"), "protons_only": pr.to_dict("records"),
           "cycle_cv": cc.to_dict("records"), "split_leakage": leak.to_dict("records"),
           "n_events_total": int(len(ev))}
    (RES / "key_numbers.json").write_text(json.dumps(key, indent=1, default=float))
    print(to_md(main_res, cols)); print(to_md(pr, cols)); print(to_md(cc, ["test_cycle", "POD", "FAR", "TSS", "HSS", "BSS"]))
    print(to_md(leak, ["split", "POD", "FAR", "TSS", "HSS", "BSS", "ROC_AUC"]))
    print(f"done in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
