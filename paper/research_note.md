---
title: "Forecasting the Onset of Solar Proton Storms from Public GOES Data, Scored on Every Storm in the CLEAR Benchmark"
author: '`Priyanka Banik\thanks{Code, data pipeline and live forecast: \url{https://github.com/PriyankaCreates/icarus}}\\[2pt] \normalsize Birla Institute of Technology and Science, Pilani`{=latex}'
author-meta: "Priyanka Banik"
date: "1 January 2027"
abstract: |
  I forecast whether a solar proton storm (>10 MeV protons above 10 pfu at geostationary orbit) will start within the next 6, 12 or 24 hours, using only public GOES proton and X-ray data, and score the forecasts on all 263 storms in the operational event list of NASA CCMC's CLEAR SEP Benchmark Dataset (1986--2025). A calibrated gradient-boosted model is compared with simple threshold rules under two tests. When each of the four solar cycles is held out in turn, the 6-hour model warns 189 of 263 storms (72\%) with 9.3 false alarms a year, against 144 storms and 13.0 false alarms for a rule on rising proton flux. Trained strictly on 1986--2011 and tested on 2012--2025, it warns 60 of 77 storms with 5.3 false alarms a year, against 44 and 12.0. At 24 hours the model has no real advantage over the rule. On the same model and data, a shuffled split of hours roughly doubles the true skill statistic (0.62 against 0.30 for a split blocked in time), which matters because several published models are scored that way. Warnings come a median of about two hours before onset. After isotonic calibration the probabilities match the observed onset rate on the forward test, with a Brier skill score of 0.15 at 6 hours, but they run about a third too high when a whole solar cycle is held out. For how strong a storm gets, a logistic model with X-ray features, three hours after onset, has a Brier skill score of 0.45 for whether the peak reaches 1,000 pfu, against 0.28 for the size of the recent flare alone. With protons alone it does no better than the peak so far. The model runs daily on NOAA's real-time feed.
documentclass: article
fontsize: 11pt
geometry: margin=1in
fontfamily: lmodern
numbersections: true
colorlinks: true
linkcolor: black
urlcolor: black
citecolor: black
header-includes:
  - \makeatletter\def\fps@figure{!htbp}\makeatother
  - \usepackage{flafter}
  - \usepackage[font=small,labelfont=bf]{caption}
  - \setlength{\LTcapwidth}{\textwidth}
---
# Question

When the Sun releases a burst of high-energy protons, satellites suffer single-event upsets, astronauts receive extra dose and polar flights are rerouted. NOAA declares a solar radiation storm once the integral flux of protons above 10 MeV at geostationary orbit passes 10 particle flux units (pfu, protons cm$^{-2}$ s$^{-1}$ sr$^{-1}$). Forecasters would like to say, hours ahead, either that a storm is coming or that none is (an "all clear").

A recent review of machine learning for this problem (Kasapis et al., 2026) finds that most models are proofs of concept, that their false alarm ratios sit between roughly 25 and 45\%, and that differences in event lists, forecast windows and train--test splits make them hard to compare. Whitman et al. (2022) give a broader review of SEP models, empirical and physics-based. This note asks a narrow question that can be answered with public data alone: how well can storm onset be forecast from the GOES particle and X-ray record, scored on a public event list, with a test that cannot see the future?

# Data

**Events.** The CLEAR SEP Benchmark Dataset v2.0 (Whitman, 2026), produced by the CLEAR Space Weather Center of Excellence (Zhao, 2023) and NASA JSC and hosted by NASA CCMC, provides an operational SEP event list built from NOAA's integral GOES fluxes. I use the >10 MeV, 10 pfu definition: 263 storms from February 1986 to August 2025. Onsets are the list's start times.

**Protons.** The same dataset provides 5-minute GOES integral proton fluxes (>10, >30 and >100 MeV) for each primary spacecraft from GOES-6 to the real-time GOES-R feed, which I join into one series.

**X-rays.** NOAA NCEI's archive of GOES soft X-ray flux (0.1--0.8 nm), 1986 to 4 March 2020. Fluxes from GOES-15 and earlier are divided by NOAA's scaling factors (0.7 for the long channel and 0.85 for the short) to match the "true flux" that GOES-16 onward and the real-time feed report. The archive used here stops in March 2020, so the two main tests use protons only and the X-ray model is a secondary check.

