"""Forecast targets in the 'all clear' framing used by the CLEAR benchmark.

At issue time t the question is: will a >10 MeV, 10 pfu SEP event START in
(t, t + H]?  Forecasts are only issued (and scored) while no event is in
progress, because during an event "it is happening" is not a forecast.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

HORIZONS = (6, 12, 24)


def in_event(index: pd.DatetimeIndex, events: pd.DataFrame) -> np.ndarray:
    """True where t falls inside [start, end] of any event."""
    t = index.values
    s = events["start"].values
    e = events["end"].values
    i = np.searchsorted(s, t, side="right") - 1
    ok = i >= 0
    out = np.zeros(len(t), bool)
    out[ok] = t[ok] <= e[i[ok]]
    return out


def onset_within(index: pd.DatetimeIndex, events: pd.DataFrame, hours: int) -> np.ndarray:
    """1 if an event starts in (t, t + hours]."""
    t = index.values
    s = np.sort(events["start"].values)
    j = np.searchsorted(s, t, side="right")  # first start strictly after t
    nxt = np.where(j < len(s), s[np.minimum(j, len(s) - 1)], np.datetime64("NaT", "ns"))
    lead = (nxt - t) / np.timedelta64(1, "h")
    return ((j < len(s)) & (lead <= hours)).astype(int)


def make_labels(index: pd.DatetimeIndex, events: pd.DataFrame) -> pd.DataFrame:
    lab = pd.DataFrame(index=index)
    lab["eligible"] = ~in_event(index, events)
    for h in HORIZONS:
        lab[f"y{h}"] = onset_within(index, events, h)
    return lab
