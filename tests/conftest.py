"""Shared fixtures.

* Uses a throw-away SQLite file (never your real pews.db).
* Backs up ml/saved_models before the session and restores it afterwards, because
  training tests write model files there.
"""
from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="pews_tests_"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ["AUTO_SEED"] = "false"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "ml" / "saved_models"


@pytest.fixture(scope="session", autouse=True)
def _protect_saved_models():
    backup = _TMP / "models_backup"
    existed = MODELS.exists()
    if existed:
        shutil.copytree(MODELS, backup)
    yield
    if MODELS.exists():
        shutil.rmtree(MODELS)
    if existed:
        shutil.copytree(backup, MODELS)
    from ml.prediction.predict import clear_cache

    clear_cache()


@pytest.fixture(scope="session")
def small_raw():
    """80 weeks x 12 regions x 3 diseases of SIMULATED data (fast to train on)."""
    from ml.datasets.generate_sample_data import generate

    return generate(seed=7, n_weeks=80)


@pytest.fixture(scope="session")
def client(small_raw):
    """App with an initialised DB, loaded sample data, trained models and a completed analysis run."""
    from backend.app.database import SessionLocal
    from backend.app.main import app
    from backend.app.services import ingestion, model_service, pipeline

    with TestClient(app) as c:
        db = SessionLocal()
        try:
            from backend.app import models as m

            ds = m.Dataset(filename="fixture.csv", data_source="SYNTHETIC_DEMO", n_rows=len(small_raw), n_columns=13)
            db.add(ds)
            db.flush()
            ingestion.ingest_dataframe(db, small_raw, dataset_id=ds.id, default_source="SYNTHETIC_DEMO")
            model_service.train_from_database(db)
            pipeline.run_pipeline(db)
        finally:
            db.close()
        yield c
