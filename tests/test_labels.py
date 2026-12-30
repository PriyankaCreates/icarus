import numpy as np
import pandas as pd

from sepcast import labels

EV = pd.DataFrame({"start": pd.to_datetime(["2020-01-02 10:30", "2020-01-05 00:00"]),
                   "end": pd.to_datetime(["2020-01-02 20:00", "2020-01-05 06:00"])})
IDX = pd.date_range("2020-01-01", "2020-01-06", freq="1h")


def test_onset_window_is_open_at_t_and_closed_at_t_plus_h():
    y6 = pd.Series(labels.onset_within(IDX, EV, 6), index=IDX)
    assert y6["2020-01-02 04:00"] == 0          # onset 6.5 h ahead
    assert y6["2020-01-02 05:00"] == 1          # 5.5 h ahead
    assert y6["2020-01-02 10:00"] == 1          # 0.5 h ahead
    assert y6["2020-01-04 18:00"] == 1          # exactly 6 h ahead counts
    assert y6["2020-01-05 00:00"] == 0          # onset at t itself is not a forecast


def test_in_event_marks_hours_inside_storms():
    ie = pd.Series(labels.in_event(IDX, EV), index=IDX)
    assert not ie["2020-01-02 10:00"]
    assert ie["2020-01-02 11:00"] and ie["2020-01-02 20:00"]
    assert not ie["2020-01-02 21:00"]


def test_make_labels_columns():
    lab = labels.make_labels(IDX, EV)
    assert {"eligible", "y6", "y12", "y24"} <= set(lab.columns)
    assert (lab["y24"] >= lab["y12"]).all() and (lab["y12"] >= lab["y6"]).all()
