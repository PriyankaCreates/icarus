import numpy as np
import pandas as pd

from sepcast import metrics


def test_scores_known_table():
    y = np.array([1, 1, 0, 0, 0, 0, 0, 0, 0, 1])
    w = np.array([1, 0, 1, 0, 0, 0, 0, 0, 0, 1])
    s = metrics.scores(y, w)
    assert (s["tp"], s["fp"], s["fn"], s["tn"]) == (2, 1, 1, 6)
    assert np.isclose(s["POD"], 2 / 3) and np.isclose(s["FAR"], 1 / 3)
    assert np.isclose(s["TSS"], 2 / 3 - 1 / 7)


def test_perfect_forecast_has_hss_one():
    y = np.array([0, 1, 0, 1, 0])
    assert np.isclose(metrics.scores(y, y)["HSS"], 1.0)


def test_climatology_bss_is_zero():
    y = np.array([0] * 90 + [1] * 10)
    assert np.isclose(metrics.prob_scores(y, np.full(100, 0.1), 0.1)["BSS"], 0.0)


def test_event_level_counts_hits_and_false_episodes():
    idx = pd.date_range("2020-01-01", periods=200, freq="1h")
    ev = pd.DataFrame({"start": [idx[100]], "end": [idx[110]]})
    warn = np.zeros(200, bool)
    warn[95:100] = True      # warned 5 h before the storm: a hit
    warn[20:23] = True       # nothing follows: a false episode
    r = metrics.event_level(idx, warn, np.ones(200, bool), ev, horizon=24)
    assert r["storms"] == 1 and r["storms_warned"] == 1
    assert r["false_episodes"] == 1 and r["warning_episodes"] == 2
    assert r["median_lead_h"] == 5


def test_short_gaps_merge_into_one_episode():
    idx = pd.date_range("2020-01-01", periods=100, freq="1h")
    ev = pd.DataFrame({"start": [idx[-1] + pd.Timedelta(days=30)], "end": [idx[-1] + pd.Timedelta(days=31)]})
    warn = np.zeros(100, bool)
    warn[10:12] = True
    warn[14:16] = True       # 2-hour gap, merges
    r = metrics.event_level(idx, warn, np.ones(100, bool), ev, horizon=6, merge_gap_h=3)
    assert r["warning_episodes"] == 1
