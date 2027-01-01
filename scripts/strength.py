"""How strong will a proton storm get?

For every storm in the CLEAR list, forecast from GOES data alone, at three times:
the last full hour before onset, and 1 and 3 hours after it. Targets:

  * S2: the >10 MeV peak reaches 100 pfu
  * S3: the peak reaches 1,000 pfu
  * the peak itself, as log10 pfu

Each solar cycle is held out in turn (22 to 25 with protons only; 22 to 24 with
X-rays, which stop in March 2020). Every fit uses the other cycles only.

Forecasts compared:
  * climatology: the share of training storms above the threshold
  * peak so far: a logistic curve on the highest >10 MeV level of the last 6 hours
    (for the peak itself: the peak so far times the training storms' median growth)
  * big flare: a logistic curve on the largest X-ray flare of the last 24 hours,
    the old rule of thumb that bigger flares bring bigger storms
  * logistic regression on all features, standardised, with a ridge penalty
  * a small gradient-boosted model (shallow trees, many storms per leaf)

Scores: Brier score, Brier skill score against climatology, ROC AUC, and for the
peak, the mean absolute error in decades (factors of ten). Intervals come from
resampling storms. The source location of the flare, which matters a lot, is not
used, because it is not in the GOES data.

    python scripts/strength.py

Writes results/strength.csv, results/strength_peak.csv, results/strength_paired.csv,
results/strength_storms.csv.gz and results/strength.md.
"""
from __future__ import annotations

import json
import warnings

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from _common import ROOT

warnings.filterwarnings("ignore", category=FutureWarning)
RES = ROOT / "results"
CYCLES = {"22": ("1986-01-01", "1996-08-01"), "23": ("1996-08-01", "2008-12-01"),
          "24": ("2008-12-01", "2019-12-01"), "25": ("2019-12-01", "2030-01-01")}
LEADS = {"before onset": 0, "onset + 1 h": 1, "onset + 3 h": 3}
THRESH = {"S2 (100 pfu)": 100.0, "S3 (1,000 pfu)": 1000.0}
P_FEATS = ["p10_now", "p10_max6", "p10_d3", "p30_now", "p100_now", "hard_30_10", "hard_100_10",
           "p10_enh", "p10_max72"]
X_FEATS = ["xl_max6", "xl_max24", "xl_fluence24", "xs_xl_ratio6", "hrs_since_m1", "n_m1_hours72"]
N_BOOT = 1000


def logreg(C=1.0):
    try:
        lr = LogisticRegression(alpha=1.0 / C, max_iter=2000)
    except TypeError:
        lr = LogisticRegression(C=C, max_iter=2000)
    return make_pipeline(StandardScaler(), lr)


def gbm():
    import lightgbm as lgb
    return lgb.LGBMClassifier(n_estimators=150, learning_rate=0.05, num_leaves=4, min_child_samples=10,
                              subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=5.0,
                              random_state=0, verbose=-1, n_jobs=4)


def storm_table():
    ev = pd.read_csv(ROOT / "data" / "processed" / "events.csv", parse_dates=["start", "end", "peak_time"])
    d = pd.read_parquet(ROOT / "data" / "processed" / "hourly.parquet")
    ev["cycle"] = pd.cut(ev.start, pd.to_datetime([v[0] for v in CYCLES.values()] + ["2030-01-01"]),
                         labels=list(CYCLES), right=False).astype(str)
    ev["log_peak"] = np.log10(ev.peak_pfu)
    rows = []
    for lead, k in LEADS.items():
        t = ev.start.dt.floor("h") + pd.Timedelta(hours=k)
        f = d.reindex(t)[P_FEATS + X_FEATS].reset_index(drop=True)
        r = pd.concat([ev.reset_index(drop=True), f], axis=1)
        r["lead"] = lead
        r["t"] = t.values
        r["peak_so_far"] = 10 ** r.p10_max6
        r["peaked_by_then"] = r.peak_time <= r.t
        rows.append(r)
    return pd.concat(rows, ignore_index=True)


def fit_predict(train, test, feats, target, kind):
    y = train[target].to_numpy()
    if kind == "climatology":
        return np.full(len(test), y.mean())
    if y.min() == y.max():
        return np.full(len(test), float(y[0]))
    if kind == "peak so far":
        m = logreg(1e4).fit(train[["p10_max6"]], y)
        return m.predict_proba(test[["p10_max6"]])[:, 1]
    if kind == "big flare":
        m = logreg(1e4).fit(train[["xl_max24"]], y)
        return m.predict_proba(test[["xl_max24"]])[:, 1]
    if kind == "logistic":
        m = logreg(0.5).fit(train[feats], y)
        return m.predict_proba(test[feats])[:, 1]
    m = gbm().fit(train[feats], y)
    return m.predict_proba(test[feats])[:, 1]


