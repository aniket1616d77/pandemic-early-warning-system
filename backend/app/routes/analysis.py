"""Predictions, anomalies, model and analysis-run endpoints."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app import models as m
from backend.app.database import get_db
from backend.app.schemas import (
    AnomalyOut,
    ModelPredictRequest,
    Page,
    PredictionOut,
    PredictionRunRequest,
)
from backend.app.services import analytics, model_service, pipeline
from backend.app.utils import serializers as ser

router = APIRouter(prefix="/api", tags=["Analysis"])


def _scope_check(db: Session, region_id: int | None, disease_id: int | None) -> None:
    if region_id is not None and db.get(m.Region, region_id) is None:
        raise HTTPException(404, "Region not found.")
    if disease_id is not None and db.get(m.Disease, disease_id) is None:
        raise HTTPException(404, "Disease not found.")


# ------------------------------------------------------------------ predictions
@router.get("/predictions", response_model=Page[PredictionOut])
def list_predictions(
    region_id: int | None = None,
    disease_id: int | None = None,
    risk_level: str | None = Query(None, pattern="^(LOW|MODERATE|HIGH)$"),
    latest_only: bool = True,
    q: str | None = None,
    limit: int = Query(200, ge=1, le=2000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    if latest_only:
        rows = analytics.current_predictions(db, region_id, disease_id)
    else:
        stmt = select(m.Prediction)
        if region_id is not None:
            stmt = stmt.where(m.Prediction.region_id == region_id)
        if disease_id is not None:
            stmt = stmt.where(m.Prediction.disease_id == disease_id)
        rows = list(db.scalars(stmt.order_by(m.Prediction.as_of_date.desc(), m.Prediction.id.desc())).unique())
    if risk_level:
        rows = [r for r in rows if r.risk_level == risk_level]
    if q:
        ql = q.strip().lower()
        rows = [r for r in rows if ql in r.region.name.lower() or ql in r.disease.name.lower()]
    rows.sort(key=lambda r: -r.risk_score)
    total = len(rows)
    return {"items": [ser.prediction(r) for r in rows[offset: offset + limit]], "total": total,
            "limit": limit, "offset": offset}


@router.post("/predictions")
def run_predictions(body: PredictionRunRequest, db: Session = Depends(get_db)):
    """Compute and STORE predictions (and, optionally, alerts) from the data in the database."""
    _scope_check(db, body.region_id, body.disease_id)
    try:
        result = pipeline.run_pipeline(db, body.region_id, body.disease_id, body.generate_alerts)
    except pipeline.ModelNotTrainedError as exc:
        raise HTTPException(409, str(exc))
    return result


@router.post("/analysis/run")
def run_analysis(body: PredictionRunRequest | None = None, db: Session = Depends(get_db)):
    """Refresh anomalies, predictions and alerts for the whole database (used by the Refresh button)."""
    body = body or PredictionRunRequest()
    try:
        return pipeline.run_pipeline(db, body.region_id, body.disease_id, body.generate_alerts)
    except pipeline.ModelNotTrainedError as exc:
        raise HTTPException(409, str(exc))


# ------------------------------------------------------------------- anomalies
@router.get("/anomalies", response_model=Page[AnomalyOut])
def list_anomalies(
    region_id: int | None = None,
    disease_id: int | None = None,
    anomaly_type: str | None = Query(None, pattern="^(ABNORMAL_INCREASE|ABNORMAL_DECREASE)$"),
    start: date | None = None,
    end: date | None = None,
    min_score: float = Query(0.0, ge=0, le=1),
    q: str | None = None,
    limit: int = Query(100, ge=1, le=2000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(m.Anomaly).join(m.Region).join(m.Disease).where(m.Anomaly.anomaly_score >= min_score)
    if region_id is not None:
        stmt = stmt.where(m.Anomaly.region_id == region_id)
    if disease_id is not None:
        stmt = stmt.where(m.Anomaly.disease_id == disease_id)
    if anomaly_type:
        stmt = stmt.where(m.Anomaly.anomaly_type == anomaly_type)
    if start:
        stmt = stmt.where(m.Anomaly.record_date >= start)
    if end:
        stmt = stmt.where(m.Anomaly.record_date <= end)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(m.Region.name.ilike(like) | m.Disease.name.ilike(like))
    total = db.scalar(select(func.count()).select_from(stmt.with_only_columns(m.Anomaly.id).subquery())) or 0
    stmt = stmt.order_by(m.Anomaly.record_date.desc(), m.Anomaly.anomaly_score.desc()).limit(limit).offset(offset)
    return {"items": [ser.anomaly(a) for a in db.scalars(stmt).unique()], "total": total,
            "limit": limit, "offset": offset}


@router.post("/anomalies/detect")
def detect_anomalies(body: PredictionRunRequest | None = None, db: Session = Depends(get_db)):
    """Re-run Isolation Forest detection (also refreshes predictions/alerts, as they share the pipeline)."""
    body = body or PredictionRunRequest()
    _scope_check(db, body.region_id, body.disease_id)
    try:
        return pipeline.run_pipeline(db, body.region_id, body.disease_id, body.generate_alerts)
    except pipeline.ModelNotTrainedError as exc:
        raise HTTPException(409, str(exc))


# ----------------------------------------------------------------------- model
@router.get("/model/metrics")
def get_model_metrics(db: Session = Depends(get_db)):
    metrics = model_service.latest_metrics(db)
    return {"trained": metrics is not None, "latest": metrics, "history": model_service.metrics_history(db)}


@router.post("/model/train")
def train_model(db: Session = Depends(get_db)):
    """Re-train both models on the records currently stored in the database, then refresh results."""
    try:
        result = model_service.train_from_database(db)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    run = pipeline.run_pipeline(db)
    return {"training": result, "analysis": run}


@router.post("/model/predict")
def model_predict(body: ModelPredictRequest, db: Session = Depends(get_db)):
    """Ad-hoc risk estimate for one region/disease (optionally as of an earlier date)."""
    try:
        res = pipeline.predict_one(db, body.region_id, body.disease_id, body.as_of)
    except pipeline.ModelNotTrainedError as exc:
        raise HTTPException(409, str(exc))
    except LookupError as exc:
        raise HTTPException(404, str(exc))
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    if body.store:
        from backend.app.services.settings_service import get_thresholds  # local to avoid cycle noise

        thr = get_thresholds(db)
        db.query(m.Prediction).filter_by(region_id=body.region_id, disease_id=body.disease_id,
                                         as_of_date=res["as_of_date"]).delete()
        db.add(m.Prediction(
            region_id=body.region_id, disease_id=body.disease_id, as_of_date=res["as_of_date"],
            risk_level=res["risk_level"], model_class=res["model_class"], risk_score=res["risk_score"],
            p_low=res["p_low"], p_moderate=res["p_moderate"], p_high=res["p_high"],
            reported_cases=res["reported_cases"], contributors=res["contributors"],
            input_data_source=res["input_data_source"], model_version=None))
        db.commit()
        res["stored"] = True
        res["thresholds"] = thr
    return res
