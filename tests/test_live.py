import json

import numpy as np
import pandas as pd

from sepcast import live, models
from sepcast.labels import HORIZONS


def _records(days=4):
    idx = pd.date_range("2024-05-01", periods=days * 288, freq="5min")
    rng = np.random.default_rng(1)
    pr, xr = [], []
    for t in idx:
        tt = t.strftime("%Y-%m-%dT%H:%M:%SZ")
        for e, v in ((">=10 MeV", 0.4), (">=30 MeV", 0.2), (">=50 MeV", 0.15), (">=100 MeV", 0.1), (">=5 MeV", 1.0)):
            pr.append({"time_tag": tt, "satellite": 18, "flux": v * 10 ** rng.normal(0, .05), "energy": e})
        xr.append({"time_tag": tt, "satellite": 16, "flux": 2e-6, "energy": "0.1-0.8nm"})
        xr.append({"time_tag": tt, "satellite": 16, "flux": 2e-7, "energy": "0.05-0.4nm"})
    return pr, xr


def test_parsers_make_regular_frames():
    pr, xr = _records(1)
    p5, x5 = live.parse_protons(pr), live.parse_xrays(xr)
    assert list(p5.columns) == ["p10", "p30", "p50", "p100"]
    assert list(x5.columns) == ["xl", "xs"]
    assert (p5.index.to_series().diff().dropna() == pd.Timedelta("5min")).all()
    assert np.isclose(x5["xl"].iloc[0], 2e-6)


def test_portable_model_round_trip_and_dashboard(tmp_path, monkeypatch):
    import update_dashboard as ud

    pr, xr = _records(4)
    f = live.latest_features(live.parse_protons(pr), live.parse_xrays(xr)).dropna(subset=["p10_now"])
    rng = np.random.default_rng(0)
    y = (rng.random(len(f)) < 0.2).astype(int)
    m = models.gbm().set_params(n_estimators=20, min_child_samples=5).fit(f[models.ALL_FEATURES], y)
    raw = m.predict_proba(f[models.ALL_FEATURES])[:, 1]
    cal = models.Calibrated(m, models.fit_isotonic(raw, y), models.ALL_FEATURES)
    (tmp_path / "models").mkdir()
    for h in HORIZONS:
        live.save_model(cal, 0.5, tmp_path / "models" / f"sepcast_{h}h.json", {"base_rate": 0.2, "horizon_h": h})
    pm = live.PortableModel(tmp_path / "models" / "sepcast_24h.json")
    assert np.allclose(pm.predict(f), cal.predict(f), atol=1e-9)

    monkeypatch.setattr(ud, "ROOT", tmp_path)
    latest, recent = ud.run(pr, xr)
    assert set(latest["forecasts"]) == {"6", "12", "24"}
    assert latest["max_flare_24h"] == "C2.0"
    assert not latest["storm_in_progress"]
    assert len(recent["time"]) == len(recent["prob24"]) <= 168
    json.dumps(latest)
