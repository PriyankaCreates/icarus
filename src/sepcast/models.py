"""Forecast models: simple rules, logistic regression and gradient boosting."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

PROTON_FEATURES = ["p10_last", "p10_d30m", "p30_last", "p30_d30m", "p100_last", "p100_d30m",
                   "p10_now", "p10_max6", "p10_d3", "p10_d12", "p30_now", "p30_max6", "p30_d3",
                   "p30_d12", "p100_now", "p100_max6", "p100_d3", "p100_d12", "p10_min24",
                   "p10_enh", "p10_max72", "hard_30_10", "hard_100_10"]
XRAY_FEATURES = ["xl_last", "xl_d30m", "xl_max30m", "xl_now", "xl_max3", "xl_max6", "xl_max12", "xl_max24", "xl_max72",
                 "xs_xl_ratio6", "xl_fluence6", "xl_fluence24", "hrs_since_m1",
                 "n_m1_hours72", "xl_bg72"]
ALL_FEATURES = PROTON_FEATURES + XRAY_FEATURES


# ---------- rule baselines (no fitting beyond picking one threshold) ----------
def flare_rule(df: pd.DataFrame, horizon: int, log_flux: float) -> np.ndarray:
    """Warn if a flare at least this bright happened in the last `horizon` hours
    (the logic behind NOAA's flare-based proton alerts)."""
    col = {6: "xl_max6", 12: "xl_max12", 24: "xl_max24"}[horizon]
    return (df[col] >= log_flux).fillna(False).values


def rising_flux_rule(df: pd.DataFrame, log_pfu: float) -> np.ndarray:
    """Warn if >10 MeV protons are already above a level and still rising."""
    return ((df["p10_now"] >= log_pfu) & (df["p10_d3"] > 0)).fillna(False).values


def combined_rule(df, horizon, log_flux, log_pfu) -> np.ndarray:
    return flare_rule(df, horizon, log_flux) | rising_flux_rule(df, log_pfu)


# ---------- fitted models ----------
def logistic() -> object:
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                         LogisticRegression(C=0.1, max_iter=2000, class_weight="balanced"))


def gbm(seed: int = 0):
    import lightgbm as lgb
    return lgb.LGBMClassifier(n_estimators=500, learning_rate=0.03, num_leaves=15,
                              min_child_samples=200, subsample=0.8, subsample_freq=1,
                              colsample_bytree=0.8, reg_lambda=5.0, scale_pos_weight=5.0,
                              random_state=seed, verbose=-1, n_jobs=4)


class Calibrated:
    """A fitted classifier plus an isotonic map from its scores to probabilities,
    learned on out-of-fold (never in-sample) predictions."""

    def __init__(self, model, iso: IsotonicRegression, features: list[str]):
        self.model, self.iso, self.features = model, iso, features

    def raw(self, df: pd.DataFrame) -> np.ndarray:
        return self.model.predict_proba(df[self.features])[:, 1]

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        return self.iso.predict(self.raw(df))


def fit_isotonic(raw: np.ndarray, y: np.ndarray) -> IsotonicRegression:
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
    iso.fit(raw, y)
    return iso