def boot(y, p, ref, seed=0):
    rng = np.random.default_rng(seed)
    n = len(y)
    bss, auc = [], []
    for _ in range(N_BOOT):
        s = rng.integers(0, n, n)
        ys, ps, rs = y[s], p[s], ref[s]
        br = np.mean((rs - ys) ** 2)
        bss.append(1 - np.mean((ps - ys) ** 2) / br if br > 0 else np.nan)
        if 0 < ys.sum() < n:
            auc.append(roc_auc_score(ys, ps))
    return (np.nanpercentile(bss, 2.5), np.nanpercentile(bss, 97.5),
            np.percentile(auc, 2.5), np.percentile(auc, 97.5))


def run(tab, feature_set):
    feats = P_FEATS + (X_FEATS if feature_set == "with X-rays" else [])
    cycles = list(CYCLES) if feature_set == "protons only" else ["22", "23", "24"]
    kinds = ["climatology", "peak so far"] + (["big flare"] if feature_set == "with X-rays" else []) + \
            ["logistic", "gradient boosting"]
    res, peak_rows, preds = [], [], []
    for lead in LEADS:
        t = tab[(tab.lead == lead) & tab.cycle.isin(cycles)].dropna(subset=feats).copy()
        for name, thr in THRESH.items():
            t["y"] = (t.peak_pfu >= thr).astype(int)
            out = {k: np.empty(len(t)) for k in kinds}
            for c in cycles:
                te = (t.cycle == c).to_numpy()
                for k in kinds:
                    out[k][te] = fit_predict(t[~te], t[te], feats, "y", k)
            y = t.y.to_numpy()
            known = (t.peak_so_far >= thr).to_numpy()
            for k in kinds:
                p = out[k]
                bs = np.mean((p - y) ** 2)
                bs_ref = np.mean((out["climatology"] - y) ** 2)
                lo, hi, alo, ahi = boot(y, p, out["climatology"])
                res.append({"features": feature_set, "lead": lead, "target": name, "forecast": k,
                            "storms": len(y), "above": int(y.sum()), "already_above": int(known.sum()),
                            "Brier": bs, "BSS": 1 - bs / bs_ref, "BSS_lo": lo, "BSS_hi": hi,
                            "ROC_AUC": roc_auc_score(y, p) if k != "climatology" else 0.5,
                            "AUC_lo": alo, "AUC_hi": ahi,
                            "AUC_not_yet_above": roc_auc_score(y[~known], p[~known])
                            if k != "climatology" and 0 < y[~known].sum() < (~known).sum() else np.nan,
                            "POD_at_50": float(((p >= 0.5) & (y == 1)).sum() / max(y.sum(), 1)),
                            "FAR_at_50": float(((p >= 0.5) & (y == 0)).sum() / max((p >= 0.5).sum(), 1))})
                pr = t[["start", "cycle", "peak_pfu"]].copy()
                pr["lead"], pr["target"], pr["forecast"], pr["p"] = lead, name, k, p
                pr["features"] = feature_set
                preds.append(pr)
        # the peak itself, in decades
        y = t.log_peak.to_numpy()
        est = {"climatology": np.empty(len(t)), "peak so far x median growth": np.empty(len(t)),
               "ridge regression": np.empty(len(t))}
        for c in cycles:
            te = (t.cycle == c).to_numpy()
            tr = t[~te]
            est["climatology"][te] = np.median(tr.log_peak)
            growth = np.median(tr.log_peak - tr.p10_max6)
            est["peak so far x median growth"][te] = np.maximum(t.p10_max6[te] + growth, t.p10_max6[te])
            m = make_pipeline(StandardScaler(), Ridge(alpha=10.0)).fit(tr[feats], tr.log_peak)
            est["ridge regression"][te] = np.maximum(m.predict(t[te][feats]), t.p10_max6[te])
        if lead == "onset + 3 h" and feature_set == "with X-rays":
            ps = t[["start", "cycle", "peak_pfu", "log_peak"]].copy()
            ps["pred"] = est["ridge regression"]
            ps.to_csv(RES / "strength_peak_storms.csv", index=False)
        rng = np.random.default_rng(0)
        for k, e in est.items():
            err = np.abs(e - y)
            bs = [np.mean(err[rng.integers(0, len(err), len(err))]) for _ in range(N_BOOT)]
            peak_rows.append({"features": feature_set, "lead": lead, "forecast": k, "storms": len(y),
                              "MAE_decades": float(err.mean()), "MAE_lo": float(np.percentile(bs, 2.5)),
                              "MAE_hi": float(np.percentile(bs, 97.5)),
                              "within_factor_3": float(np.mean(err <= np.log10(3))),
                              "correlation": float(np.corrcoef(e, y)[0, 1]) if np.std(e) > 0 else np.nan})
    return pd.DataFrame(res), pd.DataFrame(peak_rows), pd.concat(preds, ignore_index=True)


