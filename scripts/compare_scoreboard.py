"""Compare Icarus with real-time forecasts from the CCMC SEP Scoreboard archive: UMASEP-10, MAG4,
HESPERIA REleASE, SEPSTER and iPATH.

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
from datetime import datetime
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
    fetch_other(ls)


def fetch_other(ls) -> None:
    """List the other models' archives, then download the files that have to be read."""
    for name, (root, listing, folder, kind, _) in OTHER.items():
        years = [y for y, *_ in ls(root) if y.endswith("/")]
        months = [root + y + m for y in years for m, *_ in ls(root + y) if m.endswith("/")]
        with ThreadPoolExecutor(3) as ex:
            res = dict(ex.map(lambda p: (p, [(n, s.strip()) for n, d, s in ls(p) if not n.endswith("/")]), months))
        (CACHE / listing).write_text(json.dumps(res))
        rows = sorted((p + n, s) for p, files in res.items() for n, s in files)
        if kind == "mag4":
            rows = rows[::MAG4_EVERY]
        elif kind == "release":
            rows = [r for r in rows if r[1] not in RELEASE_ALL_CLEAR_SIZES]
        out = FILES / folder; out.mkdir(parents=True, exist_ok=True)

        def get(path):
            f = out / path.replace("/", "__")
            if not f.exists():
                f.write_bytes(_get(BASE + path))
        with ThreadPoolExecutor(4) as ex:
            list(ex.map(get, [r[0] for r in rows]))
        print(name, len(rows), "files read")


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


# ---------------------------------------------------------------- other Scoreboard models
# Each reader returns (issued, warned, ran): forecast issue times, a bool per forecast that is True for a
# warning of a >10 MeV storm, and how to tell when the model was running ("hourly", "3-hourly" or "triggered").
FILES = CACHE / "files"
OTHER = {
    # name: (archive path, listing file, cache folder, how to read, coverage)
    "MAG4 (LOS FEr, HMI near real time)": ("mag4_2019/HMI-NRT-JSON/", "mag4_2019_HMI-NRT-JSON_.json", "mag4", "mag4", "3-hourly"),
    "HESPERIA REleASE (SOHO/EPHIN, 60 min)": ("RELEASE/60Min/sohoephin/", "RELEASE_60Min_sohoephin_.json", "release", "release", "hourly"),
    "SEPSTER (Parker spiral)": ("SEPSTER/Parker/", "SEPSTER_Parker_.json", "SEPSTER_Parker_", "sepster", "triggered"),
    "SEPSTER (WSA-ENLIL)": ("SEPSTER/WSA-ENLIL/", "SEPSTER_WSA-ENLIL_.json", "SEPSTER_WSA-ENLIL_", "sepster", "triggered"),
    "iPATH (CME, ZEUS)": ("iPATH/2.X/CME/ZEUS/10MeV/", "ipath_cme.json", "ipath_cme", "ipath", "triggered"),
}
# REleASE all-clear files come in sizes that are always all clear; only the others are read
RELEASE_ALL_CLEAR_SIZES = {"1.2K", "1.7K", "2.2K"}
MAG4_EVERY = 3  # MAG4 issues about one forecast an hour; one in three is read


def _sub(path: Path):
    try:
        return json.loads(path.read_text())["sep_forecast_submission"]
    except Exception:
        return None


def _t(s: str) -> pd.Timestamp:
    return pd.Timestamp(s).tz_localize(None) if pd.Timestamp(s).tzinfo else pd.Timestamp(s)


