"""Compare Icarus with UMASEP-10's real-time forecasts from the CCMC SEP Scoreboard archive.

Both are scored on the same CLEAR storms (>10 MeV, 10 pfu), the same hours and the same metrics as the
rest of this repo. UMASEP's forecasts come from the Scoreboard's ISWA data tree:

    python scripts/compare_scoreboard.py --fetch     # directory listings + one file per warning
    python scripts/compare_scoreboard.py             # score

How UMASEP is read. Every few minutes UMASEP-10 writes a JSON forecast. An all-clear forecast is a small file;
a forecast of a >10 MeV storm (all_clear_boolean false) is a larger one. The listing gives every file's name
(with its issue time) and size, so the issue times of all warnings come from the listings, and a sample of the
large files (first, second, third, middle and last of each run) is read to check that each is a warning.

Storms and false alarms use the same rules as the rest of the repo, applied to each model's own issue times:
a storm is warned if a warning was issued in the `horizon` before its onset, and warnings within 3 hours of
each other form one episode, false if no storm starts within `horizon` of it. UMASEP issues a forecast every
few minutes and Icarus once an hour, so UMASEP's warnings are counted to the minute. Warnings issued while a
CLEAR storm is in progress, or when the last hourly >10 MeV flux before issue was already 10 pfu or more, are nowcasts
and are dropped, for both models (UMASEP is also shown with them kept). Only hours in which UMASEP issued any
forecast are scored, and a storm counts only if UMASEP ran for at least 90% of the `horizon` before it.
The hourly TSS and HSS put UMASEP's warnings in the hour (t-1, t] they were issued in, so a warning issued a
few minutes before onset can fall in an hour that is already inside the storm and is then not scored there.

The Icarus forecasts are hindcasts from models trained on 1986-2011 (results/predictions_protons_only.csv.gz);
UMASEP's were issued in real time. That difference favours neither side cleanly and is noted in the output.

Under CCMC's Rules of the Road for the SEP Scoreboard, CCMC, the developers and the submitting forecasters
are told before such a study, and results are not to be published before they have seen them.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from sepcast import metrics  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "scoreboard"
OUT = ROOT / "results" / "scoreboard"
BASE = "https://iswa.ccmc.gsfc.nasa.gov/iswa_data_tree/model/heliosphere/sep_scoreboard/"
# real-time versions; the 2017/09 folder under v2_0 is a re-run of past data, so it is left out
VERSIONS = ["v20190101", "v2_0", "v2_1", "v3_X"]
START = pd.Timestamp("2020-03-14")  # UMASEP's first full day in the archive
ROW = re.compile(r'<a href="([^"?/][^"]*)">[^<]*</a></td><td align="right">([^<]*)</td><td align="right">([^<]*)<')
STAMP = re.compile(r"__(\d{4})_(\d\d)_(\d\d)_(\d\d)(\d\d)(\d\d)\.json$")
SMALL = 760  # bytes; all-clear files are 645-718 bytes, warnings 780 or more


def _get(url: str) -> bytes:
    for i in range(4):
        try:
            return urllib.request.urlopen(url, timeout=180).read()
        except Exception:
            time.sleep(5 * (i + 1))
    raise RuntimeError(url)


def fetch() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    ls = lambda p: ROW.findall(_get(BASE + p).decode("utf8", "replace"))
    for v in VERSIONS:
        root = f"UMASEP/{v}/10MeV/"
        months = [root + y + m for y, *_ in ls(root) if y.endswith("/") for m, *_ in ls(root + y) if m.endswith("/")]
        with ThreadPoolExecutor(3) as ex:
            res = dict(ex.map(lambda p: (p, [(n, s.strip()) for n, d, s in ls(p) if not n.endswith("/")]), months))
        (CACHE / f"umasep_{v}.json").write_text(json.dumps(res))
        print(v, sum(len(r) for r in res.values()), "files listed")


def size(s: str) -> float:
    return float(s[:-1]) * 1024 if s.endswith("K") else float(s)


def load_listings() -> pd.DataFrame:
    rows = []
    for v in VERSIONS:
        for path, files in json.loads((CACHE / f"umasep_{v}.json").read_text()).items():
            if "/2017/" in path:
                continue
            for name, s in files:
                m = STAMP.search(name)
                if m:
                    rows.append((pd.Timestamp(*map(int, m.groups())), size(s), v, path + name))
    df = pd.DataFrame(rows, columns=["issued", "bytes", "version", "path"]).sort_values("issued")
    return df[df.issued >= START].reset_index(drop=True)


def check_sample(df: pd.DataFrame) -> dict:
    """Read a sample of large files and confirm they are warnings (all_clear_boolean false)."""
    big = df[df.bytes >= SMALL]
    run = (big.issued.diff() > pd.Timedelta(hours=1)).cumsum()
    picks = big.groupby(run).apply(lambda g: g.iloc[sorted({0, 1, 2, len(g) // 2, len(g) - 1} & set(range(len(g))))])
    small = df[df.bytes < SMALL].sample(min(200, (df.bytes < SMALL).sum()), random_state=0)
    out = {"large_read": 0, "large_warning": 0, "small_read": 0, "small_all_clear": 0}
    cache = CACHE / "files"; cache.mkdir(exist_ok=True)

    def read(p):
        f = cache / p.replace("/", "__")
        if not f.exists():
            f.write_bytes(_get(BASE + p))
        s = json.loads(f.read_text())["sep_forecast_submission"]["forecasts"][0]
        return s.get("all_clear", {}).get("all_clear_boolean")

    with ThreadPoolExecutor(4) as ex:
        lb = list(ex.map(read, picks.path)); sb = list(ex.map(read, small.path))
    out.update(large_read=len(lb), large_warning=sum(b is False for b in lb),
               small_read=len(sb), small_all_clear=sum(b is True for b in sb))
    return out


def hourly(df: pd.DataFrame, index: pd.DatetimeIndex) -> tuple[np.ndarray, np.ndarray]:
    hr = df.issued.dt.ceil("h")
    ran = pd.Series(True, index=pd.DatetimeIndex(hr.unique())).reindex(index, fill_value=False).values
    w = pd.Series(True, index=pd.DatetimeIndex(hr[df.bytes >= SMALL].unique())).reindex(index, fill_value=False).values
    return ran, w


def in_storm(t: pd.Series, ev: pd.DataFrame) -> np.ndarray:
    """True where a time falls inside a CLEAR storm (onset to end)."""
    out = np.zeros(len(t), bool)
    for a, b in zip(ev.start, ev.end):
        out |= ((t >= a) & (t <= b)).values
    return out


def event_level_times(times: pd.Series, events: pd.DataFrame, h: int, t0, t1, merge_gap_h: int = 3) -> dict:
    """The same storm and false-alarm rules as metrics.event_level, on warning issue times instead of hours.

    A storm is warned if a warning was issued in the `h` hours before its onset. Warnings issued within
    `merge_gap_h` hours of each other form one episode, which is false if no storm starts within `h` hours
    of its last warning."""
    times = times.sort_values()
    hit, lead = 0, []
    for s in events.start:
        w = times[(times >= s - pd.Timedelta(hours=h)) & (times < s)]
        if len(w):
            hit += 1
            lead.append((s - w.iloc[0]) / pd.Timedelta(hours=1))
    eps = (times.diff() > pd.Timedelta(hours=merge_gap_h)).cumsum()
    false_eps, n_eps = 0, 0
    for _, g in times.groupby(eps):
        n_eps += 1
        nxt = events.start[events.start > g.iloc[0]]
        if nxt.empty or (nxt.iloc[0] - g.iloc[-1]) > pd.Timedelta(hours=h):
            false_eps += 1
    years = (t1 - t0) / pd.Timedelta(days=365.25)
    n = len(events)
    return {"storms": n, "storms_warned": hit, "event_POD": hit / n if n else np.nan,
            "median_lead_h": float(np.median(lead)) if lead else np.nan,
            "warning_episodes": n_eps, "false_episodes": false_eps,
            "false_episodes_per_year": false_eps / years, "episode_FAR": false_eps / n_eps if n_eps else np.nan}


def score(name, idx, y, warn, events, h, extra=None):
    row = {"model": name, "horizon_h": h, **metrics.scores(y, warn)}
    row.update(metrics.event_level(idx, warn, np.ones(len(idx), bool), events, h))
    row.update(extra or {})
    return row


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    a = ap.parse_args(argv)
    if a.fetch:
        fetch()
    df = load_listings()
    preds = pd.read_csv(ROOT / "results" / "predictions_protons_only.csv.gz", index_col=0, parse_dates=True)
    ev = pd.read_csv(ROOT / "data" / "processed" / "events.csv", parse_dates=["start", "end"])
    thr = {r["horizon_h"]: r["threshold"] for r in json.loads((ROOT / "results" / "key_numbers.json").read_text())["protons_only"]
           if r["model"].startswith("Gradient")}
    p = preds.loc[START:]
    ran, uw = hourly(df, p.index)
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    ok = ran
    idx = p.index[ok]
    t0, t1 = idx.min(), idx.max()
    cover = pd.Series(ran, index=p.index)
    # flux already at storm level (>= 10 pfu) in the hour a forecast is issued: a nowcast, not a forecast.
    # This also covers flux hovering near 10 pfu just after a CLEAR storm has ended.
    hourly_d = pd.read_parquet(ROOT / "data" / "processed" / "hourly.parquet")
    high = (10 ** hourly_d["p10_now"]) >= 10
    warn_t = df.issued[df.bytes >= SMALL]
    # the last hourly value known when the forecast was issued
    at_level = high.reindex(pd.DatetimeIndex(warn_t.dt.floor("h")), fill_value=False).values
    keep = ~in_storm(warn_t, ev) & (warn_t >= t0) & (warn_t <= t1)
    warn_all = warn_t[keep]
    warn_t = warn_t[keep & ~at_level]
    icarus_ok = ~high.reindex(idx, fill_value=False).values
    for h in (6, 24):
        # storms whose whole horizon before onset had UMASEP running
        good = [s for s in ev.start if s - pd.Timedelta(hours=h) >= t0 and s <= t1
                and cover.loc[s - pd.Timedelta(hours=h): s].mean() >= 0.9]
        e = ev[ev.start.isin(good)]
        y = p[f"y{h}"].values[ok]
        uh = pd.Series(True, index=pd.DatetimeIndex(warn_t.dt.ceil("h").unique())).reindex(idx, fill_value=False).values
        row = {"model": "UMASEP-10 (Scoreboard, real time)", "horizon_h": h, **metrics.scores(y, uh)}
        row.update(event_level_times(warn_t, e, h, t0, t1))
        rows.append(row)
        row = {"model": "UMASEP-10, incl. warnings with flux already >= 10 pfu", "horizon_h": h}
        row.update(event_level_times(warn_all, e, h, t0, t1))
        rows.append(row)
        rows.append(score("Icarus gradient boosting", idx, y, (p[f"gbm_{h}"].values >= thr[h])[ok] & icarus_ok, e, h))
        rows.append(score("Rising-flux rule", idx, y, p[f"rising_{h}"].values[ok] & icarus_ok, e, h))
    res = pd.DataFrame(rows)
    years = (p.index[ran].max() - p.index[ran].min()) / pd.Timedelta(days=365.25)
    meta = {"period": [str(p.index[ran].min()), str(p.index[ran].max())], "years": years,
            "hours_scored": int(ran.sum()), "hours_possible": int(len(ran)),
            "umasep_files": int(len(df)), "umasep_warning_files": int((df.bytes >= SMALL).sum()),
            "check": check_sample(df)}
    # minute-level lead of UMASEP's first warning before each covered storm
    big = df[df.bytes >= SMALL].issued
    leads = []
    for s in ev.start[(ev.start >= START) & (ev.start <= p.index.max())]:
        b = big[(big > s - pd.Timedelta(hours=24)) & (big <= s + pd.Timedelta(hours=6))]
        leads.append({"onset": str(s), "first_warning": str(b.min()) if len(b) else None,
                      "lead_min": (s - b.min()) / pd.Timedelta(minutes=1) if len(b) else None})
    pd.DataFrame(leads).to_csv(OUT / "umasep_first_warning_by_storm.csv", index=False)
    res.to_csv(OUT / "umasep_vs_icarus.csv", index=False)
    (OUT / "meta.json").write_text(json.dumps(meta, indent=1))
    cols = ["model", "horizon_h", "storms", "storms_warned", "false_episodes_per_year", "episode_FAR", "TSS", "HSS", "median_lead_h"]
    print(json.dumps(meta, indent=1)); print(res[cols].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
