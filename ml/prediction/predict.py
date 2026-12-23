"""Inference helpers for the outbreak-risk model.

risk_score (0-1) = P(MODERATE) * 0.5 + P(HIGH) * 1.0
It is an ordinal summary of the model's class probabilities, NOT a calibrated
probability of an outbreak.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from ml.preprocessing.preprocess import (
    FEATURE_COLUMNS,
    RISK_LABELS,
    build_features,
    clean,
)
from ml.training.anomaly import add_peer_ratio

MODEL_PATH = Path(__file__).resolve().parents[1] / "saved_models" / "risk_random_forest.joblib"

FRIENDLY = {
    "cases": "weekly reported cases",
    "incidence_per_100k": "incidence per 100k",
    "lag_1": "cases last week",
    "lag_2": "cases 2 weeks ago",
    "lag_4": "cases 4 weeks ago",
    "roll_mean_4": "4-week average cases",
    "roll_mean_8": "8-week average cases",
    "roll_std_8": "8-week case variability",
    "growth_1w": "1-week growth",
    "growth_4w": "4-week growth",
    "zscore_8w": "deviation from 8-week baseline",
    "trend_slope_4w": "4-week trend slope",
    "temperature_c": "temperature",
    "humidity_pct": "humidity",
    "rainfall_mm": "rainfall",
    "temp_change_4w": "4-week temperature change",
    "humidity_change_4w": "4-week humidity change",
    "log_population": "population size",
    "population_density": "population density",
    "woy_sin": "seasonal position",
    "woy_cos": "seasonal position",
}


def model_exists(path: Path = MODEL_PATH) -> bool:
    return Path(path).exists()


@lru_cache(maxsize=2)
def _load(path_str: str, mtime: float) -> dict:
    return joblib.load(path_str)


def load_bundle(path: Path = MODEL_PATH) -> dict:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Risk model not found at {path}. Train it first (train_model.bat).")
    return _load(str(path), path.stat().st_mtime)


def clear_cache() -> None:
    _load.cache_clear()


def _contributors(bundle: dict, row: pd.Series, top_k: int = 3) -> list[dict]:
    """Heuristic explanation: global importance x how unusual this value is."""
    imps = dict(zip(bundle["features"], bundle["model"].feature_importances_))
    out = []
    for f in bundle["features"]:
        if f.startswith("disease_") or f in ("woy_sin", "woy_cos"):
            continue
        z = (row[f] - bundle["feature_means"][f]) / bundle["feature_stds"][f]
        out.append((f, float(imps[f] * abs(z)), float(z), float(row[f])))
    out.sort(key=lambda t: -t[1])
    return [
        {
            "feature": f,
            "label": FRIENDLY.get(f, f),
            "value": round(val, 3),
            "direction": "above typical" if z > 0 else "below typical",
            "weight": round(w, 4),
        }
        for f, w, z, val in out[:top_k]
    ]


def predict_frame(features_df: pd.DataFrame, bundle: dict | None = None, explain: bool = True) -> pd.DataFrame:
    """Predict for every row that has a full feature vector."""
    bundle = bundle or load_bundle()
    feats = bundle["features"]
    df = features_df.copy()
    ok = df[feats].replace([np.inf, -np.inf], np.nan).notna().all(axis=1)
    out = df.loc[ok].copy()
    if out.empty:
        return out.assign(risk_label_pred=[], risk_score=[], p_low=[], p_moderate=[], p_high=[])
    proba_full = bundle["model"].predict_proba(out[feats])
    classes = list(bundle["model"].classes_)
    proba = np.zeros((len(out), 3))
    for j, c in enumerate(classes):
        proba[:, int(c)] = proba_full[:, j]
    pred = proba.argmax(axis=1)
    out["p_low"], out["p_moderate"], out["p_high"] = proba[:, 0], proba[:, 1], proba[:, 2]
    out["risk_score"] = proba[:, 1] * 0.5 + proba[:, 2]
    out["risk_class"] = pred
    out["risk_label_pred"] = [RISK_LABELS[int(p)] for p in pred]
    if explain:
        out["contributors"] = [_contributors(bundle, r) for _, r in out.iterrows()]
    return out


def score_to_label(score: float, high: float, moderate: float) -> str:
    """Configurable thresholds used by the alert system."""
    if score >= high:
        return "HIGH"
    if score >= moderate:
        return "MODERATE"
    return "LOW"


def predict_raw(raw: pd.DataFrame, latest_only: bool = True) -> pd.DataFrame:
    """clean -> features -> predict from a raw surveillance table."""
    cleaned, _ = clean(raw)
    feats = add_peer_ratio(build_features(cleaned))
    bundle = load_bundle()
    # Explanations are per-row Python loops, so only compute them for rows we return.
    preds = predict_frame(feats, bundle, explain=False)
    if latest_only and not preds.empty:
        preds = preds.sort_values("date").groupby(["region", "disease"], as_index=False).tail(1)
    if not preds.empty:
        preds = preds.copy()
        preds["contributors"] = [_contributors(bundle, r) for _, r in preds.iterrows()]
    return preds
