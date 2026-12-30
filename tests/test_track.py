import numpy as np
import pandas as pd

from sepcast import track


def _series(values, start="2024-05-10T00:00"):
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq="5min"), dtype=float)


def test_onset_needs_three_points_after_a_point_below():
    s = _series([1, 2, 12, 11, 15, 20, 9, 12, 12, 1])
    assert track.detect_onsets(s) == [s.index[2]]
    assert track.detect_onsets(_series([12, 12, 12, 12])) == []  # already above at the start


def test_merge_keeps_one_onset_per_storm():
    s = _series([1, 12, 12, 12] + [12] * 50)
    first = track.merge_onsets(pd.DataFrame(columns=["onset_utc", "peak_pfu"]), track.detect_onsets(s), s)
    again = track.merge_onsets(first, [s.index[1] + pd.Timedelta(hours=2)], s)
    assert len(first) == 1 and len(again) == 1


def test_scoring_outcomes():
    hist = pd.DataFrame({"issued_utc": ["2024-05-10T00:00Z", "2024-05-11T00:00Z", "2024-05-12T00:00Z", "2024-05-20T00:00Z"],
                         "p6": [0.5, 0.01, 0.5, 0.5], "p12": [0.5, 0.01, 0.5, 0.5], "p24": [0.5, 0.01, 0.5, 0.5],
                         "storm_in_progress": [0, 0, 0, 0]})
    onsets = pd.DataFrame({"onset_utc": ["2024-05-10T03:00Z", "2024-05-11T20:00Z"], "peak_pfu": [50, 20]})
    cov = pd.DataFrame({"start_utc": ["2024-05-09T00:00Z"], "end_utc": ["2024-05-13T00:00Z"]})
    out = track.score(hist, onsets, cov, {6: 0.2, 12: 0.2, 24: 0.2})
    f = out["forecasts"]
    assert f[0]["outcome6"] == "hit"
    assert f[1]["outcome6"] == "all clear" and f[1]["outcome24"] == "miss"
    assert f[2]["outcome24"] == "false alarm"
    assert f[3]["outcome6"] == "pending"
    assert out["totals"]["6"]["hit"] == 1


def test_gap_in_coverage_is_no_data():
    hist = pd.DataFrame({"issued_utc": ["2024-05-10T00:00Z"], "p6": [0.5], "p12": [0.5], "p24": [0.5], "storm_in_progress": [0]})
    cov = pd.DataFrame({"start_utc": ["2024-05-01T00:00Z", "2024-05-10T12:00Z"], "end_utc": ["2024-05-10T02:00Z", "2024-05-20T00:00Z"]})
    out = track.score(hist, pd.DataFrame(columns=["onset_utc", "peak_pfu"]), cov, {6: 0.2, 12: 0.2, 24: 0.2})
    assert out["forecasts"][0]["outcome6"] == "no data"