NOAA stamps 5-minute averages at the start of the interval; every series is re-stamped at the end, so a value is used only once it could have been known.

# Method

**Target.** For every hour $t$ with no storm in progress, the target for horizon $H \in \{6, 12, 24\}$ hours is whether a storm starts in $(t, t+H]$. Hours during a storm are neither forecast nor scored: once protons are above 10 pfu, saying so is not a forecast.

**Features.** Thirty-eight features from data at or before $t$, looking back at most 72 hours so that NOAA's 7-day real-time feed can supply them: the >10, >30 and >100 MeV levels in $\log_{10}$, their rises over 30 minutes, 3 hours and 12 hours, the enhancement of the >10 MeV flux over the day's background, a spectral hardness ratio $\log_{10}(F_{>100}/F_{>10})$; and, where X-rays are used, the X-ray level, its peak over 3 to 72 hours, the ratio of the short to the long channel as a temperature proxy, 24-hour fluence, hours since the last M-class flare and the number of hours with M-class flux. A unit test checks that changing any data after $t$ leaves the features at $t$ unchanged.

**Models.** (i) Climatology: the training-period base rate. (ii) A rising-flux rule: warn when the 3-hour rise in $\log_{10} F_{>10}$ exceeds a threshold. (iii) Where X-rays are used, a big-flare rule (warn when the 3-day X-ray peak exceeds a class) and the union of the two rules. (iv) Logistic regression on standardised features. (v) LightGBM (Ke et al., 2017). The gradient-boosted probabilities are calibrated with isotonic regression (Zadrozny and Elkan, 2002) fitted to out-of-fold predictions from 2-year blocks of the training period, with a 3-day gap on each side of a block. Every threshold, for the rules and for the models, is the one that maximises the Heidke skill score on those out-of-fold predictions. HSS is preferred to the true skill statistic because, with a base rate below 1\%, TSS hardly penalises false alarms (Bloomfield et al., 2012). Nothing about the test years is used to choose anything.

**Scoring.** Hourly scores (TSS, HSS, Brier skill score against climatology) are reported, but the numbers a forecaster acts on are about storms and warnings. A storm is *warned* if any hour in the $H$ hours before its onset was warned. Consecutive warned hours, with gaps of up to 3 hours bridged, form one *warning*, and a warning is *false* if no storm starts within $H$ hours of it. I report storms warned, with 95\% Wilson intervals (Wilson, 1927), and false warnings per year.

**Tests.** (1) Each solar cycle held out in turn: for cycles 22 to 25, train on the other three (with a 3-day gap at each edge) and test on the held-out cycle, so every one of the 263 storms is a test storm once. Training on later cycles to forecast an earlier one is not a real-time forecast, hence (2) strictly past to future: train on 1986--2011 and test on 2012--2025 (77 storms). (3) A secondary test with X-rays: train on 1986--2011, test on 2012 to March 2020 (36 storms).

# Results

## Every storm, each cycle held out

| Horizon | Model | Storms warned | False warnings per year |
|:-------|:----------------------|-----------------------------:|---------------------:|
| 6 h | Gradient boosting | 189 of 263 (72\%, 66--77) | 9.3 |
| 6 h | Rising-flux rule | 144 of 263 (55\%, 49--61) | 13.0 |
| 6 h | Logistic regression | 115 of 263 (44\%, 38--50) | 7.4 |
| 12 h | Gradient boosting | 203 of 263 (77\%, 72--82) | 13.5 |
| 12 h | Rising-flux rule | 177 of 263 (67\%, 61--73) | 20.8 |
| 24 h | Gradient boosting | 217 of 263 (83\%, 77--87) | 32.6 |
| 24 h | Rising-flux rule | 205 of 263 (78\%, 73--83) | 30.8 |

: Each solar cycle held out in turn, protons only. Percentages are shares of storms warned with 95\% Wilson intervals.

At 6 hours the model warns 45 more storms than the rule with about 30\% fewer false warnings, and at 12 hours 26 more with 35\% fewer. At 24 hours it warns 12 more storms but raises slightly more false warnings, so there is no real advantage. Cycle 22 (1986--1996) is the hardest for every method (Figure 1): the 6-hour model raises 19.2 false warnings a year there, against 4.5 to 6.7 in cycles 23 to 25.

