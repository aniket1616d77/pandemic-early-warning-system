"""Health, dashboard, settings, system info and (lightweight) user endpoints."""
from __future__ import annotations

import platform
import sys
from datetime import date

import sklearn
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app import models as m
from backend.app.config import settings
from backend.app.database import get_db
from backend.app.schemas import SettingsOut, SettingsUpdate, UserCreate, UserOut
from backend.app.services import analytics, model_service
from backend.app.services.settings_service import get_thresholds, set_thresholds
from backend.app.utils.security import hash_password
from ml.prediction.predict import model_exists
from ml.training.anomaly import ANOMALY_MODEL_PATH

router = APIRouter(prefix="/api", tags=["System"])


@router.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
        counts = {
            "regions": db.scalar(select(func.count(m.Region.id))) or 0,
            "disease_records": db.scalar(select(func.count(m.DiseaseRecord.id))) or 0,
        }
    except Exception as exc:  # noqa: BLE001 - report any DB failure
        return {"status": "degraded", "database": {"connected": False, "error": str(exc)[:200]}}
    return {
        "status": "ok",
        "database": {"connected": db_ok, "engine": db.bind.dialect.name, **counts},
        "models": {"risk_model": model_exists(), "anomaly_model": ANOMALY_MODEL_PATH.exists()},
        "version": settings.app_version,
    }


@router.get("/dashboard/summary")
def dashboard_summary(
    region_id: int | None = None,
    disease_id: int | None = None,
    start: date | None = None,
    end: date | None = None,
    db: Session = Depends(get_db),
):
    if start and end and start > end:
        raise HTTPException(422, "start date must not be after end date.")
    return analytics.dashboard_summary(db, region_id, disease_id, start, end)


@router.get("/settings", response_model=SettingsOut)
def read_settings(db: Session = Depends(get_db)):
    return get_thresholds(db)


@router.put("/settings", response_model=SettingsOut)
def update_settings(body: SettingsUpdate, db: Session = Depends(get_db)):
    try:
        return set_thresholds(db, body.alert_high_threshold, body.alert_moderate_threshold)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.get("/system/info")
def system_info(db: Session = Depends(get_db)):
    metrics = model_service.latest_metrics(db)
    tables = {
        "users": m.User, "regions": m.Region, "diseases": m.Disease, "disease_records": m.DiseaseRecord,
        "environmental_records": m.EnvironmentalRecord, "predictions": m.Prediction, "anomalies": m.Anomaly,
        "alerts": m.Alert, "datasets": m.Dataset, "model_metrics": m.ModelMetric,
    }
    return {
        "app": {"name": settings.app_name, "version": settings.app_version},
        "runtime": {"python": sys.version.split()[0], "platform": platform.platform(), "scikit_learn": sklearn.__version__},
        "database": {"url": settings.redacted_database_url, "engine": db.bind.dialect.name,
                     "table_counts": {k: db.scalar(select(func.count()).select_from(v)) or 0 for k, v in tables.items()}},
        "models": {"risk_model_present": model_exists(), "anomaly_model_present": ANOMALY_MODEL_PATH.exists(),
                   "trained_at": metrics["trained_at"] if metrics else None},
        "thresholds": get_thresholds(db),
        "limits": {"max_upload_mb": settings.max_upload_mb},
        "limitations": [
            "Decision-support prototype; it does not diagnose disease or predict pandemics with certainty.",
            "The bundled data is SIMULATED. Metrics on it are not real-world performance.",
            "Risk labels are rule-derived from case-count growth, not epidemiological outbreak declarations.",
        ],
    }


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(body: UserCreate, db: Session = Depends(get_db)):
    u = m.User(username=body.username, email=body.email, role=body.role, password_hash=hash_password(body.password))
    db.add(u)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Username already exists.")
    return u


@router.get("/users", response_model=list[UserOut])
def list_users(limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    return db.scalars(select(m.User).order_by(m.User.id).limit(limit)).all()
