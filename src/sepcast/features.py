"""Hourly forecast features built only from data at or before the issue time.

Every window ends at the issue time t and looks back at most 72 hours, so the
same code runs on the 7-day live NOAA feed that the daily dashboard uses.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

FLOOR = {"p10": 1e-2, "p30": 1e-2, "p50": 1e-2, "p100": 1e-3, "xl": 1e-9, "xs": 1e-10}
M1 = 1e-5  # M1.0 flare peak flux, W/m^2


def _log(s: pd.Series, name: str) -> pd.Series:
    return np.log10(s.clip(lower=FLOOR[name]))


def hourly(df5: pd.DataFrame) -> pd.DataFrame:
    """Collapse 5-minute data into hours labelled by their END: the value at t
    summarises (t-1h, t], so it is known at t."""
    num = df5.select_dtypes("number").copy()
    # NOAA stamps each 5-minute average at the START of its interval, so the
    # sample stamped 16:00 covers 16:00-16:05. Re-stamp at the interval end so
    # nothing after t leaks into the hour ending at t.
    num.index = num.index + pd.Timedelta("5min")
    return pd.concat({"mean": num.resample("1h", closed="right", label="right").mean(),
                      "max": num.resample("1h", closed="right", label="right").max()}, axis=1)


def last_values(df5: pd.DataFrame, cols, index: pd.DatetimeIndex) -> pd.DataFrame:
    """The latest 5-minute value, and its change over 30 minutes, at each hour t."""
    s = df5[cols].copy()
    s.index = s.index + pd.Timedelta("5min")
    s = s.ffill(limit=3)
    out = pd.DataFrame(index=index)
    for c in cols:
        lg = _log(s[c], c)
        now = lg.reindex(index)
        out[f"{c}_last"] = now
        out[f"{c}_d30m"] = now - lg.reindex(index - pd.Timedelta("30min")).values
        out[f"{c}_max30m"] = lg.rolling("30min").max().reindex(index)
    return out


def proton_features(p5: pd.DataFrame) -> pd.DataFrame:
    h = hourly(p5)
    f = last_values(p5, ["p10", "p30", "p100"], h.index)
    for ch in ("p10", "p30", "p100"):
        now = _log(h[("mean", ch)], ch)
        f[f"{ch}_now"] = now
        f[f"{ch}_max6"] = _log(h[("max", ch)], ch).rolling(6, min_periods=1).max()
        f[f"{ch}_d3"] = now - now.shift(3)        # rise over 3 h
        f[f"{ch}_d12"] = now - now.shift(12)
    f["p10_min24"] = f["p10_now"].rolling(24, min_periods=6).min()
    f["p10_enh"] = f["p10_now"] - f["p10_min24"]   # enhancement over background
    f["p10_max72"] = f["p10_max6"].rolling(72, min_periods=6).max()
    f["hard_30_10"] = f["p30_now"] - f["p10_now"]  # spectral hardness
    f["hard_100_10"] = f["p100_now"] - f["p10_now"]
    return f


def xray_features(x5: pd.DataFrame) -> pd.DataFrame:
    h = hourly(x5)
    xl_max = h[("max", "xl")]
    f = last_values(x5, ["xl"], h.index)
    f["xl_now"] = _log(h[("mean", "xl")], "xl")
    for w in (3, 6, 12, 24, 72):
        f[f"xl_max{w}"] = _log(xl_max, "xl").rolling(w, min_periods=1).max()
    # temperature proxy at the brightest hour of the last 6 h
    ratio = _log(h[("max", "xs")], "xs") - _log(xl_max, "xl")
    f["xs_xl_ratio6"] = ratio.rolling(6, min_periods=1).max()
    # X-ray fluence (J/m^2) over the last 6 and 24 h
    flu = h[("mean", "xl")].fillna(0) * 3600
    f["xl_fluence6"] = np.log10(flu.rolling(6, min_periods=1).sum().clip(lower=1e-7))
    f["xl_fluence24"] = np.log10(flu.rolling(24, min_periods=1).sum().clip(lower=1e-7))
    # hours since the last hour that reached M1 or above (capped at 72)
    hot = (xl_max >= M1).astype(float).where(xl_max.notna())
    last = pd.Series(np.where(hot == 1, np.arange(len(hot)), np.nan), index=hot.index).ffill()
    since = np.arange(len(hot)) - last
    f["hrs_since_m1"] = since.clip(upper=72).fillna(72)
    f["n_m1_hours72"] = (hot.fillna(0)).rolling(72, min_periods=1).sum()
    f["xl_bg72"] = _log(h[("mean", "xl")], "xl").rolling(72, min_periods=6).quantile(0.1)
    return f


def build_features(p5: pd.DataFrame, x5: pd.DataFrame | None) -> pd.DataFrame:
    f = proton_features(p5)
    if x5 is not None:
        f = f.join(xray_features(x5), how="left")
    return f
