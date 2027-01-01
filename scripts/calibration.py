"""Check whether the forecast probabilities mean what they say.

For the two past-to-future tests (train 1986-2011; test 2012 to September 2025 on
proton features only, and 2012 to March 2020 with X-rays too, the feature set of
the live forecast), and for each horizon:

  * out-of-fold raw scores inside the training years (2-year blocks, 3-day gap),
    exactly as run_experiments.py makes them;
  * three ways to turn the model's score into a probability, each fitted on those
    training-year scores only: none (the raw score), isotonic regression (what
    Icarus uses) and Platt scaling (a logistic curve on the log-odds of the score);
  * on the test years: Brier score, Brier skill score against climatology (the
    training-year storm rate) and against the best rule on the training years read as a 0/1
    forecast, the reliability and resolution terms of the Brier score, ROC AUC,
    and a reliability table with 95% intervals. Skill intervals come from a
    bootstrap over 27-day blocks (one solar rotation), because hours next to each
    other are not independent.

The same reliability check is then run on the held-out solar cycles
(results/cycles_predictions_22_24.parquet), where each cycle was forecast by
models trained on the other cycles.

Nothing here looks at the test years while fitting.

    python scripts/calibration.py

Writes results/calibration.csv, results/calibration_reliability.csv,
results/calibration_cycles.csv and results/calibration.md.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

from _common import ROOT
from sepcast import metrics, models
from sepcast.labels import HORIZONS

import run_experiments as rx

RES = ROOT / "results"
BINS = np.array([0, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.35, 0.5, 0.7, 1.0000001])
BLOCK_DAYS = 27
N_BOOT = 1000


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


class Platt:
    def __init__(self, raw, y):
        try:  # newer scikit-learn names the penalty strength alpha
            lr = LogisticRegression(alpha=1e-6, max_iter=1000)
        except TypeError:
            lr = LogisticRegression(C=1e6, max_iter=1000)
        self.lr = lr.fit(logit(raw)[:, None], y)

    def predict(self, raw):
        return self.lr.predict_proba(logit(raw)[:, None])[:, 1]


def wilson(k, n, z=1.96):
    if n == 0:
        return np.nan, np.nan
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def reliability(y, p):
    y = np.asarray(y, float); p = np.asarray(p, float)
    k = np.clip(np.digitize(p, BINS) - 1, 0, len(BINS) - 2)
    rows = []
    for b in range(len(BINS) - 1):
        m = k == b
        n = int(m.sum())
        if n == 0:
            continue
        hits = int(y[m].sum())
        lo, hi = wilson(hits, n)
        rows.append({"bin_lo": BINS[b], "bin_hi": min(BINS[b + 1], 1.0), "n": n, "storm_hours": hits,
                     "mean_forecast": float(p[m].mean()), "observed": hits / n, "obs_lo": lo, "obs_hi": hi})
    return pd.DataFrame(rows)


def decomposition(y, p):
    """Binned Murphy decomposition: Brier ~ reliability - resolution + uncertainty."""
    r = reliability(y, p)
    n, obar = len(y), float(np.mean(y))
    rel = float((r.n * (r.mean_forecast - r.observed) ** 2).sum() / n)
    res = float((r.n * (r.observed - obar) ** 2).sum() / n)
    return {"reliability": rel, "resolution": res, "uncertainty": obar * (1 - obar)}


def block_ids(index):
    t0 = index.min()
    return ((index - t0) / pd.Timedelta(days=BLOCK_DAYS)).astype(int).to_numpy()


def boot_bss(y, p, ref, blocks, seed=0):
    """95% interval for 1 - Brier(p)/Brier(ref), resampling whole 27-day blocks."""
    rng = np.random.default_rng(seed)
    y = np.asarray(y, float)
    se_p = (np.asarray(p, float) - y) ** 2
    se_r = (np.asarray(ref, float) - y) ** 2
    ub = np.unique(blocks)
    sp = pd.Series(se_p).groupby(blocks).sum().reindex(ub).to_numpy()
    sr = pd.Series(se_r).groupby(blocks).sum().reindex(ub).to_numpy()
    out = np.empty(N_BOOT)
    for i in range(N_BOOT):
        s = rng.integers(0, len(ub), len(ub))
        out[i] = 1 - sp[s].sum() / sr[s].sum()
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


def past_to_future(feats, test_end, tag):
    d, _ = rx.load()
    train = d.loc[:rx.TRAIN_END]
    test = d.loc[rx.TEST_START:test_end]
    blocks = block_ids(test.index)
    rows, rel_rows, check = [], [], {}
    for h in HORIZONS:
        y = f"y{h}"
        ytr, yte = train[y].to_numpy(), test[y].to_numpy()
        base = float(ytr.mean())
        oof = rx.blocked_oof(train, feats, y)
        iso = models.fit_isotonic(oof, ytr)
        platt = Platt(oof, ytr)
        full = models.gbm(0).fit(train[feats], train[y])
        raw = full.predict_proba(test[feats])[:, 1]
        kinds = ["rising"] + (["flare", "combined"] if "xl_max6" in feats else [])
        best = max(kinds, key=lambda k: metrics.scores(ytr, rx.apply_rule(train, h, k, rx.tune_rule(train, h, k)))["HSS"])
        rule = rx.apply_rule(test, h, best, rx.tune_rule(train, h, best)).astype(float)
        clim = np.full(len(test), base)
        fc = {"Raw model score": raw, "Isotonic (used by Icarus)": iso.predict(raw),
              "Platt scaling": platt.predict(raw), "Best rule (0/1)": rule, "Climatology": clim}
        check[h] = fc["Isotonic (used by Icarus)"]
        for name, p in fc.items():
            bs = metrics.brier(yte, p)
            r = {"test": tag, "horizon_h": h, "forecast": name, "rule": best, "Brier": bs,
                 "BSS_vs_climatology": 1 - bs / metrics.brier(yte, clim),
                 "BSS_vs_rule": 1 - bs / metrics.brier(yte, rule),
                 "mean_forecast": float(np.mean(p)), "observed_rate": float(yte.mean()),
                 "ROC_AUC": float(roc_auc_score(yte, p)) if name != "Climatology" else 0.5,
                 **decomposition(yte, p)}
            if name not in ("Climatology",):
                r["BSS_clim_lo"], r["BSS_clim_hi"] = boot_bss(yte, p, clim, blocks)
            if name == "Platt scaling":
                ref = fc["Isotonic (used by Icarus)"]
                r["BSS_vs_isotonic"] = 1 - bs / metrics.brier(yte, ref)
                r["BSS_iso_lo"], r["BSS_iso_hi"] = boot_bss(yte, p, ref, blocks)
            rows.append(r)
            if name in ("Raw model score", "Isotonic (used by Icarus)", "Platt scaling"):
                rr = reliability(yte, p); rr.insert(0, "forecast", name); rr.insert(0, "horizon_h", h); rr.insert(0, "test", tag)
                rel_rows.append(rr)
        print(f"  {tag} {h} h done", flush=True)
    return pd.DataFrame(rows), pd.concat(rel_rows, ignore_index=True), test.index, check


def held_out_cycles():
    p = pd.read_parquet(RES / "cycles_predictions_22_24.parquet")
    d, _ = rx.load()
    rows, rel_rows = [], []
    for h in (6, 24):
        y = d[f"y{h}"].reindex(p.index)
        m = y.notna() & p[f"p{h}"].notna()
        yy, pp = y[m].to_numpy(float), p.loc[m, f"p{h}"].to_numpy(float)
        cyc = p.loc[m, "cycle"].astype(str).to_numpy()
        # climatology: the storm rate of the other cycles, as a forecaster would have had it
        clim = np.empty(len(yy))
        for c in np.unique(cyc):
            clim[cyc == c] = yy[cyc != c].mean()
        bs = metrics.brier(yy, pp)
        rows.append({"horizon_h": h, "hours": int(len(yy)), "Brier": bs,
                     "BSS_vs_climatology": 1 - bs / metrics.brier(yy, clim),
                     "BSS_clim_lo": boot_bss(yy, pp, clim, block_ids(p.index[m]))[0],
                     "BSS_clim_hi": boot_bss(yy, pp, clim, block_ids(p.index[m]))[1],
                     "ROC_AUC": float(roc_auc_score(yy, pp)), "mean_forecast": float(pp.mean()),
                     "observed_rate": float(yy.mean()), **decomposition(yy, pp)})
        rr = reliability(yy, pp); rr.insert(0, "horizon_h", h)
        rel_rows.append(rr)
    return pd.DataFrame(rows), pd.concat(rel_rows, ignore_index=True)


def fmt(x, nd=3):
    return "" if pd.isna(x) else f"{x:.{nd}f}"


def main():
    tabs, rels = [], []
    for feats, end, tag, saved_f in ((models.PROTON_FEATURES, rx.LAST, "protons only, 2012-2025", "predictions_protons_only.csv.gz"),
                                     (models.ALL_FEATURES, rx.XRS_END, "with X-rays, 2012-2020", "predictions_main.csv.gz")):
        tab, rel, idx, check = past_to_future(feats, end, tag)
        # the isotonic forecasts should reproduce the saved test predictions
        saved = pd.read_csv(RES / saved_f, index_col=0, parse_dates=True)
        for h in HORIZONS:
            diff = np.nanmax(np.abs(saved[f"gbm_{h}"].reindex(idx).to_numpy() - check[h]))
            print(f"  {tag}: max difference from saved {h} h predictions: {diff:.2e}")
        tabs.append(tab); rels.append(rel)
    tab, rel = pd.concat(tabs, ignore_index=True), pd.concat(rels, ignore_index=True)
    cyc, crel = held_out_cycles()
    tab.to_csv(RES / "calibration.csv", index=False)
    rel.to_csv(RES / "calibration_reliability.csv", index=False)
    cyc.to_csv(RES / "calibration_cycles.csv", index=False)
    crel.to_csv(RES / "calibration_cycles_reliability.csv", index=False)

    lines = ["# Calibration on the past-to-future tests (trained on 1986 to 2011)", "",
             "| test | horizon | forecast | Brier | BSS vs climatology (95% interval) | BSS vs rule | ROC AUC | reliability | resolution |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in tab.itertuples():
        lo = getattr(r, "BSS_clim_lo", np.nan)
        ci = f"{r.BSS_vs_climatology:.3f} ({fmt(lo)} to {fmt(r.BSS_clim_hi)})" if not pd.isna(lo) else f"{r.BSS_vs_climatology:.3f}"
        lines.append(f"| {r.test} | {r.horizon_h} h | {r.forecast} | {r.Brier:.5f} | {ci} | {r.BSS_vs_rule:.3f} | "
                     f"{r.ROC_AUC:.3f} | {r.reliability:.2e} | {r.resolution:.2e} |")
    pl = tab[tab.forecast == "Platt scaling"]
    lines += ["", "Platt scaling against isotonic (skill of Platt with isotonic as the reference, 95% interval): "
              + "; ".join(f"{r.test} {r.horizon_h} h {r.BSS_vs_isotonic:.3f} ({r.BSS_iso_lo:.3f} to {r.BSS_iso_hi:.3f})"
                          for r in pl.itertuples())]
    lines += ["", "# Held-out solar cycles 22 to 24 (isotonic, each cycle forecast by the other two)", "",
              "| horizon | hours | Brier | BSS vs climatology (95% interval) | ROC AUC | mean forecast | observed rate |",
              "|---|---|---|---|---|---|---|"]
    for r in cyc.itertuples():
        lines.append(f"| {r.horizon_h} h | {r.hours} | {r.Brier:.5f} | {r.BSS_vs_climatology:.3f} "
                     f"({r.BSS_clim_lo:.3f} to {r.BSS_clim_hi:.3f}) | {r.ROC_AUC:.3f} | "
                     f"{r.mean_forecast:.4f} | {r.observed_rate:.4f} |")
    (RES / "calibration.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    (RES / "calibration_key_numbers.json").write_text(json.dumps(
        {"past_to_future": tab.to_dict("records"), "cycles": cyc.to_dict("records")}, indent=1, default=float))


if __name__ == "__main__":
    main()
