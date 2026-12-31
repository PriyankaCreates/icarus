import json
from datetime import datetime, timezone

from sepcast import scoreboard

LATEST = {
    "issued_utc": "2026-12-31T06:00Z", "generated_utc": "2026-12-31T06:23Z",
    "storm_in_progress": False, "p10_now_pfu": 0.316, "max_flare_24h": "C7.9",
    "forecasts": {"6": {"probability": 0.0009, "warning": False, "threshold": 0.2034, "climatology": 0.0041},
                  "12": {"probability": 0.0021, "warning": False, "threshold": 0.1624, "climatology": 0.0082},
                  "24": {"probability": 0.3, "warning": True, "threshold": 0.1638, "climatology": 0.016}},
}
LAST = datetime(2026, 12, 31, 6, 5, tzinfo=timezone.utc)


def test_submission_follows_ccmc_layout(tmp_path):
    sub = scoreboard.build_submission(LATEST, LAST, "19")
    s = sub["sep_forecast_submission"]
    assert s["model"] == {"short_name": "Icarus", "spase_id": scoreboard.SPASE_ID}
    assert s["issue_time"] == "2026-12-31T06:23:00Z" and s["mode"] == "forecast"
    pi = s["triggers"][0]["particle_intensity"]
    assert pi["observatory"] == "GOES-19" and pi["last_data_time"] == "2026-12-31T06:05:00Z"
    assert "ongoing_events" not in pi
    assert [f["prediction_window"]["end_time"] for f in s["forecasts"]] == [
        "2026-12-31T12:00:00Z", "2026-12-31T18:00:00Z", "2027-01-01T06:00:00Z"]
    for f in s["forecasts"]:
        assert f["energy_channel"] == {"min": 10, "max": -1, "units": "MeV"}
        assert f["species"] == "proton" and f["location"] == "earth"
        # CCMC: in forecast mode the window must start within an hour of the issue time
        assert f["prediction_window"]["start_time"] == s["issue_time"]
        assert f["probabilities"][0]["threshold"] == 10.0
    assert [f["all_clear"]["all_clear_boolean"] for f in s["forecasts"]] == [True, True, False]
    assert s["forecasts"][2]["all_clear"]["probability_threshold"] == 0.1638

    path = scoreboard.write(sub, tmp_path)
    assert path.parent.name == "2026"
    assert path.name == "Icarus.2026-12-31T062300Z.2026-12-31T062300Z.json"
    assert json.loads(path.read_text()) == sub


def test_storm_in_progress_is_never_all_clear():
    latest = dict(LATEST, storm_in_progress=True)
    s = scoreboard.build_submission(latest, LAST, "19")["sep_forecast_submission"]
    assert all(not f["all_clear"]["all_clear_boolean"] for f in s["forecasts"])
    assert s["triggers"][0]["particle_intensity"]["ongoing_events"][0]["threshold"] == 10.0


def test_late_run_drops_closed_windows(tmp_path):
    latest = dict(LATEST, generated_utc="2026-12-31T13:10Z")
    sub = scoreboard.build_submission(latest, LAST)
    s = sub["sep_forecast_submission"]
    assert [f["native_id"][-3:] for f in s["forecasts"]] == ["12h", "24h"]
    assert s["triggers"][0]["particle_intensity"]["observatory"] == "GOES"
    gone = scoreboard.build_submission(dict(LATEST, generated_utc="2027-01-02T00:00Z"), LAST)
    assert scoreboard.write(gone, tmp_path) is None


def test_dashboard_writes_a_scoreboard_file(tmp_path, monkeypatch):
    import pandas as pd
    import update_dashboard as ud

    monkeypatch.setattr(ud, "ROOT", tmp_path)
    idx = pd.date_range("2026-12-31 05:00", periods=13, freq="5min")
    p5 = pd.DataFrame({"p10": 0.3}, index=idx)
    records = [{"time_tag": "2026-12-31T06:00:00Z", "satellite": 19, "energy": ">=10 MeV", "flux": 0.3}]
    ud.write_scoreboard(LATEST, p5, records)
    files = list((tmp_path / "scoreboard" / "forecasts" / "2026").glob("*.json"))
    assert len(files) == 1
    s = json.loads(files[0].read_text())["sep_forecast_submission"]
    assert s["triggers"][0]["particle_intensity"] == {
        "observatory": "GOES-19", "instrument": "SGPS", "last_data_time": "2026-12-31T06:05:00Z"}
