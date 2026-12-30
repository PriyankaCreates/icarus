"""Verification scores for rare-event forecasts.

FAR here is the false alarm RATIO, FP / (TP + FP): of the warnings issued,
the share that no storm followed. This is the number forecasters mean by
"false alarms" and the one the 2026 ML review quotes as 0.25-0.45.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score


def contingency(y: np.ndarray, warn: np.ndarray) -> dict:
    y = np.asarray(y).astype(bool)
    w = np.asarray(warn).astype(bool)
    tp = int((y & w).sum()); fp = int((~y & w).sum())
    fn = int((y & ~w).sum()); tn = int((~y & ~w).sum())
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn}


def scores(y, warn) -> dict:
    c = contingency(y, warn)
    tp, fp, fn, tn = c["tp"], c["fp"], c["fn"], c["tn"]
    n = tp + fp + fn + tn
    pod = tp / (tp + fn) if tp + fn else np.nan
    far = fp / (tp + fp) if tp + fp else np.nan
    pofd = fp / (fp + tn) if fp + tn else np.nan
    exp = ((tp + fn) * (tp + fp) + (tn + fn) * (tn + fp)) / n if n else np.nan
    hss = (tp + tn - exp) / (n - exp) if n and n != exp else np.nan
    return {**c, "POD": pod, "FAR": far, "POFD": pofd, "TSS": pod - pofd, "HSS": hss}


def brier(y, p) -> float:
    y = np.asarray(y, float); p = np.asarray(p, float)
    return float(np.mean((p - y) ** 2))


def prob_scores(y, p, base_rate: float) -> dict:
    y = np.asarray(y); p = np.asarray(p)
    bs = brier(y, p)
    bs_ref = brier(y, np.full(len(y), base_rate))
    out = {"Brier": bs, "BSS": 1 - bs / bs_ref}
    if 0 < y.sum() < len(y):
        out["ROC_AUC"] = float(roc_auc_score(y, p))
        out["PR_AUC"] = float(average_precision_score(y, p))
    return out


def best_threshold(y, p, metric: str = "HSS", grid=None) -> float:
    """Threshold on p that maximises `metric` (HSS rewards fewer false alarms)."""
    grid = np.unique(np.quantile(p, np.linspace(0.9, 0.9995, 300))) if grid is None else grid
    vals = [scores(y, p >= g)[metric] for g in grid]
    return float(grid[int(np.nanargmax(vals))])


def event_level(index: pd.DatetimeIndex, warn: np.ndarray, eligible: np.ndarray,
                events: pd.DataFrame, horizon: int, merge_gap_h: int = 3) -> dict:
    """Per storm: was it warned at least once in the `horizon` hours before onset?
    And how many separate warning episodes were followed by no storm?
    Warnings that switch off and back on within `merge_gap_h` hours count as
    one episode, the way a forecaster would treat one alert."""
    w = pd.Series(np.asarray(warn, bool) & np.asarray(eligible, bool), index=index)
    t0, t1 = index.min(), index.max()
    ev = events[(events.start > t0 + pd.Timedelta(hours=horizon)) & (events.start <= t1)]
    hit, lead = 0, []
    for s in ev.start:
        win = w.loc[s - pd.Timedelta(hours=horizon): s]
        if win.any():
            hit += 1
            lead.append((s - win.index[win.values][0]) / pd.Timedelta(hours=1))
    # warning episodes: runs of warned hours, bridging short gaps
    if merge_gap_h > 0:
        bridged = w.astype(float).replace(0, np.nan).ffill(limit=merge_gap_h).fillna(0).astype(bool)
        back = w.astype(float).replace(0, np.nan).bfill(limit=merge_gap_h).fillna(0).astype(bool)
        w = w | (bridged & back)
    run_start = w & ~w.shift(1, fill_value=False)
    starts = w.index[run_start.values]
    run_id = run_start.cumsum().where(w)
    false_eps = 0
    for k, st in enumerate(starts, start=1):
        end = run_id[run_id == k].index.max()
        nxt = events.start[(events.start > st)]
        if nxt.empty or (nxt.iloc[0] - end) > pd.Timedelta(hours=horizon):
            false_eps += 1
    years = (t1 - t0) / pd.Timedelta(days=365.25)
    return {"storms": int(len(ev)), "storms_warned": hit,
            "event_POD": hit / len(ev) if len(ev) else np.nan,
            "median_lead_h": float(np.median(lead)) if lead else np.nan,
            "warning_episodes": int(len(starts)), "false_episodes": false_eps,
            "false_episodes_per_year": false_eps / years if years else np.nan,
            "episode_FAR": false_eps / len(starts) if len(starts) else np.nan}
