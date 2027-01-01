# Calibration on the past-to-future tests (trained on 1986 to 2011)

| test | horizon | forecast | Brier | BSS vs climatology (95% interval) | BSS vs rule | ROC AUC | reliability | resolution |
|---|---|---|---|---|---|---|---|---|
| protons only, 2012-2025 | 6 h | Raw model score | 0.00418 | -0.151 (-0.384 to 0.030) | 0.465 | 0.863 | 1.13e-03 | 5.43e-04 |
| protons only, 2012-2025 | 6 h | Isotonic (used by Icarus) | 0.00307 | 0.154 (0.096 to 0.212) | 0.606 | 0.863 | 3.91e-05 | 5.92e-04 |
| protons only, 2012-2025 | 6 h | Platt scaling | 0.00306 | 0.159 (0.112 to 0.207) | 0.609 | 0.863 | 2.61e-05 | 6.00e-04 |
| protons only, 2012-2025 | 6 h | Best rule (0/1) | 0.00781 | -1.150 (-1.741 to -0.731) | 0.000 | 0.638 | 4.34e-03 | 1.62e-04 |
| protons only, 2012-2025 | 6 h | Climatology | 0.00363 | 0.000 | 0.535 | 0.500 | 8.05e-07 | 0.00e+00 |
| protons only, 2012-2025 | 12 h | Raw model score | 0.00872 | -0.212 (-0.422 to -0.047) | 0.306 | 0.793 | 2.33e-03 | 7.64e-04 |
| protons only, 2012-2025 | 12 h | Isotonic (used by Icarus) | 0.00640 | 0.110 (0.058 to 0.162) | 0.490 | 0.794 | 5.34e-05 | 8.14e-04 |
| protons only, 2012-2025 | 12 h | Platt scaling | 0.00633 | 0.120 (0.079 to 0.163) | 0.496 | 0.793 | 2.80e-05 | 8.72e-04 |
| protons only, 2012-2025 | 12 h | Best rule (0/1) | 0.01256 | -0.746 (-1.129 to -0.468) | 0.000 | 0.629 | 5.75e-03 | 3.81e-04 |
| protons only, 2012-2025 | 12 h | Climatology | 0.00719 | 0.000 | 0.427 | 0.500 | 3.06e-06 | 0.00e+00 |
| protons only, 2012-2025 | 24 h | Raw model score | 0.01845 | -0.317 (-0.538 to -0.150) | 0.164 | 0.733 | 5.55e-03 | 1.07e-03 |
| protons only, 2012-2025 | 24 h | Isotonic (used by Icarus) | 0.01299 | 0.072 (0.025 to 0.123) | 0.411 | 0.737 | 1.49e-04 | 1.12e-03 |
| protons only, 2012-2025 | 24 h | Platt scaling | 0.01285 | 0.083 (0.044 to 0.124) | 0.418 | 0.733 | 7.18e-05 | 1.20e-03 |
| protons only, 2012-2025 | 24 h | Best rule (0/1) | 0.02205 | -0.575 (-0.877 to -0.358) | 0.000 | 0.613 | 8.75e-03 | 6.94e-04 |
| protons only, 2012-2025 | 24 h | Climatology | 0.01401 | 0.000 | 0.365 | 0.500 | 1.12e-05 | 0.00e+00 |
| with X-rays, 2012-2020 | 6 h | Raw model score | 0.00269 | 0.046 (-0.210 to 0.226) | 0.545 | 0.960 | 3.98e-04 | 5.18e-04 |
| with X-rays, 2012-2020 | 6 h | Isotonic (used by Icarus) | 0.00231 | 0.181 (0.106 to 0.244) | 0.609 | 0.959 | 2.22e-05 | 5.23e-04 |
| with X-rays, 2012-2020 | 6 h | Platt scaling | 0.00230 | 0.183 (0.112 to 0.241) | 0.610 | 0.960 | 2.18e-05 | 5.34e-04 |
| with X-rays, 2012-2020 | 6 h | Best rule (0/1) | 0.00590 | -1.095 (-2.055 to -0.466) | 0.000 | 0.650 | 3.24e-03 | 1.49e-04 |
| with X-rays, 2012-2020 | 6 h | Climatology | 0.00282 | 0.000 | 0.523 | 0.500 | 2.96e-06 | 0.00e+00 |
| with X-rays, 2012-2020 | 12 h | Raw model score | 0.00576 | -0.031 (-0.276 to 0.128) | 0.392 | 0.922 | 1.00e-03 | 7.86e-04 |
| with X-rays, 2012-2020 | 12 h | Isotonic (used by Icarus) | 0.00479 | 0.142 (0.076 to 0.199) | 0.494 | 0.922 | 3.78e-05 | 8.05e-04 |
| with X-rays, 2012-2020 | 12 h | Platt scaling | 0.00479 | 0.143 (0.081 to 0.195) | 0.495 | 0.922 | 3.98e-05 | 7.97e-04 |
| with X-rays, 2012-2020 | 12 h | Best rule (0/1) | 0.00947 | -0.696 (-1.244 to -0.294) | 0.000 | 0.642 | 4.25e-03 | 3.56e-04 |
| with X-rays, 2012-2020 | 12 h | Climatology | 0.00558 | 0.000 | 0.410 | 0.500 | 1.15e-05 | 0.00e+00 |
| with X-rays, 2012-2020 | 24 h | Raw model score | 0.01283 | -0.170 (-0.461 to 0.010) | 0.224 | 0.894 | 2.87e-03 | 9.92e-04 |
| with X-rays, 2012-2020 | 24 h | Isotonic (used by Icarus) | 0.00992 | 0.096 (0.044 to 0.137) | 0.400 | 0.893 | 4.32e-05 | 1.01e-03 |
| with X-rays, 2012-2020 | 24 h | Platt scaling | 0.00993 | 0.095 (0.044 to 0.134) | 0.400 | 0.894 | 5.59e-05 | 1.02e-03 |
| with X-rays, 2012-2020 | 24 h | Best rule (0/1) | 0.01654 | -0.508 (-0.888 to -0.257) | 0.000 | 0.611 | 6.18e-03 | 5.66e-04 |
| with X-rays, 2012-2020 | 24 h | Climatology | 0.01097 | 0.000 | 0.337 | 0.500 | 4.22e-05 | 0.00e+00 |

Platt scaling against isotonic (skill of Platt with isotonic as the reference, 95% interval): protons only, 2012-2025 6 h 0.006 (-0.008 to 0.022); protons only, 2012-2025 12 h 0.011 (-0.003 to 0.027); protons only, 2012-2025 24 h 0.011 (-0.001 to 0.025); with X-rays, 2012-2020 6 h 0.002 (-0.009 to 0.012); with X-rays, 2012-2020 12 h 0.001 (-0.008 to 0.012); with X-rays, 2012-2020 24 h -0.001 (-0.004 to 0.002)

# Held-out solar cycles 22 to 24 (isotonic, each cycle forecast by the other two)

| horizon | hours | Brier | BSS vs climatology (95% interval) | ROC AUC | mean forecast | observed rate |
|---|---|---|---|---|---|---|
| 6 h | 287444 | 0.00364 | 0.122 (0.086 to 0.154) | 0.883 | 0.0059 | 0.0042 |
| 24 h | 287444 | 0.01455 | 0.083 (0.054 to 0.109) | 0.806 | 0.0214 | 0.0161 |
