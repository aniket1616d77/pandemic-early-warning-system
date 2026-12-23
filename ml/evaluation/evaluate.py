"""Metric computation and evaluation plots (Matplotlib/Seaborn)."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless-safe on Windows/CI
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import seaborn as sns  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    accuracy_score,
    confusion_matrix,
    precision_recall_fscore_support,
)

CLASS_NAMES = ["LOW", "MODERATE", "HIGH"]


def classification_metrics(y_true, y_pred) -> dict:
    labels = [0, 1, 2]
    acc = accuracy_score(y_true, y_pred)
    p, r, f, support = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, zero_division=0
    )
    mp, mr, mf, _ = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, average="macro", zero_division=0
    )
    wp, wr, wf, _ = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, average="weighted", zero_division=0
    )
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    return {
        "accuracy": float(acc),
        "precision_macro": float(mp),
        "recall_macro": float(mr),
        "f1_macro": float(mf),
        "precision_weighted": float(wp),
        "recall_weighted": float(wr),
        "f1_weighted": float(wf),
        "per_class": {
            CLASS_NAMES[i]: {
                "precision": float(p[i]),
                "recall": float(r[i]),
                "f1": float(f[i]),
                "support": int(support[i]),
            }
            for i in range(3)
        },
        "confusion_matrix": cm.tolist(),
        "class_names": CLASS_NAMES,
    }


def plot_confusion_matrix(cm, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(5.2, 4.4))
    sns.heatmap(np.array(cm), annot=True, fmt="d", cmap="Blues", cbar=False,
                xticklabels=CLASS_NAMES, yticklabels=CLASS_NAMES, ax=ax)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Actual")
    ax.set_title("Confusion matrix (time-held-out test set)")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def plot_feature_importance(names, values, path: Path, top: int = 15) -> None:
    order = np.argsort(values)[::-1][:top]
    fig, ax = plt.subplots(figsize=(6.4, 4.8))
    sns.barplot(x=np.array(values)[order], y=np.array(names)[order], color="#0d9488", ax=ax)
    ax.set_xlabel("Importance (mean decrease in impurity)")
    ax.set_title("Random Forest feature importance")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)
