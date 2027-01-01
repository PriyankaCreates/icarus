# Changelog

## 1.0.0 (2027-01-01)

The first stable version of Icarus. The forecast model, its scores and the live page below are what this version
refers to, including the model name `Icarus/v1` in the SEP Scoreboard files.

### Forecasts

- Chance that a solar proton storm (protons above 10 MeV crossing 10 pfu at geostationary orbit) starts in the next 6,
  12 or 24 hours, from NOAA's public GOES proton and X-ray data.
- Gradient-boosted model with isotonic calibration, fitted on 1986 to March 2020. The saved models in `models/` are
  plain JSON and need only `lightgbm` and `numpy` to run.
- A daily job reads NOAA SWPC's real-time feeds and updates the live page and `docs/data/`.

### Scores, on NASA CCMC's CLEAR SEP Benchmark event list (263 storms, 1986 to 2025)

- Each solar cycle held out in turn: 189 of 263 storms warned 6 hours ahead, with 9.3 false warnings a year, against
  144 storms and 13.0 false warnings for a rule on rising proton flux.
- Trained on 1986 to 2011 and tested on 2012 to 2025: 60 of 77 storms warned with 5.3 false warnings a year, against
  44 and 12.0.
- Calibration check: the probabilities beat climatology on the forward test (Brier skill score 0.15 at 6 hours) but
  run about a third too high when a whole solar cycle is held out.
- Storm strength, as research only: with X-rays, 3 hours after onset, a Brier skill score of 0.45 for whether a storm
  reaches 1,000 pfu, against 0.28 for the size of the recent flare alone. Not part of the live forecast.
- A shuffled split of hours roughly doubles the skill scores against a split blocked in time.

### Live page

- https://priyankacreates.github.io/icarus/ with today's forecast, the live track record, a calendar of every day
  since 2012, NOAA's official alerts and a page on what proton storms do.

### SEP Scoreboard

- Each daily forecast is also saved in the JSON format of NASA CCMC's SEP Scoreboard under `scoreboard/forecasts/`.

### Research note

- `paper/research_note.pdf` sets out the data, method and every result above.
