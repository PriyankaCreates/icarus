# SEP Scoreboard files

Each daily run saves its forecast here in the JSON format of NASA CCMC's
[SEP Scoreboard](https://ccmc.gsfc.nasa.gov/scoreboards/sep/), one file per run under `forecasts/<year>/`,
named `<model>.<prediction window start>.<issue time>.json` as CCMC's helper script does.

Each file holds three forecasts, for the next 6, 12 and 24 hours: the probability that protons above 10 MeV
cross 10 pfu at Earth, and an all clear (false when the warning threshold is crossed or a storm is under way).
The code is in `src/sepcast/scoreboard.py`.

`scripts/upload_scoreboard.py` sends new files to CCMC by anonymous FTP once the repository variables
`SEPSB_FTP_HOST` (and, if needed, `SEPSB_FTP_DIR`) are set. Until then nothing is sent. Files already sent are
listed in `uploaded.txt`.
