"""Build the hourly table of features and targets: data/processed/hourly.parquet."""
from __future__ import annotations

import sys
import time

import pandas as pd

from _common import ROOT
from sepcast import data, features, labels

XRS_END = "2020-03-04 23:00"  # last hour with archived X-ray data in this build


def main() -> None:
    t0 = time.time()
    ev = data.load_events()
    p5 = data.load_protons()
    x5 = data.load_xrays()
    print(f"loaded {len(ev)} events, {len(p5):,} proton and {len(x5):,} X-ray samples ({time.time()-t0:.0f}s)")
    f = features.build_features(p5, x5)
    f = f.loc["1986-02-01":"2025-09-09"]
    xcols = [c for c in f.columns if c.startswith(("xl", "xs", "hrs_", "n_m1"))]
    f.loc[f.index > pd.Timestamp(XRS_END), xcols] = float("nan")
    lab = labels.make_labels(f.index, ev)
    out = f.join(lab)
    out["has_xrs"] = out["xl_now"].notna()
    dest = ROOT / "data" / "processed"
    dest.mkdir(parents=True, exist_ok=True)
    out.to_parquet(dest / "hourly.parquet")
    ev.to_csv(dest / "events.csv", index=False)
    print(f"{len(out):,} hours, {int(out.eligible.sum()):,} eligible, "
          f"onsets in 24h windows: {int(out.loc[out.eligible, 'y24'].sum()):,} ({time.time()-t0:.0f}s)")


if __name__ == "__main__":
    sys.exit(main())
