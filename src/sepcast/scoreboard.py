"""Daily forecasts in the JSON format of NASA CCMC's SEP Scoreboard.

The Scoreboard (https://ccmc.gsfc.nasa.gov/scoreboards/sep/) collects real-time forecasts from registered
models as one JSON file per forecast, following its schema (sep_scoreboard_example_json_file.json and the
visual schema on that page). This module turns the dictionary that scripts/update_dashboard.py writes to
docs/data/latest.json into such a file. It uses only the standard library.

Choices, all in one place so they can be changed once CCMC registers the model:
- one file per daily run, with one forecast block per horizon (6, 12 and 24 hours);
- every block is the >10 MeV, 10 pfu event at Earth, given as a probability and an all clear;
- the prediction window starts at the issue time (when the file is made) and ends at the forecast hour plus the
  horizon, so a late run shortens the window rather than reaching back before the issue time;
- all clear is false when the warning threshold is crossed and also while a storm is already under way
  (the live page does not warn during a storm, but the flux is above 10 pfu, so it is not clear either).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

MODEL_SHORT_NAME = "Icarus"
# CCMC assigns the SPASE id when it registers the model; this placeholder follows the form in CCMC's example.
SPASE_ID = "spase://CCMC/SimulationModel/Icarus/v1"
THRESHOLD_PFU = 10.0
ENERGY_CHANNEL = {"min": 10, "max": -1, "units": "MeV"}


def _parse(ts: str) -> datetime:
    """'2026-12-31T06:00Z' or '2026-12-31T06:00:00Z' to an aware UTC datetime."""
    ts = ts.rstrip("Z")
    fmt = "%Y-%m-%dT%H:%M:%S" if ts.count(":") == 2 else "%Y-%m-%dT%H:%M"
    return datetime.strptime(ts, fmt).replace(tzinfo=timezone.utc)


def _fmt(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_submission(latest: dict, last_data_time: datetime, satellite: str | None = None,
                     short_name: str = MODEL_SHORT_NAME, spase_id: str = SPASE_ID,
                     mode: str = "forecast") -> dict:
    """One Scoreboard submission from a latest.json dictionary.

    latest: the dictionary from update_dashboard.run (issued_utc is the last complete hour of data,
            generated_utc is when the run made it).
    last_data_time: time of the last GOES proton reading the forecast used.
    satellite: the GOES satellite number the NOAA feed reports, e.g. "18".
    """
    hour = _parse(latest["issued_utc"])
    issue = _parse(latest["generated_utc"])
    in_storm = bool(latest["storm_in_progress"])

    pi = {"observatory": f"GOES-{satellite}" if satellite else "GOES",
          "instrument": "SGPS",
          "last_data_time": _fmt(last_data_time)}
    if in_storm:
        pi["ongoing_events"] = [{"threshold": THRESHOLD_PFU, "energy_min": 10, "energy_max": -1}]

    forecasts = []
    for h in sorted(latest["forecasts"], key=int):
        f = latest["forecasts"][h]
        end = hour + timedelta(hours=int(h))
        if end <= issue:
            continue  # the run was so late that this window had already closed
        forecasts.append({
            "energy_channel": dict(ENERGY_CHANNEL),
            "species": "proton",
            "location": "earth",
            "prediction_window": {"start_time": _fmt(issue), "end_time": _fmt(end)},
            "probabilities": [{"probability_value": round(float(f["probability"]), 4),
                               "threshold": THRESHOLD_PFU, "threshold_units": "pfu"}],
            "all_clear": {"all_clear_boolean": not (bool(f["warning"]) or in_storm),
                          "threshold": THRESHOLD_PFU, "threshold_units": "pfu",
                          "probability_threshold": round(float(f["threshold"]), 4)},
            "native_id": f"{short_name}_{issue.strftime('%Y%m%dT%H%M')}_{h}h",
        })

    return {"sep_forecast_submission": {
        "model": {"short_name": short_name, "spase_id": spase_id},
        "issue_time": _fmt(issue),
        "mode": mode,
        "triggers": [{"particle_intensity": pi}],
        "forecasts": forecasts,
    }}


def filename(sub: dict) -> str:
    """CCMC's default name: <short_name>.<prediction window start>.<issue time>.json, colons removed."""
    s = sub["sep_forecast_submission"]
    start = s["forecasts"][0]["prediction_window"]["start_time"] if s["forecasts"] else s["issue_time"]
    return f"{s['model']['short_name']}.{start}.{s['issue_time']}.json".replace(":", "")


def write(sub: dict, out_dir: Path) -> Path | None:
    """Write the file under out_dir/<year>/ and return its path (None if no window was still open)."""
    if not sub["sep_forecast_submission"]["forecasts"]:
        return None
    year = sub["sep_forecast_submission"]["issue_time"][:4]
    path = Path(out_dir) / year / filename(sub)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sub, indent=1) + "\n")
    return path