def paired(preds):
    """Skill of the logistic model measured against the better of the simple forecasts
    (peak so far, big flare), with a storm bootstrap: 1 - Brier(logistic) / Brier(best simple)."""
    rng = np.random.default_rng(0)
    rows = []
    for (fs, lead, target), g in preds.groupby(["features", "lead", "target"], sort=False):
        w = g.pivot_table(index="start", columns="forecast", values="p")
        y = (g.groupby("start").peak_pfu.first().reindex(w.index) >= THRESH[target]).astype(float).to_numpy()
        simple = [c for c in ("peak so far", "big flare") if c in w]
        best = min(simple, key=lambda c: np.mean((w[c].to_numpy() - y) ** 2))
        a = (w["logistic"].to_numpy() - y) ** 2
        b = (w[best].to_numpy() - y) ** 2
        bs = [1 - a[i].sum() / b[i].sum() for i in (rng.integers(0, len(y), len(y)) for _ in range(N_BOOT))]
        rows.append({"features": fs, "lead": lead, "target": target, "best_simple": best,
                     "BSS_vs_best_simple": 1 - a.sum() / b.sum(),
                     "lo": float(np.percentile(bs, 2.5)), "hi": float(np.percentile(bs, 97.5))})
    return pd.DataFrame(rows)


def main():
    tab = storm_table()
    out = [run(tab, fs) for fs in ("protons only", "with X-rays")]
    res = pd.concat([o[0] for o in out], ignore_index=True)
    peak = pd.concat([o[1] for o in out], ignore_index=True)
    preds = pd.concat([o[2] for o in out], ignore_index=True)
    res.to_csv(RES / "strength.csv", index=False)
    peak.to_csv(RES / "strength_peak.csv", index=False)
    preds.to_csv(RES / "strength_storms.csv.gz", index=False)
    lines = ["# Storm strength, each solar cycle held out", "",
             "| features | lead | target | forecast | storms | above | already above | BSS (95%) | ROC AUC (95%) | AUC, not yet above |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in res.itertuples():
        lines.append(f"| {r.features} | {r.lead} | {r.target} | {r.forecast} | {r.storms} | {r.above} | "
                     f"{r.already_above} | {r.BSS:.2f} ({r.BSS_lo:.2f} to {r.BSS_hi:.2f}) | "
                     f"{r.ROC_AUC:.2f} ({r.AUC_lo:.2f} to {r.AUC_hi:.2f}) | "
                     f"{'' if pd.isna(r.AUC_not_yet_above) else f'{r.AUC_not_yet_above:.2f}'} |")
    lines += ["", "# Peak, error in decades", "",
              "| features | lead | forecast | storms | mean abs error (95%) | within a factor of 3 | correlation |",
              "|---|---|---|---|---|---|---|"]
    for r in peak.itertuples():
        lines.append(f"| {r.features} | {r.lead} | {r.forecast} | {r.storms} | {r.MAE_decades:.2f} "
                     f"({r.MAE_lo:.2f} to {r.MAE_hi:.2f}) | {r.within_factor_3:.0%} | {r.correlation:.2f} |")
    pr = paired(preds)
    pr.to_csv(RES / "strength_paired.csv", index=False)
    lines += ["", "# Logistic regression against the better simple forecast", "",
              "| features | lead | target | better simple forecast | skill (95%) |", "|---|---|---|---|---|"]
    for r in pr.itertuples():
        lines.append(f"| {r.features} | {r.lead} | {r.target} | {r.best_simple} | {r.BSS_vs_best_simple:.2f} ({r.lo:.2f} to {r.hi:.2f}) |")
    (RES / "strength.md").write_text("\n".join(lines) + "\n")
    (RES / "strength_key_numbers.json").write_text(json.dumps(
        {"thresholds": res.to_dict("records"), "peak": peak.to_dict("records")}, indent=1, default=float))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