def read_other(name: str) -> tuple[pd.Series, np.ndarray, str]:
    root, listing, folder, kind, cover = OTHER[name]
    lst = json.loads((CACHE / listing).read_text())
    # the 2017 folders were filled later with re-runs of past data, so only real-time forecasts are kept
    rows = sorted((p + n, s.strip()) for p, files in lst.items() if "/2017/" not in p for n, s in files)
    if kind == "mag4":  # one in three files, as downloaded by --fetch
        rows = [r for r in rows if (FILES / folder / r[0].replace("/", "__")).exists()]
    issued, warned = [], []
    for path, s in rows:
        f = FILES / folder / path.replace("/", "__")
        if kind == "release" and s in RELEASE_ALL_CLEAR_SIZES:
            m = re.search(r"\.(\d{4}-\d\d-\d\dT\d{6})Z\.json$", path)
            if m:
                issued.append(pd.Timestamp(datetime.strptime(m.group(1), "%Y-%m-%dT%H%M%S"))); warned.append(False)
            continue
        if kind == "ipath":
            m = re.search(r"Z\.(\d{4}-\d\d-\d\dT\d{6})Z\.10MeV", path)
            if not (m and f.exists()):
                continue
            vals = [float(x.split()[1]) for x in f.read_text().split("\n") if len(x.split()) == 2]
            issued.append(pd.Timestamp(datetime.strptime(m.group(1), "%Y-%m-%dT%H%M%S"))); warned.append(bool(vals) and max(vals) >= 10)
            continue
        j = _sub(f) if f.exists() else None
        if j is None:
            continue
        if kind == "mag4" and j["model"]["short_name"] != "MAG4_LOS_FEr":
            continue
        fcs = j["forecasts"]
        if kind in ("mag4", "sepster"):
            fcs = [x for x in fcs if str(x["energy_channel"].get("min")) == "10" and x["energy_channel"].get("units") == "MeV"]
        flags = [x.get("all_clear", {}).get("all_clear_boolean") for x in fcs]
        if not flags or all(v is None for v in flags):
            continue
        t = _t(j["issue_time"])
        fm = re.search(r"/(\d{4})/(\d\d)/", path)
        if fm and abs(t - pd.Timestamp(int(fm.group(1)), int(fm.group(2)), 15)) > pd.Timedelta(days=45):
            continue  # an issue time that doesn't match its month folder (a few MAG4 files say 2011-2013)
        issued.append(t); warned.append(any(v is False for v in flags))
    return pd.Series(issued), np.array(warned, bool), cover


def compare_block(model, issued, warned, cover, p, ev, thr, high, hours=(6, 24)):
    """Score one Scoreboard model, Icarus and the rule on the hours the model ran and the storms it covered."""
    issued = pd.Series(pd.to_datetime(issued.values)).reset_index(drop=True)
    hr = issued.dt.ceil("h")
    have = pd.Series(True, index=pd.DatetimeIndex(hr.unique())).reindex(p.index, fill_value=False)
    if cover == "3-hourly":
        have = have.astype(int).rolling(4, min_periods=1).max().astype(bool)
    elif cover == "triggered":
        have = pd.Series((p.index >= issued.min()) & (p.index <= issued.max()), index=p.index)
    ran = have.values
    if ran.sum() == 0:
        return [], {}
    idx = p.index[ran]
    t0, t1 = idx.min(), idx.max()
    wt = issued[warned]
    at_level = high.reindex(pd.DatetimeIndex(wt.dt.floor("h")), fill_value=False).values
    wt = wt[~in_storm(wt, ev) & ~at_level & (wt >= t0) & (wt <= t1)].reset_index(drop=True)
    icarus_ok = ~high.reindex(idx, fill_value=False).values
    gap = 4 if cover == "3-hourly" else 3
    rows = []
    for h in hours:
        good = [x for x in ev.start if x - pd.Timedelta(hours=h) >= t0 and x <= t1
                and have.loc[x - pd.Timedelta(hours=h): x].mean() >= 0.9]
        e = ev[ev.start.isin(good)]
        y = p[f"y{h}"].values[ran]
        r = {"block": model, "model": model, "horizon_h": h}
        r.update(event_level_times(wt, e, h, t0, t1, merge_gap_h=gap))
        rows.append(r)
        for nm, w in (("Icarus gradient boosting", p[f"gbm_{h}"].values >= thr[h]), ("Rising-flux rule", p[f"rising_{h}"].values)):
            r = score(nm, idx, y, w[ran] & icarus_ok, e, h, {"block": model})
            rows.append(r)
    meta = {"period": [str(t0), str(t1)], "hours_scored": int(ran.sum()), "forecasts": int(len(issued)),
            "warnings": int(np.sum(warned)), "coverage": cover}
    return rows, meta



