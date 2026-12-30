"""Live track record: score each daily forecast against the storms that followed it.

A storm uses the same definition as the CLEAR operational list and NOAA: the >10 MeV integral proton flux at
geostationary orbit at or above 10 pfu for three consecutive 5-minute points. Its onset is the first of the three.

Each forecast in docs/data/history.csv is scored for 6, 12 and 24 hours once that horizon has passed:

    hit          warned (probability at or above the model's threshold), and a storm started in the horizon
    miss         not warned, and a storm started in the horizon
    false alarm  warned, and no storm started in the horizon
    all clear    not warned, and no storm started

A forecast issued while a storm is in progress is not a forecast and is not scored. A horizon that the live data
did not cover completely (the daily job missed more than the 7 days the feed keeps) is marked "no data".
"""
from __future__ import annotations

import pandas as pd

LEVEL = 10.0
RUN = 3
HORIZONS = (6, 12, 24)


def _ts(x) -> pd.Timestamp:
    """A naive UTC timestamp from strings like 2026-12-30T13:00Z."""
    t = pd.Timestamp(str(x).rstrip("Z"))
    return t.tz_convert(None) if t.tzinfo else t


def detect_onsets(p10: pd.Series) -> list[pd.Timestamp]:
    """Onsets in a regular 5-minute >10 MeV series (pfu): the first of RUN points at or above LEVEL, after a
    point below LEVEL. A series that starts already above LEVEL has no onset at its start."""
    s = p10.dropna()
    above = s >= LEVEL
    out = []
    for i in range(1, len(s) - RUN + 1):
        if not above.iloc[i - 1] and above.iloc[i:i + RUN].all():
            # the RUN points must be consecutive in time, not across a data gap
            if s.index[i + RUN - 1] - s.index[i] <= pd.Timedelta(minutes=5 * (RUN - 1)):
                out.append(s.index[i])
    return out


def merge_onsets(old: pd.DataFrame, new: list[pd.Timestamp], p10: pd.Series) -> pd.DataFrame:
    """Add newly seen onsets (one per storm: an onset within 6 hours of a known one is the same storm)."""
    rows = old.to_dict("records")
    known = [_ts(r["onset_utc"]) for r in rows]
    for t in new:
        if any(abs(t - k) < pd.Timedelta(hours=6) for k in known):
            continue
        peak = float(p10.loc[t:t + pd.Timedelta(days=3)].max())
        rows.append({"onset_utc": t.strftime("%Y-%m-%dT%H:%MZ"), "peak_pfu": round(peak, 1)})
        known.append(t)
    return pd.DataFrame(rows, columns=["onset_utc", "peak_pfu"]).sort_values("onset_utc").reset_index(drop=True)


def merge_coverage(old: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """Keep the stretches of time the live feed has covered, merged where they overlap."""
    spans = [(_ts(a), _ts(b)) for a, b in zip(old.get("start_utc", []), old.get("end_utc", []))]
    spans.append((_ts(start), _ts(end)))
    spans.sort()
    out = []
    for a, b in spans:
        if out and a <= out[-1][1] + pd.Timedelta(minutes=30):
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return pd.DataFrame([{"start_utc": a.strftime("%Y-%m-%dT%H:%MZ"), "end_utc": b.strftime("%Y-%m-%dT%H:%MZ")}
                         for a, b in out])


def _covered(cov: pd.DataFrame, a: pd.Timestamp, b: pd.Timestamp) -> bool:
    return any(_ts(s) <= a and _ts(e) >= b for s, e in zip(cov.start_utc, cov.end_utc))


def score(history: pd.DataFrame, onsets: pd.DataFrame, coverage: pd.DataFrame, thresholds: dict) -> dict:
    """Outcome of every forecast at each horizon, and the running totals."""
    ons = pd.Series([_ts(x) for x in onsets.onset_utc], dtype="datetime64[ns]")
    rows = []
    for _, r in history.iterrows():
        t = _ts(r.issued_utc)
        row = {"issued_utc": r.issued_utc, "in_storm": bool(int(r.storm_in_progress))}
        for h in HORIZONS:
            p = float(r[f"p{h}"])
            warned = p >= thresholds[h]
            end = t + pd.Timedelta(hours=h)
            if row["in_storm"]:
                out = "storm in progress"
            elif not _covered(coverage, t, end):
                out = "pending" if coverage.empty or end > max(_ts(x) for x in coverage.end_utc) else "no data"
            else:
                came = bool(((ons > t) & (ons <= end)).any())
                out = {(True, True): "hit", (False, True): "miss", (True, False): "false alarm",
                       (False, False): "all clear"}[(warned, came)]
            row[f"p{h}"] = p
            row[f"warned{h}"] = bool(warned)
            row[f"outcome{h}"] = out
        rows.append(row)
    totals = {}
    for h in HORIZONS:
        c = pd.Series([x[f"outcome{h}"] for x in rows]).value_counts().to_dict()
        totals[str(h)] = {k: int(c.get(k, 0)) for k in ("hit", "miss", "false alarm", "all clear", "pending",
                                                         "no data", "storm in progress")}
    return {"forecasts": rows, "totals": totals,
            "storms": onsets.to_dict("records"),
            "thresholds": {str(h): round(thresholds[h], 4) for h in HORIZONS},
            "since": rows[0]["issued_utc"] if rows else None}
