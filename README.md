# Icarus: forecasting solar proton storms

[![tests](https://github.com/PriyankaCreates/icarus/actions/workflows/tests.yml/badge.svg)](https://github.com/PriyankaCreates/icarus/actions/workflows/tests.yml)
[![daily forecast](https://github.com/PriyankaCreates/icarus/actions/workflows/daily-forecast.yml/badge.svg)](https://github.com/PriyankaCreates/icarus/actions/workflows/daily-forecast.yml)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/PriyankaCreates/icarus/blob/main/notebooks/demo.ipynb)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25863229.svg)](https://doi.org/10.5281/zenodo.25863229)

**Live page:** https://priyankacreates.github.io/icarus/ shows today's chance of a storm, refreshed daily from NOAA's real-time GOES feed.

**Research note:** [paper/research_note.pdf](paper/research_note.pdf) sets out the method and results.

When the Sun flings out a burst of high-energy protons, satellites glitch, astronauts take extra dose and polar flights
reroute. NOAA calls it a solar radiation storm once protons above 10 MeV pass **10 pfu** at geostationary orbit.
This repo forecasts whether such a storm will **start** in the next 6, 12 or 24 hours, using only public GOES satellite
data, and scores the forecasts on NASA's public **CLEAR SEP Benchmark** event list (263 storms, 1986 to 2025).

A 2026 review of machine learning for this problem
([Kasapis et al., arXiv:2606.19539](https://arxiv.org/abs/2606.19539)) found most models are proofs of concept, with
false-alarm ratios of 25 to 45% and test setups that can't be compared. This project is built to be compared: one public
event list, a strict past-to-future test, and every baseline scored the same way.

## Results

A "false alarm" is a warning (consecutive warned hours, with gaps of up to 3 h bridged) that no storm followed within
the horizon. A storm counts as warned if any hour in the horizon before its onset was warned. Ranges are 95% Wilson
intervals on the share of storms warned.

### Every storm in the list, each solar cycle held out in turn

All 263 CLEAR storms from February 1986 to September 2025 are test storms once. For each of solar cycles 22 to 25, the
models are trained on the other three cycles (3-day gap at each edge) and every choice is made on those training cycles.
These models use proton data only, because the X-ray archive used here stops in March 2020.

| Horizon | Model | Storms warned | False alarms per year | Share of warnings that were false |
|---|---|---|---|---|
| **6 h** | **Gradient boosting (calibrated)** | **189 of 263 (72%, 66-77%)** | **9.3** | 66% |
| 6 h | Rising-flux rule | 144 of 263 (55%, 49-61%) | 13.0 | 78% |
| 6 h | Logistic regression | 115 of 263 (44%, 38-50%) | 7.4 | 72% |
| **12 h** | **Gradient boosting (calibrated)** | **203 of 263 (77%, 72-82%)** | **13.5** | 71% |
| 12 h | Rising-flux rule | 177 of 263 (67%, 61-73%) | 20.8 | 80% |
| 24 h | Gradient boosting (calibrated) | 217 of 263 (83%, 77-87%) | 32.6 | 82% |
| 24 h | Rising-flux rule | 205 of 263 (78%, 73-83%) | 30.8 | 81% |

- **At 6 and 12 hours the model warns more storms with fewer false alarms than the rule:** 45 more storms at 6 hours
  with about 30% fewer false alarms.
- **At 24 hours there is no real edge.** The model warns 12 more storms but raises slightly more false alarms.
- **Cycle 22 (1986-1996) is where every method does worst** (19 false alarms a year for the model at 6 hours, against
  4 to 7 in cycles 23 to 25).
- Training on later cycles to test an earlier one is not a real-time forecast, so the next test checks the result
  strictly past to future.

![Each cycle held out](figures/cycles_6h.png)

### Strictly past to future: trained on 1986-2011, tested on 2012-2025

77 storms, spanning the peak and decline of cycle 24 and most of cycle 25 (including the May 2024 storms). Protons only.

| Horizon | Model | Storms warned | False alarms per year | Share of warnings that were false | Median warning before onset |
|---|---|---|---|---|---|
| **6 h** | **Gradient boosting (calibrated)** | **60 of 77 (78%, 67-86%)** | **5.3** | 54% | 1.9 h |
| 6 h | Rising-flux rule | 44 of 77 (57%, 46-68%) | 12.0 | 78% | 2.1 h |
| 6 h | Logistic regression | 25 of 77 (32%, 23-44%) | 1.6 | 47% | 0.9 h |
| **12 h** | **Gradient boosting (calibrated)** | **64 of 77 (83%, 73-90%)** | **6.3** | 56% | 2.0 h |
| 12 h | Rising-flux rule | 54 of 77 (70%, 59-79%) | 16.1 | 79% | 3.0 h |
| 24 h | Gradient boosting (calibrated) | 67 of 77 (87%, 78-93%) | 11.6 | 68% | 5.5 h |
| 24 h | Rising-flux rule | 64 of 77 (83%, 73-90%) | 24.0 | 79% | 6.6 h |

- **At 6 hours the model warns 16 more storms than the rule with less than half its false alarms** (5.3 vs 12.0 a year).
- **The probabilities carry skill over climatology:** Brier skill score 0.15 (6 h), 0.11 (12 h), 0.07 (24 h).
- **Warnings come late.** The median warning is about 2 hours before onset at 6 and 12 hours. Many storms begin within
  an hour or two of their flare, and without the flare's position on the Sun (see limits) the model can't do much earlier.

![Storms warned vs false alarms](figures/tradeoff.png)

![September 2017](figures/sept_2017.png)

### Secondary check: adding X-ray flare data, tested on 2012-2020

With X-rays (available here up to March 2020), trained on 1986-2011 and tested on 2012-2020 (36 storms), the 6-hour
model warns 27 of 36 storms (75%, 59-86%) with 2.4 false alarms a year, against 22 storms and 9.1 false alarms for the
best rule (flare above a tuned class, or rising protons). On the same years the protons-only model warns 29 storms with
3.7 false alarms a year, so X-rays mainly remove false alarms. Full tables: `results/main_2012_2020.md`
([figure](figures/tradeoff_xray_2012_2020.png)). The probabilities are well calibrated
([figure](figures/reliability_24h.png)).

### Shuffled splits double the score

Several published SEP models are scored with random k-fold splits. Hours next to each other are nearly identical, so a
shuffled split puts near-copies of the test hours in training. Same model, same features, same data (1986-2020, with
X-rays), 24-hour horizon:

| Split | TSS | HSS | ROC AUC |
|---|---|---|---|
| Shuffled hours, random 5-fold | 0.62 | 0.58 | 0.99 |
| Blocked by 2-year chunks, 3-day gap | 0.30 | 0.29 | 0.89 |

![Split leakage](figures/split_leakage.png)

### What the model leans on

The biggest flare of the last 3 days, today's >10 MeV level and its 3-day peak, how many hours had M-class flares, and
the X-ray background ([figure](figures/importance_24h.png), 24-hour model with X-rays).

### Against published models

These numbers come from the review's Table 5 and use different event sets, windows and splits, so they are context, not a
head-to-head result. FAR is the false alarm ratio (share of warnings that were false).

| Model | POD | FAR | Notes |
|---|---|---|---|
| This repo, 6 h, protons only | 0.72 | 0.66 | each cycle held out, all 263 CLEAR storms |
| This repo, 6 h, protons only | 0.78 | 0.54 | trained 1986-2011, tested 2012-2025, 77 storms |
| This repo, 6 h, with X-rays | 0.75 | 0.43 | trained 1986-2011, tested 2012-2020, 36 storms |
| UMASEP | 0.81 | 0.34 | operational, real time |
| ESPERTA | 0.88 | 0.32 | |
| MS-SEP | 0.85 | 0.31 | 5 h window |
| AA | 0.76 | 0.34 | 24 h window |
| SEPNET | 0.64 | 0.23 | |

The honest reading: on a stricter and larger test, this model catches storms at a rate close to published models but
raises more false alarms than the best operational systems, which use the flare's position and radio data that this
repo doesn't.

## Method

**Data** (all public, no account):
- [CLEAR SEP Benchmark Dataset v2.0](https://ccmc.gsfc.nasa.gov/swxcoe/clear/benchmark.php) (NASA CCMC, University of
  Michigan and NASA JSC): the operational >10 MeV, 10 pfu event list, and 5-minute GOES integral proton fluxes for every
  spacecraft from GOES-6 to today's real-time feed.
- [NOAA NCEI GOES X-ray archive](https://www.ncei.noaa.gov/data/goes-space-environment-monitor/access/avg/): 5-minute
  (GOES 5-12) and 1-minute (GOES 13-15) soft X-ray flux, 1986 to March 2020, divided by NOAA's 0.7 and 0.85 scaling
  factors so it matches the "true flux" that GOES-16 onward and the live feed report.

**Target.** Every hour t with no storm in progress, predict whether a storm starts in (t, t+H] for H = 6, 12, 24 hours.
During a storm "it's happening" isn't a forecast, so those hours are neither issued nor scored (the "all clear" framing).

**Features** (38, all from data at or before t, at most 72 hours back so the live feed can supply them): >10, >30 and
>100 MeV levels, their 30-minute, 3-hour and 12-hour rises, enhancement over the day's background, spectral hardness;
X-ray level, peaks over 3 to 72 hours, temperature proxy, fluence, hours since the last M-class flare, count of M-class
hours. NOAA stamps 5-minute averages at the start of the interval, so data are re-stamped at the end before use; a test
checks that changing anything after t leaves the features at t unchanged.

**Models.** Rules with one threshold tuned on the training years; logistic regression; LightGBM. The LightGBM
probabilities are calibrated with isotonic regression on out-of-fold predictions (2-year blocks, 3-day gap), and the
warning threshold is the one that maximises the Heidke skill score on those same out-of-fold predictions, which
penalises false alarms more than TSS does. Nothing about the test years is used to choose anything.

## Limits

- No flare position on the Sun. Storms come mostly from flares on the Sun's western side, which are magnetically
  connected to Earth. Adding a flare list with locations is the biggest likely improvement.
- No coronal mass ejection, radio burst or electron data.
- X-rays stop in March 2020 in this build (see above); the live page does use X-rays from NOAA's feed.
- Warnings are issued hourly, and the median lead time is about 2 hours.
- The X-ray result rests on 36 test storms; the main results use 77 and 263 storms, but the 263-storm test trains on
  later cycles to score earlier ones.

## Live page

`scripts/update_dashboard.py` pulls NOAA SWPC's 7-day GOES proton and X-ray feeds, runs the saved models in
`models/` (plain JSON: LightGBM's text format plus the isotonic map, so the live job needs only numpy, pandas and
lightgbm) and writes `docs/data/`. A GitHub Actions workflow runs it daily at 00:15 UTC and commits the result; GitHub
Pages serves `docs/`. The live models are retrained on all hours with X-ray data (1986 to March 2020).

The page is a scroll story built with three.js. Scrolling flies the camera from the Sun, along the path the protons
take, to the Earth, its magnetic field and its auroras, and then through the week's chart, a replay of September 2017
and the headline test results. The scene follows the 24-hour forecast at four levels: calm (below half the warning
threshold), storm possible (from half of it), storm warning (at or above it) and storm under way (protons above
10 pfu now). The replay steps through all four. Its source is in `site/`; rebuild `docs/assets/app.js` with
`cd site && npm install && npm run build`. `python scripts/make_site_data.py` refreshes the replay and the headline
numbers in `docs/data/`. Without WebGL the page falls back to the same content on a static background.

The site has four pages. The landing page is the scroll story and today's forecast, dated by the forecast's own
issue time. The Earth there is drawn for the current moment: day and night from the real position of the Sun, the
Moon at its real phase (its distance is shortened to fit the view), and the view turned towards the visitor's part of
the world, guessed from the browser's time zone only. The background is the 9,096 stars of the Yale Bright Star
Catalogue at their true positions, with the plane of the Milky Way, drifting slowly. `record.html` holds the live
track record and a calendar of every day since 2012 (`python scripts/make_calendar.py` writes
`docs/data/calendar.json` from the 2012-2025 test). `alerts.html` shows NOAA SWPC's latest official alerts and space
weather scales, read in the visitor's browser from NOAA's public products, or from `docs/data/noaa.json`, which the
daily run saves as a fallback. `why.html` explains what proton storms do and what people can do when one is
forecast, with NOAA as the official source.

The record page keeps a live track record. Each daily run adds its forecast to `docs/data/history.csv`, records any
storm onsets it sees in the feed (`storms.csv`, the same definition as the tests: three 5-minute readings in a row at
or above 10 pfu) and the hours the feed covered (`coverage.csv`), then scores every forecast whose window has closed
as a hit, miss, false alarm or all clear (`track.json`, code in `src/sepcast/track.py`). A forecast issued during a
storm is not scored, and a window the feed did not cover is marked as no data. Records start on 30 December 2026.

Each run also saves its forecast in the JSON format of NASA CCMC's
[SEP Scoreboard](https://ccmc.gsfc.nasa.gov/scoreboards/sep/) (`scoreboard/forecasts/`, code in
`src/sepcast/scoreboard.py`): the 6, 12 and 24 hour probabilities of a >10 MeV, 10 pfu storm at Earth, each with an
all clear. `scripts/upload_scoreboard.py` sends new files to CCMC by anonymous FTP once the repository variable
`SEPSB_FTP_HOST` is set; until then nothing is sent.

Sun and Earth texture maps are by [Solar System Scope](https://www.solarsystemscope.com/textures/) (CC BY 4.0). The
typefaces are Instrument Serif, Newsreader and Martian Mono, all under the SIL Open Font License (`docs/assets/fonts2/OFL.txt`).

## Install and use

Version 1.0.0 is the first stable release. To run the saved models on NOAA's live feed:

```bash
git clone --branch 1.0.0 https://github.com/PriyankaCreates/icarus.git
cd icarus
pip install .
```

```python
from sepcast import live

# NOAA SWPC's real-time GOES feeds (last 7 days, no key needed)
p5 = live.parse_protons(live.fetch_json(live.PROTON_URL))
x5 = live.parse_xrays(live.fetch_json(live.XRAY_URL))
now = live.latest_features(p5, x5).iloc[[-1]]

for h in (6, 12, 24):
    m = live.PortableModel(f"models/sepcast_{h}h.json")
    print(f"{h} h: {m.predict(now)[0]:.1%} chance of a storm starting (warning level {m.threshold:.1%})")
```

`python scripts/update_dashboard.py` does the same and writes the files the live page reads into `docs/data/`.
The forecasts are research forecasts. NOAA's Space Weather Prediction Center issues the official alerts.

## Reproduce

```bash
pip install -r requirements.txt
make data         # ~800 MB: CLEAR proton fluxes + NOAA X-ray archive
make dataset      # hourly table, ~30 s
make experiments  # 2012-2025 and 2012-2020 tests, shuffled-split check: ~30 min on 4 cores
make cycles       # each solar cycle held out in turn: ~6 min
make figures
make paper        # paper figures and paper/research_note.pdf (needs pandoc and pdflatex)
make models       # models/ for the live page
pytest -q
```

## Layout

```
src/sepcast/     data loading, features, labels, models, metrics, live feed
scripts/         download, build, experiments, figures, final models, dashboard update
results/         every table (CSV + Markdown) and key_numbers.json
figures/         plots used here
docs/            the live page (GitHub Pages)
notebooks/       Colab demo
paper/           research note (Markdown source, PDF and its figures)
```

## Cite

If you use Icarus, please cite it with the DOI [10.5281/zenodo.25863229](https://doi.org/10.5281/zenodo.25863229),
which covers every version and always points to the latest. Version 1.0.0 on its own is
[10.5281/zenodo.25863230](https://doi.org/10.5281/zenodo.25863230). The details are in [CITATION.cff](CITATION.cff), and
GitHub's "Cite this repository" button gives the same in APA and BibTeX. Changes between versions are in [CHANGELOG.md](CHANGELOG.md).

## Data credit

CLEAR SEP Benchmark Dataset v2.0, K. Whitman et al., CLEAR Space Weather Center of Excellence and NASA JSC SRAG, hosted
by NASA CCMC. GOES data from NOAA NCEI and NOAA SWPC.

MIT license.
