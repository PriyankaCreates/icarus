"""Live forecasts from NOAA SWPC's public real-time GOES feeds.

Feeds (JSON, no key needed, updated every few minutes by NOAA):
  https://services.swpc.noaa.gov/json/goes/primary/integral-protons-7-day.json
  https://services.swpc.noaa.gov/json/goes/primary/xrays-7-day.json

The saved model is plain data (LightGBM's own text format plus the isotonic
calibration as two arrays), so loading it needs only lightgbm and numpy.
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from . import features

SWPC = "https://services.swpc.noaa.gov/json/goes/primary"
PROTON_URL = f"{SWPC}/integral-protons-7-day.json"
XRAY_URL = f"{SWPC}/xrays-7-day.json"
ENERGY = {">=10 MeV": "p10", ">=30 MeV": "p30", ">=50 MeV": "p50", ">=100 MeV": "p100"}
BAND = {"0.1-0.8nm": "xl", "0.05-0.4nm": "xs"}


def fetch_json(url: str, timeout: int = 60):
    req = urllib.request.Request(url, headers={"User-Agent": "sepcast-dashboard"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def parse_protons(records: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(records)
    df = df[df["energy"].isin(ENERGY)]
    df["t"] = pd.to_datetime(df["time_tag"], utc=True).dt.tz_localize(None)
    wide = df.pivot_table(index="t", columns="energy", values="flux", aggfunc="mean")
    wide = wide.rename(columns=ENERGY)
    out = wide.reindex(columns=list(ENERGY.values())).astype(float)
    out = out.where(out > 0)
    return out.resample("5min").mean()


def parse_xrays(records: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(records)
    df = df[df["energy"].isin(BAND)]
    df["t"] = pd.to_datetime(df["time_tag"], utc=True).dt.tz_localize(None)
    wide = df.pivot_table(index="t", columns="energy", values="flux", aggfunc="mean").rename(columns=BAND)
    out = wide.reindex(columns=["xl", "xs"]).astype(float)
    out = out.where(out > 0)
    return out.resample("5min").mean()


# ---------------- portable model ----------------
def save_model(cal, threshold: float, path: Path, meta: dict) -> None:
    obj = {"features": cal.features, "threshold": float(threshold),
           "iso_x": cal.iso.X_thresholds_.tolist(), "iso_y": cal.iso.y_thresholds_.tolist(),
           "booster": cal.model.booster_.model_to_string(), **meta}
    path.write_text(json.dumps(obj))


class PortableModel:
    def __init__(self, path: Path):
        import lightgbm as lgb
        obj = json.loads(Path(path).read_text())
        self.meta = {k: v for k, v in obj.items() if k not in ("booster", "iso_x", "iso_y")}
        self.features = obj["features"]
        self.threshold = obj["threshold"]
        self.iso_x, self.iso_y = np.array(obj["iso_x"]), np.array(obj["iso_y"])
        self.booster = lgb.Booster(model_str=obj["booster"])

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        raw = self.booster.predict(df[self.features].astype(float))
        return np.interp(raw, self.iso_x, self.iso_y)


def latest_features(p5: pd.DataFrame, x5: pd.DataFrame) -> pd.DataFrame:
    """Features for every complete hour in the feed."""
    f = features.build_features(p5, x5)
    # 5-minute samples are stamped at their start, so the last one ends 5 min later
    last_full = (min(p5.index.max(), x5.index.max()) + pd.Timedelta("5min")).floor("1h")
    return f.loc[:last_full]
