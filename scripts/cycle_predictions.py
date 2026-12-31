"""Save the hourly held-out-cycle predictions for cycles 22 to 24, so they can be scored
under other rules (for example the ones in Nunez 2022). Same models and choices as run_cycles.py."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_cycles as rc  # noqa: E402


def main():
    d, ev = rc.load()
    d = d.loc[:rc.LAST]
    parts = []
    for cyc in ("22", "23", "24"):
        a, b = rc.CYCLES[cyc]
        test = d.loc[a:pd.Timestamp(b) - pd.Timedelta("1h")]
        lo, hi = pd.Timestamp(a) - rc.EMBARGO, pd.Timestamp(b) + rc.EMBARGO
        train = d[~((d.index >= lo) & (d.index <= hi))]
        out = pd.DataFrame(index=test.index)
        out["cycle"] = cyc
        for h in (6, 24):
            cal, thr = rc.fit_calibrated(train, f"y{h}")
            out[f"p{h}"] = cal.predict(test)
            out[f"thr{h}"] = thr
            out[f"rule{h}"] = rc.apply_rule(test, h, "rising", rc.tune_rule(train, h, "rising"))
        parts.append(out)
        print("cycle", cyc, "done", flush=True)
    pd.concat(parts).to_parquet(rc.RES / "cycles_predictions_22_24.parquet")


if __name__ == "__main__":
    main()
