"""Write notebooks/demo.ipynb (run once; the notebook is committed)."""
import json
import sys

from _common import ROOT

REPO = sys.argv[1] if len(sys.argv) > 1 else "icarus"
cells = [
    ("markdown", f"""# Solar proton storm forecasts: demo

This notebook loads the saved models from the [{REPO}](https://github.com/PriyankaCreates/{REPO}) repo and
1. replays September 2017, when two large proton storms hit, using a small sample of the archived GOES data, and
2. runs today's forecast from NOAA's live GOES feed.

It needs no account and runs in about a minute."""),
    ("code", f"""!git clone -q https://github.com/PriyankaCreates/{REPO}.git
%cd {REPO}
!pip install -q -r requirements-live.txt matplotlib"""),
    ("code", """import sys; sys.path.insert(0, "src"); sys.path.insert(0, "scripts")
import pandas as pd, matplotlib.pyplot as plt
from sepcast import features, live

s = pd.read_csv("data/sample/sept2017_5min.csv.gz", index_col=0, parse_dates=True)
f = features.build_features(s[["p10", "p30", "p50", "p100"]], s[["xl", "xs"]])
probs = {h: live.PortableModel(f"models/sepcast_{h}h.json").predict(f) for h in (6, 12, 24)}
out = pd.DataFrame(probs, index=f.index).loc["2017-09-03":"2017-09-15"]
out[f.loc[out.index, "p10_last"] >= 1] = float("nan")   # storm in progress: no start-of-storm forecast
out.head()"""),
    ("code", """fig, (a, b) = plt.subplots(2, 1, figsize=(11, 5), sharex=True)
sl = s.loc["2017-09-03":"2017-09-15"]
a.semilogy(sl.index, sl["p10"], label=">10 MeV protons (pfu)"); a.axhline(10, ls="--", c="gray")
a.semilogy(sl.index, sl["xl"] * 1e6, alpha=.6, label="X-rays (scaled)"); a.legend()
for h in (6, 12, 24):
    b.plot(out.index, out[h], label=f"chance of a storm starting within {h} h")
b.set_ylim(0, 1); b.legend(); plt.show()"""),
    ("markdown", "## Today's forecast from NOAA's live feed"),
    ("code", """import update_dashboard as ud
latest, recent = ud.run(live.fetch_json(live.PROTON_URL), live.fetch_json(live.XRAY_URL))
latest"""),
    ("markdown", """## Reproduce everything

The full run downloads about 800 MB (CLEAR benchmark proton fluxes and NOAA X-ray archive) and takes
roughly half an hour on Colab:

```
!pip install -q -r requirements.txt
!python scripts/download_data.py && python scripts/build_dataset.py && python scripts/run_experiments.py
```"""),
]
nb = {"cells": [{"cell_type": t, "metadata": {}, "source": src.splitlines(keepends=True),
                 **({"outputs": [], "execution_count": None} if t == "code" else {})} for t, src in cells],
      "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3"},
                   "colab": {"provenance": []}}, "nbformat": 4, "nbformat_minor": 5}
(ROOT / "notebooks").mkdir(exist_ok=True)
(ROOT / "notebooks" / "demo.ipynb").write_text(json.dumps(nb, indent=1))
print("notebook written for", REPO)
