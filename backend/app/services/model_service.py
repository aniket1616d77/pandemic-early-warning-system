"""Training orchestration + persistence of model metrics."""
from __future__ import annotations

import json
from datetime import datetime

import pandas as pd
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.app import models as m
from backend.app.services import pipeline
from ml.prediction.predict import clear_cache
from ml.training.train_model import METRICS_PATH, train


def train_from_database(db: Session) -> dict:
    """Train on everything currently stored in the DB, record metrics, reload models."""
    raw = pipeline.load_frame(db)
    if raw.empty:
        raise ValueError("The database has no disease records to train on. Load the sample data or upload a CSV first.")
    raw = raw.drop(columns=["region_id", "disease_id"])
    result = train(raw=raw, save=True)
    clear_cache()
    return record_metrics(db, result)


def record_metrics(db: Session, result: dict) -> dict:
    met = result["metrics"]
    db.execute(update(m.ModelMetric).values(is_active=False))
    row = m.ModelMetric(
        model_name=result["model_name"],
        trained_at=datetime.fromisoformat(result["trained_at"]).replace(tzinfo=None),
        accuracy=met["accuracy"], precision_macro=met["precision_macro"],
        recall_macro=met["recall_macro"], f1_macro=met["f1_macro"],
        details=result, synthetic_only=bool(result["synthetic_only"]), is_active=True,
    )
    db.add(row)
    db.commit()
    return result


def latest_metrics(db: Session) -> dict | None:
    row = db.scalar(select(m.ModelMetric).where(m.ModelMetric.is_active.is_(True))
                    .order_by(m.ModelMetric.trained_at.desc()))
    if row is not None:
        return row.details
    if METRICS_PATH.exists():  # trained from the CLI but not yet recorded
        return json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    return None


def metrics_history(db: Session) -> list[dict]:
    rows = db.scalars(select(m.ModelMetric).order_by(m.ModelMetric.trained_at.desc()).limit(20))
    return [
        {"id": r.id, "model_name": r.model_name, "trained_at": r.trained_at, "accuracy": r.accuracy,
         "precision_macro": r.precision_macro, "recall_macro": r.recall_macro, "f1_macro": r.f1_macro,
         "synthetic_only": r.synthetic_only, "is_active": r.is_active}
        for r in rows
    ]


def has_data(db: Session) -> bool:
    return db.scalar(select(m.DiseaseRecord.id).limit(1)) is not None


__all__ = ["train_from_database", "latest_metrics", "metrics_history", "record_metrics", "has_data", "pd"]
