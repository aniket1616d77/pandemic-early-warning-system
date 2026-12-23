"""Train the outbreak-risk Random Forest and the Isolation Forest anomaly model.

Usage (from the project root):
    python -m ml.training.train_model
    python -m ml.training.train_model --data path/to/your.csv

Validation strategy (no data leakage)
-------------------------------------
* Features at week t use only weeks <= t.
* Labels look HORIZON weeks ahead, so the split is **chronological**: the
  latest ~25% of dates form the test set, and an embargo of HORIZON weeks is
  removed from the end of the training period so no training label overlaps
  the test period.
* Hyper-parameters are fixed (no tuning on the test set). An expanding-window
  time-series cross-validation on the training period is reported as a
  stability check.

The saved model is re-fit on all labelled rows for deployment; the reported
metrics come from the chronological hold-out run.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score

from ml.evaluation.evaluate import (
    classification_metrics,
    plot_confusion_matrix,
    plot_feature_importance,
)
from ml.preprocessing.preprocess import (
    BASELINE_WEEKS,
    FEATURE_COLUMNS,
    HIGH_RATIO,
    HORIZON,
    MIN_CASES_FOR_RISK,
    MODERATE_RATIO,
    drop_redundant_features,
    prepare_modelling_frame,
    usable_rows,
)
from ml.training.anomaly import add_peer_ratio, train_anomaly_model

ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = ROOT / "ml" / "saved_models"
RISK_MODEL_PATH = MODEL_DIR / "risk_random_forest.joblib"
METRICS_PATH = MODEL_DIR / "metrics.json"
DEFAULT_DATA = ROOT / "sample_data" / "synthetic_surveillance_sample.csv"

RF_PARAMS = dict(
    n_estimators=300,
    max_depth=12,
    min_samples_leaf=3,
    class_weight="balanced_subsample",
    random_state=42,
    n_jobs=-1,
)


def _new_rf() -> RandomForestClassifier:
    return RandomForestClassifier(**RF_PARAMS)


def chronological_split(df: pd.DataFrame, test_frac: float = 0.25):
    dates = np.sort(df["date"].unique())
    cutoff = dates[int(len(dates) * (1 - test_frac))]
    embargo = pd.Timestamp(cutoff) - pd.Timedelta(weeks=HORIZON)
    train = df[df["date"] < embargo]
    test = df[df["date"] >= cutoff]
    return train, test, pd.Timestamp(cutoff)


def time_series_cv(train: pd.DataFrame, features: list[str], n_splits: int = 4) -> dict:
    """Expanding-window CV over unique dates with a HORIZON-week gap."""
    dates = np.sort(train["date"].unique())
    fold_size = len(dates) // (n_splits + 1)
    scores = []
    for i in range(1, n_splits + 1):
        tr_end = dates[i * fold_size - 1]
        va_start = dates[min(i * fold_size + HORIZON, len(dates) - 1)]
        va_end = dates[min((i + 1) * fold_size - 1, len(dates) - 1)]
        tr = train[train["date"] <= pd.Timestamp(tr_end) - pd.Timedelta(weeks=HORIZON)]
        va = train[(train["date"] >= va_start) & (train["date"] <= va_end)]
        if tr["risk_label"].nunique() < 2 or va.empty:
            continue
        m = _new_rf().fit(tr[features], tr["risk_label"].astype(int))
        scores.append(f1_score(va["risk_label"].astype(int), m.predict(va[features]),
                               average="macro", zero_division=0))
    return {
        "n_folds": len(scores),
        "f1_macro_per_fold": [round(float(s), 4) for s in scores],
        "f1_macro_mean": float(np.mean(scores)) if scores else None,
        "f1_macro_std": float(np.std(scores)) if scores else None,
    }


def train(raw: pd.DataFrame | None = None, data_path: Path | None = None, save: bool = True,
          model_dir: Path = MODEL_DIR) -> dict:
    """Run the whole training pipeline and return a metrics dictionary."""
    if raw is None:
        raw = pd.read_csv(data_path or DEFAULT_DATA)

    frame, report = prepare_modelling_frame(raw)
    frame = add_peer_ratio(frame)
    features = drop_redundant_features(usable_rows(frame), FEATURE_COLUMNS)
    labelled = usable_rows(frame, features).dropna(subset=["risk_label"]).copy()
    labelled["risk_label"] = labelled["risk_label"].astype(int)

    if labelled["risk_label"].nunique() < 2:
        raise ValueError("Training data contains only one risk class; need more varied data.")
    if labelled["date"].nunique() < 30:
        raise ValueError("Need at least 30 distinct weeks of data to train with a time-aware split.")

    train_df, test_df, cutoff = chronological_split(labelled)
    if train_df.empty or test_df.empty:
        raise ValueError("Chronological split produced an empty train or test set.")

    rf = _new_rf().fit(train_df[features], train_df["risk_label"])
    y_pred = rf.predict(test_df[features])
    metrics = classification_metrics(test_df["risk_label"], y_pred)

    # Baselines so the reader can judge whether the model adds anything.
    majority = int(train_df["risk_label"].mode().iloc[0])
    metrics["baseline_majority_class_accuracy"] = float((test_df["risk_label"] == majority).mean())
    naive = np.where(test_df["growth_4w"] >= 0.8, 2, np.where(test_df["growth_4w"] >= 0.3, 1, 0))
    metrics["baseline_growth_rule_f1_macro"] = float(
        f1_score(test_df["risk_label"], naive, average="macro", zero_division=0)
    )

    cv = time_series_cv(train_df, features)

    # Final deployment model: re-fit on all labelled rows.
    final_rf = _new_rf().fit(labelled[features], labelled["risk_label"])
    importances = dict(zip(features, map(float, final_rf.feature_importances_)))

    provenance = sorted(frame["data_source"].astype(str).unique().tolist())
    synthetic_only = provenance == ["SYNTHETIC_DEMO"]
    stats = labelled[features].agg(["mean", "std"]).T.fillna(0.0)
    bundle = {
        "model": final_rf,
        "features": features,
        "label_map": {0: "LOW", 1: "MODERATE", 2: "HIGH"},
        "feature_means": stats["mean"].to_dict(),
        "feature_stds": stats["std"].replace(0, 1.0).to_dict(),
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }

    result = {
        "model_name": "RandomForestClassifier",
        "trained_at": bundle["trained_at"],
        "features": features,
        "n_features": len(features),
        "n_rows_total": int(len(frame)),
        "n_rows_labelled": int(len(labelled)),
        "n_train": int(len(train_df)),
        "n_test": int(len(test_df)),
        "train_end_date": str(train_df["date"].max().date()),
        "test_start_date": str(cutoff.date()),
        "test_end_date": str(test_df["date"].max().date()),
        "class_distribution": {
            k: int(v) for k, v in labelled["risk_label"].map({0: "LOW", 1: "MODERATE", 2: "HIGH"})
            .value_counts().items()
        },
        "metrics": metrics,
        "time_series_cv": cv,
        "feature_importance": dict(sorted(importances.items(), key=lambda kv: -kv[1])),
        "hyperparameters": RF_PARAMS,
        "label_definition": {
            "horizon_weeks": HORIZON,
            "baseline_weeks": BASELINE_WEEKS,
            "moderate_ratio": MODERATE_RATIO,
            "high_ratio": HIGH_RATIO,
            "min_future_cases": MIN_CASES_FOR_RISK,
            "text": (
                f"Mean cases over the next {HORIZON} weeks vs the trailing {BASELINE_WEEKS}-week mean: "
                f"ratio >= {MODERATE_RATIO} -> MODERATE, >= {HIGH_RATIO} -> HIGH "
                f"(only when the future mean is at least {MIN_CASES_FOR_RISK} cases), otherwise LOW."
            ),
        },
        "data_provenance": provenance,
        "synthetic_only": synthetic_only,
        "disclaimer": (
            "Metrics were computed on SYNTHETIC demonstration data whose labels come from the same "
            "simulation process. They do NOT represent real-world predictive performance."
            if synthetic_only else
            "Prototype model. Labels are rule-derived from reported case counts, not clinically or "
            "epidemiologically validated outbreak declarations."
        ),
        "preprocessing_report": report.to_dict(),
    }

    if save:
        model_dir.mkdir(parents=True, exist_ok=True)
        joblib.dump(bundle, model_dir / RISK_MODEL_PATH.name)
        (model_dir / METRICS_PATH.name).write_text(json.dumps(result, indent=2), encoding="utf-8")
        plot_confusion_matrix(metrics["confusion_matrix"], model_dir / "confusion_matrix.png")
        plot_feature_importance(list(importances), list(importances.values()),
                                model_dir / "feature_importance.png")
        train_anomaly_model(frame, path=model_dir / "anomaly_isolation_forest.joblib")
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=None, help="CSV to train on (default: bundled sample)")
    args = ap.parse_args()
    res = train(data_path=args.data)
    m = res["metrics"]
    print("=" * 60)
    print("Outbreak-risk model (Random Forest) - chronological hold-out")
    print(f"  train: {res['n_train']} rows (to {res['train_end_date']})   "
          f"test: {res['n_test']} rows ({res['test_start_date']} .. {res['test_end_date']})")
    print(f"  accuracy        : {m['accuracy']:.3f}  (majority-class baseline {m['baseline_majority_class_accuracy']:.3f})")
    print(f"  precision (macro): {m['precision_macro']:.3f}")
    print(f"  recall    (macro): {m['recall_macro']:.3f}")
    print(f"  F1        (macro): {m['f1_macro']:.3f}  (growth-rule baseline {m['baseline_growth_rule_f1_macro']:.3f})")
    print(f"  time-series CV F1: {res['time_series_cv']['f1_macro_mean']:.3f} +/- {res['time_series_cv']['f1_macro_std']:.3f}")
    print("  confusion matrix [LOW, MODERATE, HIGH]:")
    for name, row in zip(m["class_names"], m["confusion_matrix"]):
        print(f"    {name:9s} {row}")
    print("NOTE:", res["disclaimer"])
    print(f"Saved to {MODEL_DIR}")


if __name__ == "__main__":
    main()
