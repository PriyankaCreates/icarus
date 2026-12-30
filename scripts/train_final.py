"""Train the models the live dashboard uses, on every hour with X-ray data
(1986-02 to 2020-03), and save them as portable JSON in models/."""
from __future__ import annotations

import pandas as pd

from _common import ROOT
from run_experiments import XRS_END, fit_calibrated, load
from sepcast import live, models
from sepcast.labels import HORIZONS


def main():
    d, _ = load()
    train = d.loc[:XRS_END]
    out = ROOT / "models"
    out.mkdir(exist_ok=True)
    for h in HORIZONS:
        cal, thr, _ = fit_calibrated(train, models.ALL_FEATURES, f"y{h}")
        live.save_model(cal, thr, out / f"sepcast_{h}h.json",
                        {"horizon_h": h, "base_rate": float(train[f"y{h}"].mean()),
                         "trained_on": f"{train.index.min():%Y-%m} to {train.index.max():%Y-%m}"})
        print(f"{h}h: threshold {thr:.3f}")


if __name__ == "__main__":
    main()