![Each solar cycle held out in turn, 6-hour warnings. Left: share of storms warned beforehand. Right: false warnings per year. Bars from left to right: rising-flux rule, logistic regression, gradient boosting. Logistic regression raised no false warnings in cycle 25 but warned only 4 of 41 storms.](figures/cycles_6h.pdf){width=100%}

## Strictly past to future

| Horizon | Model | Storms warned | False warnings per year | Median lead (h) |
|:------|:---------------------|---------------------------:|----------------:|-------------:|
| 6 h | Gradient boosting | 60 of 77 (78\%, 67--86) | 5.3 | 1.9 |
| 6 h | Rising-flux rule | 44 of 77 (57\%, 46--68) | 12.0 | 2.1 |
| 6 h | Logistic regression | 25 of 77 (32\%, 23--44) | 1.6 | 0.9 |
| 12 h | Gradient boosting | 64 of 77 (83\%, 73--90) | 6.3 | 2.0 |
| 12 h | Rising-flux rule | 54 of 77 (70\%, 59--79) | 16.1 | 3.0 |
| 24 h | Gradient boosting | 67 of 77 (87\%, 78--93) | 11.6 | 5.5 |
| 24 h | Rising-flux rule | 64 of 77 (83\%, 73--90) | 24.0 | 6.6 |

: Trained on 1986--2011, tested on 2012--2025, protons only. The median lead is the time from the first warned hour to onset, over warned storms.

Tested strictly forward in time, the 6-hour model warns 16 more storms than the rule with fewer than half its false warnings (Figure 2). Its hourly probabilities carry skill over climatology, with Brier skill scores of 0.15, 0.11 and 0.07 at 6, 12 and 24 hours. Warnings come late: the median warning is about two hours before onset at 6 and 12 hours. Many storms begin within an hour or two of their flare, and without the flare's position on the Sun the model can rarely warn earlier.

![Storms warned against false warnings per year, trained on 1986--2011 and tested on 2012--2025 (77 storms, protons only). Left: 6-hour warnings. Right: 24-hour warnings. Up and to the left is better.](figures/tradeoff.pdf){width=100%}

Figure 3 shows 1--15 September 2017 for the model with X-ray features (Section 4.3), trained on 1986--2011, so these weeks are outside its training data. Its 24-hour probability rose before the onsets of 5 and 10 September, while the onset of 6 September came during the storm that began on the 5th, when no forecast is issued.

