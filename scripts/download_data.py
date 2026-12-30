"""Download the raw data this project uses.

Sources (both public, no account needed):
  * CLEAR SEP Benchmark Dataset v2.0, hosted by NASA CCMC
    https://ccmc.gsfc.nasa.gov/swxcoe/clear/benchmark.php
    - the operational SEP event list (GOES integral fluxes, 1986-2025)
    - 5-minute GOES integral proton flux series, one file per spacecraft
  * NOAA NCEI GOES Space Environment Monitor archive (legacy GOES 5-15)
    https://www.ncei.noaa.gov/data/goes-space-environment-monitor/access/avg/
    - 5-minute XRS soft X-ray flux, one file per spacecraft per month

Usage:  python scripts/download_data.py [--xrs-start 1986-01] [--xrs-end 2020-02]
Files land in data/raw/ and are skipped if already present.
"""
from __future__ import annotations

import argparse
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

CLEAR = "https://ccmc.gsfc.nasa.gov/swxcoe/clear/clear_data"
EVENT_LIST = "core_lists/GOES_integral_PRIMARY.1986-02-03.2025-09-10_sep_events.csv"
FLUX_FILES = [
    "fluxes_GOES-06_integral_19860101_19941130.csv",
    "fluxes_GOES-07_integral_19870301_19960831.csv",
    "fluxes_GOES-08_integral_19950101_20030531.csv",
    "fluxes_GOES-10_integral_19980709_20040630.csv",
    "fluxes_GOES-11_integral_20030618_20110228.csv",
    "fluxes_GOES-13_integral_20100501_20171214.csv",
    "fluxes_GOES-15_integral_20110101_20200304.csv",
    "fluxes_GOES-RT_integral_primary_20200308_20250910.csv",
]
NCEI = "https://www.ncei.noaa.gov/data/goes-space-environment-monitor/access/avg"


def fetch(url: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    tmp.rename(dest)
    return dest


def listing(url: str) -> list[str]:
    with urllib.request.urlopen(url, timeout=60) as r:
        html = r.read().decode("utf-8", "replace")
    return re.findall(r'href="([^"?/][^"]*)"', html)


def months(start: str, end: str):
    y, m = map(int, start.split("-"))
    ey, em = map(int, end.split("-"))
    while (y, m) <= (ey, em):
        yield y, m
        m += 1
        if m == 13:
            y, m = y + 1, 1


def xrs_jobs(y: int, m: int) -> list[tuple[str, Path]]:
    base = f"{NCEI}/{y}/{m:02d}/"
    jobs = []
    try:
        sats = [s.rstrip("/") for s in listing(base) if s.startswith("goes")]
    except Exception as e:  # missing month
        print(f"  no listing for {y}-{m:02d}: {e}", file=sys.stderr)
        return jobs
    for sat in sats:
        try:
            files = listing(f"{base}{sat}/csv/")
        except Exception:
            continue
        # 5-minute averages where NCEI has them (GOES 5-12); GOES 13-15 only
        # have 1-minute averages, which data.py resamples to 5 minutes.
        five = [f for f in files if re.search(r"_xrs_5m_\d{8}_\d{8}\.csv$", f)]
        one = [f for f in files if re.search(r"_xrs_1m_\d{8}_\d{8}\.csv$", f)]
        for fn in five or one:
            jobs.append((f"{base}{sat}/csv/{fn}", RAW / "xrs" / fn))
    return jobs


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--xrs-start", default="1986-01")
    ap.add_argument("--xrs-end", default="2020-02")
    ap.add_argument("--skip-xrs", action="store_true")
    args = ap.parse_args()

    fetch(f"{CLEAR}/{EVENT_LIST}", RAW / "clear" / Path(EVENT_LIST).name)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda f: fetch(f"{CLEAR}/standalone_products/goes_flux_time_series/{f}",
                                    RAW / "clear" / f), FLUX_FILES))
    print("CLEAR event list and proton fluxes: done")
    if args.skip_xrs:
        return
    with ThreadPoolExecutor(8) as ex:
        jobs = [j for js in ex.map(lambda ym: xrs_jobs(*ym), months(args.xrs_start, args.xrs_end)) for j in js]
        print(f"{len(jobs)} XRS monthly files")
        list(ex.map(lambda j: fetch(*j), jobs))
    print("XRS: done")


if __name__ == "__main__":
    main()
