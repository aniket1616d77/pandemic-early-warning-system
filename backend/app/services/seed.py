"""First-run bootstrap: load the bundled SYNTHETIC demo data, train models, run the pipeline."""
from __future__ import annotations

import logging

import pandas as pd
from sqlalchemy.orm import Session

from backend.app import models as m
from backend.app.config import settings
from backend.app.services import ingestion, model_service, pipeline
from ml.datasets.generate_sample_data import generate
from ml.prediction.predict import model_exists
from ml.training.anomaly import ANOMALY_MODEL_PATH

log = logging.getLogger("pews.seed")


def load_sample_dataset(db: Session) -> m.Dataset:
    """Ingest the bundled offline sample (generated on demand if the CSV is missing)."""
    path = settings.sample_csv
    if path.exists():
        raw = pd.read_csv(path)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = generate()
        raw.to_csv(path, index=False)
    info = ingestion.inspect(raw)
    ds = m.Dataset(
        filename=path.name, data_source="SYNTHETIC_DEMO", n_rows=info["n_rows"],
        n_columns=info["n_columns"], columns=info["columns"], missing_values=info["missing_values"],
        validation={"problems": info["problems"], "note": "Bundled simulated demonstration data."},
        preview=info["preview"], status="processing",
    )
    db.add(ds)
    db.flush()
    res = ingestion.ingest_dataframe(db, raw, dataset_id=ds.id, default_source="SYNTHETIC_DEMO")
    ds.n_rows_saved = res["rows_saved"]
    ds.status = "processed"
    ds.validation = {**ds.validation, "ingest": {k: v for k, v in res.items() if k != "report"}}
    db.commit()
    return ds


def seed_if_empty(db: Session) -> dict:
    out = {"data_loaded": False, "model_trained": False, "pipeline_run": False}
    if not model_service.has_data(db):
        log.info("Empty database - loading bundled synthetic sample data")
        load_sample_dataset(db)
        out["data_loaded"] = True
    if not (model_exists() and ANOMALY_MODEL_PATH.exists()):
        log.info("No trained models found - training")
        model_service.train_from_database(db)
        out["model_trained"] = True
    elif model_service.latest_metrics(db) is not None and db.query(m.ModelMetric).count() == 0:
        model_service.record_metrics(db, model_service.latest_metrics(db))
    if out["data_loaded"] or out["model_trained"] or db.query(m.Prediction).count() == 0:
        pipeline.run_pipeline(db)
        out["pipeline_run"] = True
    return out