![September 2017. Top: >10 MeV proton flux, with the 10 pfu storm level dashed. Bottom: the model's 24-hour probability that a storm starts. Vertical lines mark storm onsets in the CLEAR list; gaps in the probability are hours with a storm in progress.](figures/sept_2017.pdf){width=100%}

## Adding X-rays

With X-ray features, trained on 1986--2011 and tested on 2012 to March 2020 (36 storms), the 6-hour model warns 27 of 36 storms (75\%, 59--86) with 2.4 false warnings a year, against 22 storms and 9.1 false warnings for the best rule (a big flare or rising protons). On the same years the protons-only model warns 29 storms with 3.7 false warnings a year, so X-rays mainly remove false warnings. The 24-hour probabilities are close to calibrated on these test years (Figure 4). The features the model relies on most are the largest flare of the last 3 days, the current >10 MeV level and its 3-day peak, the number of hours with M-class flux and the X-ray background.

![Calibration of the 24-hour probabilities on 2012 to March 2020. Points are the mean forecast and the observed frequency of storm onset in bins of forecast probability; numbers give the forecast hours in the upper bins. The dashed line is perfect calibration.](figures/reliability_24h.pdf){width=42%}

## Are the probabilities calibrated?

A probability is only useful if it means what it says: of the hours given a 20\% chance, about one in five should be followed by an onset. I checked this on both forward tests with the Brier score (Brier, 1950) and its split into a reliability term and a resolution term (Murphy, 1973). The isotonic map is compared with no calibration at all and with Platt scaling (Platt, 1999), a logistic curve on the log-odds of the model's score. Both maps are fitted on the same out-of-fold predictions from the training years, and the test years are not used. Intervals for the skill scores come from resampling whole 27-day blocks (one solar rotation), because neighbouring hours are not independent.

| Test | Horizon | Raw score | Isotonic | Platt | Best rule (0/1) |
|:---------------------|:------|------:|------:|------:|------:|
| Protons only, 2012--2025 | 6 h | $-0.15$ | 0.15 | 0.16 | $-1.15$ |
| Protons only, 2012--2025 | 12 h | $-0.21$ | 0.11 | 0.12 | $-0.75$ |
| Protons only, 2012--2025 | 24 h | $-0.32$ | 0.07 | 0.08 | $-0.58$ |
| With X-rays, 2012--2020 | 6 h | 0.05 | 0.18 | 0.18 | $-1.10$ |
| With X-rays, 2012--2020 | 12 h | $-0.03$ | 0.14 | 0.14 | $-0.70$ |
| With X-rays, 2012--2020 | 24 h | $-0.17$ | 0.10 | 0.10 | $-0.51$ |

: Brier skill score against climatology (the training-period base rate) on the two forward tests, trained on 1986--2011. Above zero is better than climatology.

The model's raw scores are far too high. On 2012--2025 their mean at 6 hours is 1.0\%, against an observed onset rate of 0.36\%, because storm hours carry extra weight in training, and uncalibrated they are worse than climatology at almost every horizon. After the isotonic map the mean forecast is close to the observed rate (0.39\% against 0.36\% at 6 hours, 1.42\% against 1.42\% at 24 hours). The skill against climatology is then 0.15 (95\% interval 0.10--0.21) at 6 hours, 0.11 (0.06--0.16) at 12 hours and 0.07 (0.03--0.12) at 24 hours, and with X-rays on 2012--2020 it is 0.18, 0.14 and 0.10. Nearly all of the gain is in the reliability term. The ordering of hours barely changes, so the area under the ROC curve stays at 0.86 at 6 hours with protons only and 0.96 with X-rays.

Platt scaling does slightly better on the protons-only test, by 0.006 to 0.011 in skill measured against the isotonic forecast, but every one of those intervals includes zero, and with X-rays the two are level. So the live forecast keeps isotonic regression. The rules give a yes or a no, not a probability. Read as probabilities of 0 and 1, their Brier scores are much worse than climatology, which says more about a yes-or-no forecast than about the rule.

Figure 5 shows where the probabilities miss. At 6 hours the middle of the range is too high: hours given 10--20\% were followed by an onset 8\% of the time, and hours given 20--35\%, 17\% of the time. At 24 hours the lowest bin is too low, with an onset after 0.75\% of the hours given under 0.5\%. On the held-out cycles, where each cycle is forecast by models trained on the others, the probabilities keep their skill (0.12 at 6 hours, 0.08 at 24 hours) but run high on average: 0.59\% against an observed 0.42\% at 6 hours, and 2.1\% against 1.6\% at 24 hours. The storm rate differs from cycle to cycle, and the map carries over the rate of the cycles it was fitted on.

![Reliability of the hourly probabilities on log axes. (a) 6 hours and (b) 24 hours on 2012--2025, protons only: the model's raw score, after isotonic regression and after Platt scaling. (c) Isotonic probabilities when each of cycles 22 to 24 is held out. Points are the mean forecast and the observed frequency of onset in bins of forecast probability with at least 30 hours; bars are 95\% Wilson intervals. The dashed line is perfect calibration.](figures/calibration.pdf){width=100%}

## How strong will a storm get?

Knowing that a storm is coming is half of what an operator needs. The other half is how strong it will be, because NOAA's S1 storm at 10 pfu and an S3 storm at 1,000 pfu call for different actions. Of the 263 storms, 114 reach 100 pfu (S2) and 43 reach 1,000 pfu (S3). The median peak comes 7 hours after onset, so even a forecast made after onset is useful.

For every storm I forecast three things from GOES data alone: whether the >10 MeV peak reaches 100 pfu, whether it reaches 1,000 pfu, and the peak itself. Each is forecast at three times: the last full hour before onset, and 1 and 3 hours after onset. Each solar cycle is held out in turn, as in Section 4.1. With protons only this covers all 263 storms; with X-rays it covers the 222 storms of cycles 22 to 24 that have X-ray data. There are far fewer storms than hours, so the models are small: logistic regression on standardised features with a ridge penalty, and a shallow gradient-boosted model. Two simple forecasts set the bar. *Peak so far* is a logistic curve on the highest >10 MeV level of the last 6 hours. *Big flare* is a logistic curve on the largest X-ray flare of the last 24 hours, the old rule of thumb that bigger flares bring bigger storms (Kahler, 1982). Intervals come from resampling storms.

| Forecast time | Target | Peak so far | Big flare | Model, protons only | Model, X-rays |
|:--------------|:-------|------:|------:|------:|------:|
| Before onset | S2 (100 pfu) | $-0.02$ | 0.12 | 0.09 | 0.19 |
| Before onset | S3 (1,000 pfu) | 0.03 | 0.10 | 0.08 | 0.14 |
| Onset + 1 h | S2 (100 pfu) | 0.23 | 0.23 | 0.23 | 0.35 |
| Onset + 1 h | S3 (1,000 pfu) | 0.13 | 0.26 | 0.12 | 0.27 |
| Onset + 3 h | S2 (100 pfu) | 0.44 | 0.25 | 0.42 | 0.49 |
| Onset + 3 h | S3 (1,000 pfu) | 0.27 | 0.28 | 0.30 | 0.45 |

: Brier skill score against climatology for whether a storm's peak reaches S2 or S3, each solar cycle held out. The models are logistic regression. The simple forecasts and the X-ray model are scored on the 222 storms with X-ray data; the protons-only model on all 263.

With X-rays, the model beats both simple forecasts at every time (Figure 6), but the margin is only clear in two places. One hour after onset, for S2, its skill is 0.15 higher than the better simple forecast (95\% interval 0.05--0.25). Three hours after onset, for S3, it is 0.23 higher (0.10--0.37), with an area under the ROC curve of 0.90. Before onset the model's advantage over the flare size alone, 0.04 to 0.07, is within the noise. With protons only, the model does no better than the peak so far once the storm has begun. The gradient-boosted model is worse than logistic regression in almost every case, which is what one expects from a few hundred examples.

The peak itself is harder. Three hours after onset, ridge regression with X-rays misses the peak by 0.38 decades on average, a factor of about 2.4, and gets 75\% of storms within a factor of 3. Multiplying the peak so far by the training storms' typical growth does almost as well (0.41 decades). Before onset the error is 0.61 decades, against 0.71 for always forecasting the typical peak. The largest storms are forecast too low: of the 9 above 10,000 pfu, the forecast made 3 hours after onset was below 5,000 pfu for 7.

![Storm strength with each solar cycle held out. (a) Brier skill score for a peak of at least 100 pfu and (b) at least 1,000 pfu, by forecast time, for the logistic model with and without X-rays and for the two simple forecasts; bars are 95\% intervals from resampling storms. (c) Forecast against actual peak 3 hours after onset, ridge regression with X-rays, for the 222 storms of cycles 22 to 24. The dashed line is a perfect forecast.](figures/strength.pdf){width=100%}

## Shuffled splits inflate skill

Several published SEP models are evaluated with random $k$-fold splits of hours or samples. Adjacent hours are nearly identical, so a random split places near-copies of each test hour in the training set. With the same model, features and data (1986 to March 2020, with X-rays, 24-hour horizon), only the split differs:

| Split | TSS | HSS | ROC AUC |
|:--|--:|--:|--:|
| Random 5-fold over hours | 0.62 | 0.58 | 0.99 |
| Blocked by 2-year chunks, 3-day gap | 0.30 | 0.29 | 0.89 |

: Out-of-fold scores of the 24-hour model under two splits of the same data.

The shuffled split roughly doubles TSS and HSS (Figure 7). Published scores obtained this way are not comparable with scores from a test that is blocked in time.

![Out-of-fold TSS and HSS of the same 24-hour model under a random 5-fold split of hours and under 2-year blocks with a 3-day gap.](figures/split_leakage.pdf){width=50%}

# Comparison with published models

Kasapis et al. (2026, Table 5) collect the probability of detection (POD, share of storms warned) and false alarm ratio (FAR, share of warnings that were false) reported for published models. These use different event sets, windows and splits, so the comparison is context, not a head-to-head result.

| Model | POD | FAR | Notes |
|:-------------------------------|-------:|-------:|:----------------------------------------|
| This note, 6 h, protons | 0.72 | 0.66 | each cycle held out, 263 storms |
| This note, 6 h, protons | 0.78 | 0.54 | 1986--2011 / 2012--2025, 77 storms |
| This note, 6 h, with X-rays | 0.75 | 0.43 | 1986--2011 / 2012--2020, 36 storms |
| UMASEP (Núñez, 2011) | 0.81 | 0.34 | operational, real time |
| ESPERTA (Laurenza et al., 2009) | 0.88 | 0.32 | |
| MS-SEP | 0.85 | 0.31 | 5 h window |
| AA | 0.76 | 0.34 | 24 h window |
| SEPNET | 0.64 | 0.23 | |

: Event-level scores of this note's 6-hour model and published scores collected by Kasapis et al. (2026).

The model warns storms at a rate close to the published models but with more false alarms than the best operational systems, which use the flare's location on the Sun and radio burst data that are not used here.

# Live forecast

The models, retrained on all hours with X-ray data (1986 to March 2020), are stored as plain JSON (LightGBM's text format and the isotonic map). A scheduled job runs daily on NOAA SWPC's real-time 7-day GOES proton and X-ray feeds and publishes the 6, 12 and 24-hour probabilities, with a 7-day history, at \url{https://priyankacreates.github.io/icarus/}.

# Limits

- **No flare location.** Storms come mostly from flares on the Sun's western hemisphere, which are magnetically connected to Earth. A flare list with locations is likely the largest improvement available.
- **No coronal mass ejection, radio burst or electron data.**
- **Late warnings.** The median warning is about two hours before onset at 6 and 12 hours.
- **X-rays stop in March 2020** in the archive used here, so the X-ray result rests on 36 test storms.
- **The cycle hold-out trains on the future** for cycles 22 to 24. The strictly forward test, on 77 storms, does not.
- **No skill at 24 hours** over the rising-flux rule in the larger test.
- **Storm strength rests on few storms**: 222 with X-rays and 43 at S3, and the largest storms are forecast too low. The strength forecasts are not yet part of the live forecast.
- **Probabilities drift with the storm rate.** When a whole cycle is held out they run about a third too high, so the calibration map needs refitting as cycle 25 data come in.

# References

Bloomfield, D. S., Higgins, P. A., McAteer, R. T. J. and Gallagher, P. T. (2012). Toward reliable benchmarking of solar flare forecasting methods. *The Astrophysical Journal Letters*, 747(2), L41.

Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review*, 78(1), 1--3.

Kahler, S. W. (1982). The role of the big flare syndrome in correlations of solar energetic proton fluxes and associated microwave burst parameters. *Journal of Geophysical Research*, 87(A5), 3439--3448.

Kasapis, S., Hosseinzadeh, P., Whitman, K., Egeland, R., et al. (2026). Review of machine learning models for solar energetic particle prediction. arXiv:2606.19539.

Ke, G., Meng, Q., Finley, T., Wang, T., Chen, W., Ma, W., Ye, Q. and Liu, T.-Y. (2017). LightGBM: a highly efficient gradient boosting decision tree. In *Advances in Neural Information Processing Systems 30*.

Laurenza, M., Cliver, E. W., Hewitt, J., Storini, M., Ling, A. G., Balch, C. C. and Kaiser, M. L. (2009). A technique for short-term warning of solar energetic particle events based on flare location, flare size, and evidence of particle escape. *Space Weather*, 7. doi:10.1029/2007SW000379.

Murphy, A. H. (1973). A new vector partition of the probability score. *Journal of Applied Meteorology*, 12(4), 595--600.

Núñez, M. (2011). Predicting solar energetic proton events (E > 10 MeV). *Space Weather*, 9. doi:10.1029/2010SW000640.

Platt, J. C. (1999). Probabilistic outputs for support vector machines and comparisons to regularized likelihood methods. In *Advances in Large Margin Classifiers*, MIT Press, 61--74.

Whitman, K. (2026). Documentation for the CLEAR SEP Benchmark Dataset, version 2.0. NASA Community Coordinated Modeling Center. \url{https://ccmc.gsfc.nasa.gov/swxcoe/clear/benchmark.php}.

Whitman, K., Egeland, R., Richardson, I. G., et al. (2022). Review of solar energetic particle models. *Advances in Space Research*. doi:10.1016/j.asr.2022.08.006.

Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. *Journal of the American Statistical Association*, 22(158), 209--212.

Zadrozny, B. and Elkan, C. (2002). Transforming classifier scores into accurate multiclass probability estimates. In *Proceedings of the 8th ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*, 694--699.

Zhao, L. (2023). CLEAR Space Weather Center of Excellence: all-clear solar energetic particle prediction. arXiv:2310.14677.
