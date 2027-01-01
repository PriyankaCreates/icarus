"""Fetch the live NOAA feeds, run the saved models and refresh docs/data/.

    python scripts/update_dashboard.py                 # live NOAA data
    python scripts/update_dashboard.py --protons p.json --xrays x.json   # saved feeds

Writes docs/data/latest.json, docs/data/recent.json and appends one row a day
to docs/data/history.csv. The same forecast is also saved in the SEP Scoreboard's JSON format under
scoreboard/forecasts/ (see src/sepcast/scoreboard.py). It also records each storm onset seen in the feed
(docs/data/storms.csv) and the stretches of time the feed covered
(docs/data/coverage.csv), and scores every past forecast in docs/data/track.json.
The GitHub Actions workflow runs this daily.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from _common import ROOT
from sepcast import live, scoreboard, track
from sepcast.labels import HORIZONS

DOCS = ROOT / "docs" / "data"
LIVE_START = "2026-12-30"  # the first live forecast; earlier rows were demo data from the September 2017 replay


def flare_class(w: float) -> str:
    if not np.isfinite(w) or w <= 0:
        return "n/a"
    for letter, lo in (("X", 1e-4), ("M", 1e-5), ("C", 1e-6), ("B", 1e-7), ("A", 1e-8)):
        if w >= lo:
            return f"{letter}{w / lo:.1f}"
    return "A0.0"


def run(proton_records, xray_records, now: datetime | None = None) -> dict:
    p5 = live.parse_protons(proton_records)
    x5 = live.parse_xrays(xray_records)
    f = live.latest_features(p5, x5)
    t = f.index.max()
    row = f.loc[[t]]
    v = row["p10_last"].iloc[0]
    p10_now = float(10 ** v) if pd.notna(v) else float("nan")
    in_storm = bool(p10_now >= 10)
    out = {"issued_utc": t.strftime("%Y-%m-%dT%H:%MZ"),
           "generated_utc": (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%MZ"),
           "storm_in_progress": in_storm,
           "p10_now_pfu": round(p10_now, 3),
           "max_flare_24h": flare_class(float(x5["xl"].loc[t - pd.Timedelta(hours=24):t].max())),
           "forecasts": {}}
    hist_probs = {}
    for h in HORIZONS:
        m = live.PortableModel(ROOT / "models" / f"sepcast_{h}h.json")
        p = float(m.predict(row)[0])
        hist_probs[h] = m.predict(f.dropna(subset=["p10_now"]))
        out["forecasts"][str(h)] = {
            "probability": round(p, 4), "warning": bool(p >= m.threshold) and not in_storm,
            "threshold": round(m.threshold, 4), "climatology": round(m.meta["base_rate"], 4)}
    recent = f.dropna(subset=["p10_now"]).iloc[-168:]
    out_recent = {"time": [x.strftime("%Y-%m-%dT%H:%MZ") for x in recent.index],
                  "p10_pfu": [round(10 ** v, 4) for v in recent["p10_now"]],
                  "xray_wm2": [None if pd.isna(v) else float(f"{10 ** v:.3e}") for v in recent["xl_now"]],
                  "prob24": [round(float(v), 4) for v in hist_probs[24][-len(recent):]]}
    return out, out_recent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--protons"); ap.add_argument("--xrays")
    a = ap.parse_args()
    pr = json.load(open(a.protons)) if a.protons else live.fetch_json(live.PROTON_URL)
    xr = json.load(open(a.xrays)) if a.xrays else live.fetch_json(live.XRAY_URL)
    latest, recent = run(pr, xr)
    DOCS.mkdir(parents=True, exist_ok=True)
    (DOCS / "latest.json").write_text(json.dumps(latest, indent=1))
    (DOCS / "recent.json").write_text(json.dumps(recent))
    hist = DOCS / "history.csv"
    line = ",".join([latest["issued_utc"]] + [str(latest["forecasts"][str(h)]["probability"]) for h in HORIZONS]
                    + [str(int(latest["storm_in_progress"]))])
    if not hist.exists():
        hist.write_text("issued_utc,p6,p12,p24,storm_in_progress\n")
    h = pd.read_csv(hist)
    if (h.issued_utc < LIVE_START).any():
        h[h.issued_utc >= LIVE_START].to_csv(hist, index=False)
    if latest["issued_utc"] not in hist.read_text():
        with open(hist, "a") as fh:
            fh.write(line + "\n")
    p5 = live.parse_protons(pr)
    update_track(p5, hist)
    write_scoreboard(latest, p5, pr)
    update_noaa()
    print(json.dumps(latest, indent=1))


def write_scoreboard(latest: dict, p5: pd.DataFrame, proton_records) -> None:
    """Save the forecast as a SEP Scoreboard file (scripts/upload_scoreboard.py sends it to CCMC)."""
    p10 = p5["p10"].dropna()
    if p10.empty:
        return
    last = (p10.index.max() + pd.Timedelta("5min")).to_pydatetime().replace(tzinfo=timezone.utc)
    sats = [r.get("satellite") for r in proton_records if r.get("energy") == ">=10 MeV" and r.get("satellite")]
    sub = scoreboard.build_submission(latest, last, str(sats[-1]) if sats else None)
    path = scoreboard.write(sub, ROOT / "scoreboard" / "forecasts")
    if path:
        print("scoreboard file:", path.relative_to(ROOT))


NOAA_PRODUCTS = "https://services.swpc.noaa.gov/products/"


def update_noaa() -> None:
    """Save NOAA SWPC's latest alerts and space weather scales to docs/data/noaa.json, for the alerts page to fall
    back on when a visitor's browser cannot reach NOAA. A failure here never stops the forecast."""
    try:
        alerts = live.fetch_json(NOAA_PRODUCTS + "alerts.json")
        scales = live.fetch_json(NOAA_PRODUCTS + "noaa-scales.json")
        if not isinstance(alerts, list) or not isinstance(scales, dict):
            return
        alerts = sorted(alerts, key=lambda a: str(a.get("issue_datetime", "")), reverse=True)[:40]
        out = {"fetched_utc": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%dT%H:%MZ"),
               "source": "NOAA Space Weather Prediction Center, https://www.swpc.noaa.gov/",
               "alerts": alerts, "scales": scales}
        (DOCS / "noaa.json").write_text(json.dumps(out, indent=1))
    except Exception as err:  # noqa: BLE001
        print("NOAA alerts not saved:", err)


def update_track(p5: pd.DataFrame, hist) -> dict:
    """Record new storm onsets and the feed's coverage, then score every past forecast."""
    p10 = p5["p10"].dropna()
    storms_f, cov_f = DOCS / "storms.csv", DOCS / "coverage.csv"
    old = pd.read_csv(storms_f) if storms_f.exists() else pd.DataFrame(columns=["onset_utc", "peak_pfu"])
    storms = track.merge_onsets(old, track.detect_onsets(p10), p10)
    storms.to_csv(storms_f, index=False)
    oldc = pd.read_csv(cov_f) if cov_f.exists() else pd.DataFrame(columns=["start_utc", "end_utc"])
    cov = track.merge_coverage(oldc, p10.index.min(), p10.index.max())
    cov.to_csv(cov_f, index=False)
    thr = {h: live.PortableModel(ROOT / "models" / f"sepcast_{h}h.json").threshold for h in HORIZONS}
    out = track.score(pd.read_csv(hist), storms, cov, thr)
    out["checked_through_utc"] = cov.end_utc.max()
    (DOCS / "track.json").write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    main()