def mag4_probabilities() -> pd.DataFrame:
    """MAG4's issue times and its probability of a >10 MeV, 10 pfu storm in the next 24 hours."""
    root, listing, folder, _, _ = OTHER["MAG4 (LOS FEr, HMI near real time)"]
    lst = json.loads((CACHE / listing).read_text())
    out = []
    for path in sorted(p + n for p, files in lst.items() if "/2017/" not in p for n, s in files):
        f = FILES / folder / path.replace("/", "__")
        j = _sub(f) if f.exists() else None
        if j is None or j["model"]["short_name"] != "MAG4_LOS_FEr":
            continue
        fc = [x for x in j["forecasts"] if str(x["energy_channel"].get("min")) == "10"]
        pr = [q.get("probability_value") for x in fc for q in x.get("probabilities", [])]
        pr = [v for v in pr if v is not None and v >= 0]
        if not pr:
            continue
        t = _t(j["issue_time"])
        fm = re.search(r"/(\d{4})/(\d\d)/", path)
        if fm and abs(t - pd.Timestamp(int(fm.group(1)), int(fm.group(2)), 15)) > pd.Timedelta(days=45):
            continue
        out.append((t, max(pr)))
    return pd.DataFrame(out, columns=["issued", "prob"]).sort_values("issued").reset_index(drop=True)


def mag4_by_probability(p, ev, thr, high) -> pd.DataFrame:
    """Score MAG4 at probability thresholds: its later published all-clear threshold (25%), and a sweep, so it
    can be compared with Icarus at the same false alarm rate rather than at a threshold chosen by either side."""
    d = mag4_probabilities()
    rows = []
    for t in [0.02, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6]:
        r, _ = compare_block(f"MAG4 at {int(t * 100)}%", d.issued, (d.prob >= t).values, "3-hourly", p, ev, thr, high)
        for x in r:
            x["mag4_threshold"] = t
        rows += r
    return pd.DataFrame(rows)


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
    others, ometa = [], {}
    for name in OTHER:
        try:
            iss, w, cov = read_other(name)
        except FileNotFoundError as err:
            ometa[name] = {"skipped": str(err)}; continue
        r, m = compare_block(name, iss, w, cov, preds.loc[:], ev, thr, high)
        others += r; ometa[name] = m
    if others:
        pd.DataFrame(others).to_csv(OUT / "other_models_vs_icarus.csv", index=False)
        (OUT / "other_models_meta.json").write_text(json.dumps(ometa, indent=1))
        oc = ["block", "model", "horizon_h", "storms", "storms_warned", "false_episodes_per_year", "episode_FAR", "median_lead_h"]
        print(pd.DataFrame(others)[oc].round(2).to_string(index=False)); print(json.dumps(ometa, indent=1))
        mp = mag4_by_probability(preds, ev, thr, high)
        mp.to_csv(OUT / "mag4_by_probability.csv", index=False)
        print(mp[["model", "horizon_h", "storms", "storms_warned", "false_episodes_per_year", "median_lead_h"]].round(2).to_string(index=False))
    (OUT / "meta.json").write_text(json.dumps(meta, indent=1))
    cols = ["model", "horizon_h", "storms", "storms_warned", "false_episodes_per_year", "episode_FAR", "TSS", "HSS", "median_lead_h"]
    print(json.dumps(meta, indent=1)); print(res[cols].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
