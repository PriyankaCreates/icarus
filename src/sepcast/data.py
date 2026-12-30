"""Load and clean the raw GOES proton, GOES X-ray and CLEAR event files.

Everything is returned on a regular UTC time grid:
  * protons: 5-minute integral fluxes (pfu) for >10, >30, >50 and >100 MeV
  * xrays:   5-minute soft X-ray fluxes (W/m^2), long (1-8 A) and short (0.5-4 A)
  * events:  one row per >10 MeV / 10 pfu SEP event from the CLEAR benchmark
"""
from __future__ import annotations

import io
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
EVENT_FILE = "GOES_integral_PRIMARY.1986-02-03.2025-09-10_sep_events.csv"
EVENT_PREFIX = ">10.0 MeV 10.0 pfu"
CHANNELS = {"p10": "10.0--1", "p30": "30.0--1", "p50": "50.0--1", "p100": "100.0--1"}

# Which spacecraft is primary when. Taken from the "Experiment" column of the
# CLEAR operational list (the satellite CLEAR itself used for each period),
# with the other satellites as fall-backs to fill gaps.
PRIMARY = [
    ("1986-01-01", "1987-03-01", "GOES-06"),
    ("1987-03-01", "1995-01-01", "GOES-07"),
    ("1995-01-01", "2003-06-18", "GOES-08"),
    ("2003-06-18", "2010-05-01", "GOES-11"),
    ("2010-05-01", "2017-12-14", "GOES-13"),
    ("2017-12-14", "2020-03-05", "GOES-15"),
    ("2020-03-05", "2025-09-11", "GOES-RT"),
]

# NOAA's recommended correction for GOES 1-15 XRS: the archived fluxes carry
# SWPC scaling factors; dividing by them gives "true" fluxes, which is what
# GOES-R (16+) and the live SWPC feeds report. Without it the 2020+ live data
# would read ~1.4x higher than the training data.
XRS_SCALE = {"xl": 0.7, "xs": 0.85}


def load_events(path: Path | None = None) -> pd.DataFrame:
    """CLEAR >10 MeV, 10 pfu SEP events: start, end, peak flux, peak time."""
    path = path or RAW / "clear" / EVENT_FILE
    raw = pd.read_csv(path)
    p = EVENT_PREFIX
    ev = pd.DataFrame({
        "start": pd.to_datetime(raw[f"{p} SEP Start Time"], errors="coerce"),
        "end": pd.to_datetime(raw[f"{p} SEP End Time"], errors="coerce"),
        "peak_pfu": pd.to_numeric(raw[f"{p} Max Flux (pfu)"], errors="coerce"),
        "peak_time": pd.to_datetime(raw[f"{p} Max Flux Time"], errors="coerce"),
        "spacecraft": raw["Experiment"],
        "flare_class": raw.get("Flare Class"),
        "source_lon": pd.to_numeric(raw.get("Event Source Longitude"), errors="coerce"),
    })
    ev = ev.dropna(subset=["start"]).sort_values("start").reset_index(drop=True)
    ev["end"] = ev["end"].fillna(ev["start"] + pd.Timedelta(hours=1))
    return ev


def _read_flux_file(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["dates"], index_col="dates")
    out = pd.DataFrame(index=df.index)
    for name, col in CHANNELS.items():
        out[name] = pd.to_numeric(df[col], errors="coerce") if col in df else np.nan
    out = out.where(out > 0)  # negatives / zeros are fill values
    return out[~out.index.duplicated()].sort_index()


def load_protons(raw_dir: Path | None = None) -> pd.DataFrame:
    """Stitched 5-minute proton fluxes from the primary GOES of each period."""
    raw_dir = raw_dir or RAW / "clear"
    per_sc = {}
    for f in sorted(raw_dir.glob("fluxes_GOES-*_integral*.csv")):
        if "secondary" in f.name:
            continue
        per_sc[f.name.split("_")[1]] = _read_flux_file(f)
    grid = pd.date_range(PRIMARY[0][0], PRIMARY[-1][1], freq="5min", inclusive="left")
    out = pd.DataFrame(index=grid, columns=list(CHANNELS), dtype=float)
    out["source"] = ""
    for a, b, sc in PRIMARY:
        sl = slice(a, pd.Timestamp(b) - pd.Timedelta("5min"))
        if sc in per_sc:
            blk = per_sc[sc].loc[sl].reindex(out.loc[sl].index)
            out.loc[sl, list(CHANNELS)] = blk.values
            out.loc[sl, "source"] = np.where(blk["p10"].notna(), sc, "")
    # fill remaining gaps from any other spacecraft
    for sc, df in per_sc.items():
        miss = out["p10"].isna()
        if not miss.any():
            break
        blk = df.reindex(out.index[miss])
        ok = blk["p10"].notna()
        idx = blk.index[ok]
        out.loc[idx, list(CHANNELS)] = blk.loc[ok, list(CHANNELS)].values
        out.loc[idx, "source"] = sc
    return out


def _read_xrs_file(path: Path) -> pd.DataFrame:
    text = path.read_text(errors="replace")
    i = text.find("\ndata:")
    body = text[text.index("\n", i + 1) + 1:] if i >= 0 else text
    df = pd.read_csv(io.StringIO(body), na_values=[-99999, -99999.0, "-99999"])
    df.columns = [c.strip() for c in df.columns]
    if "A_AVG" in df:  # GOES 13-15 1-minute format: A = short, B = long channel
        df = df.rename(columns={"A_AVG": "xs", "B_AVG": "xl"})
        for ch, q in (("xs", "A_QUAL_FLAG"), ("xl", "B_QUAL_FLAG")):
            if q in df:
                df.loc[pd.to_numeric(df[q], errors="coerce").fillna(0) != 0, ch] = np.nan
    t = pd.to_datetime(df["time_tag"], errors="coerce")
    out = pd.DataFrame({c: pd.to_numeric(df[c], errors="coerce").values for c in ("xl", "xs")}, index=t)
    out = out[out.index.notna()]
    out = out.where(out > 0)
    return out.resample("5min").mean()


def load_xrays(raw_dir: Path | None = None) -> pd.DataFrame:
    """5-minute X-ray fluxes, median over the satellites available, scaled to true flux."""
    raw_dir = raw_dir or RAW / "xrs"
    frames: dict[str, list[pd.DataFrame]] = {}
    for f in sorted(raw_dir.glob("g*_xrs_*m_*.csv")):
        frames.setdefault(f.name[:3], []).append(_read_xrs_file(f))
    sats = []
    for sat, fs in frames.items():
        df = pd.concat(fs).sort_index()
        sats.append(df[~df.index.duplicated()])
    out = {}
    for ch in ("xl", "xs"):
        wide = pd.concat([s[ch] for s in sats], axis=1)
        out[ch] = wide.median(axis=1) / XRS_SCALE[ch]
    return pd.DataFrame(out).sort_index()
