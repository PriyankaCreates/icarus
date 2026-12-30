import numpy as np
import pandas as pd

from sepcast import features


def _fake(seed=0, days=6):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2021-01-01", periods=days * 288, freq="5min")
    p = pd.DataFrame({c: 10 ** rng.normal(-0.5, 0.3, len(idx)) for c in ("p10", "p30", "p50", "p100")}, index=idx)
    x = pd.DataFrame({"xl": 10 ** rng.normal(-6.5, 0.5, len(idx)), "xs": 10 ** rng.normal(-7.5, 0.5, len(idx))}, index=idx)
    return p, x


def test_no_lookahead():
    """Changing anything after t must not change the features at t."""
    p, x = _fake()
    t = pd.Timestamp("2021-01-04 12:00")
    base = features.build_features(p, x).loc[t]
    p2, x2 = p.copy(), x.copy()
    # the 5-minute sample stamped t covers t..t+5min, so it is in the future too
    p2.loc[t:] *= 1000
    x2.loc[t:] *= 1000
    moved = features.build_features(p2, x2).loc[t]
    pd.testing.assert_series_equal(base, moved)


def test_future_flare_is_invisible_but_past_flare_is_seen():
    p, x = _fake()
    t = pd.Timestamp("2021-01-04 12:00")
    x2 = x.copy()
    x2.loc["2021-01-04 12:30"] = [1e-3, 1e-4]          # X10 flare after t
    f = features.build_features(p, x2)
    assert f.loc[t, "xl_max3"] < -4
    assert f.loc[t + pd.Timedelta("1h"), "xl_max3"] > -3.1
    assert f.loc[t + pd.Timedelta("1h"), "hrs_since_m1"] == 0


def test_hours_since_m1_caps_at_72():
    p, x = _fake()
    f = features.build_features(p, x)
    assert f["hrs_since_m1"].max() <= 72
