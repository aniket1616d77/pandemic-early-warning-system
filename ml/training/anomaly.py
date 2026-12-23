"""Isolation Forest anomaly detection for disease-activity series.

The detector works on *relative* signals (z-score vs the series' own recent
baseline, short/long growth, trend slope and cross-region ratio) so it is
comparable between large and small regions.

anomaly_score is in [0, 1] (higher = more unusual).
anomaly_type distinguishes abnormal increases (most relevant for early
warning) from abnormal decreases (trend change / possible reporting drop).
"""
from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

ANOMALY_FEATURES = ["zscore_8w", "growth_1w", "growth_4w", "trend_slope_4w", "peer_log_ratio"]
MODEL_DIR = Path(__file__).resolve().parents[1] / "saved_models"
ANOMALY_MODEL_PATH = MODEL_DIR / "anomaly_isolation_forest.joblib"


def add_peer_ratio(df: pd.DataFrame) -> pd.DataFrame:
    """Incidence relative to the median of all regions for the same disease and date.

    Captures 'unusual regional patterns': a region behaving very differently
    from its peers in the same week. Uses same-week data only.
    """
    df = df.copy()
    inc = df["incidence_per_100k"].clip(lower=0.01)
    med = inc.groupby([df["date"], df["disease"]]).transform("median")
    df["peer_log_ratio"] = np.log(inc / med.clip(lower=0.01))
    return df


def _prepare(df: pd.DataFrame) -> pd.DataFrame:
    if "peer_log_ratio" not in df.columns:
        df = add_peer_ratio(df)
    return df


def train_anomaly_model(df: pd.DataFrame, contamination: float = 0.03, random_state: int = 42,
                        save: bool = True, path: Path = ANOMALY_MODEL_PATH) -> dict:
    df = _prepare(df)
    X = df[ANOMALY_FEATURES].replace([np.inf, -np.inf], np.nan).dropna()
    scaler = StandardScaler().fit(X)
    iso = IsolationForest(
        n_estimators=300, contamination=contamination, random_state=random_state, n_jobs=-1
    ).fit(scaler.transform(X))
    raw = -iso.score_samples(scaler.transform(X))  # higher = more anomalous
    bundle = {
        "scaler": scaler,
        "model": iso,
        "features": ANOMALY_FEATURES,
        "score_min": float(raw.min()),
        "score_max": float(raw.max()),
        "contamination": contamination,
        "n_train": int(len(X)),
    }
    if save:
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(bundle, path)
    return bundle


def load_anomaly_model(path: Path = ANOMALY_MODEL_PATH) -> dict:
    return joblib.load(path)


def detect(df: pd.DataFrame, bundle: dict | None = None) -> pd.DataFrame:
    """Score every usable row. Returns a copy with anomaly_score/is_anomaly/anomaly_type."""
    bundle = bundle or load_anomaly_model()
    df = _prepare(df).copy()
    feats = bundle["features"]
    X = df[feats].replace([np.inf, -np.inf], np.nan)
    ok = X.notna().all(axis=1)

    df["anomaly_score"] = np.nan
    df["is_anomaly"] = False
    df["anomaly_type"] = None
    if ok.any():
        Xs = bundle["scaler"].transform(X[ok])
        raw = -bundle["model"].score_samples(Xs)
        span = max(bundle["score_max"] - bundle["score_min"], 1e-9)
        score = np.clip((raw - bundle["score_min"]) / span, 0, 1)
        flag = bundle["model"].predict(Xs) == -1
        df.loc[ok, "anomaly_score"] = score
        df.loc[ok, "is_anomaly"] = flag
        up = (df.loc[ok, "zscore_8w"] > 0) & (df.loc[ok, "growth_4w"] > 0)
        types = np.where(up, "ABNORMAL_INCREASE", "ABNORMAL_DECREASE")
        df.loc[ok, "anomaly_type"] = np.where(flag, types, None)
    return df
