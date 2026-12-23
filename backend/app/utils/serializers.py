"""ORM -> response dict helpers for rows that carry joined region/disease names."""
from __future__ import annotations

from backend.app import models as m


def disease_record(r: m.DiseaseRecord) -> dict:
    return {
        "id": r.id, "region_id": r.region_id, "region_name": r.region.name,
        "disease_id": r.disease_id, "disease_name": r.disease.name,
        "record_date": r.record_date, "reported_cases": r.reported_cases,
        "data_source": r.data_source, "dataset_id": r.dataset_id, "created_at": r.created_at,
    }


def env_record(r: m.EnvironmentalRecord) -> dict:
    return {
        "id": r.id, "region_id": r.region_id, "region_name": r.region.name,
        "record_date": r.record_date, "temperature_c": r.temperature_c,
        "humidity_pct": r.humidity_pct, "rainfall_mm": r.rainfall_mm, "data_source": r.data_source,
    }


def prediction(p: m.Prediction) -> dict:
    return {
        "id": p.id, "region_id": p.region_id, "region_name": p.region.name,
        "disease_id": p.disease_id, "disease_name": p.disease.name,
        "as_of_date": p.as_of_date, "risk_level": p.risk_level, "model_class": p.model_class,
        "risk_score": round(p.risk_score, 4), "p_low": round(p.p_low, 4),
        "p_moderate": round(p.p_moderate, 4), "p_high": round(p.p_high, 4),
        "reported_cases": p.reported_cases, "contributors": p.contributors or [],
        "input_data_source": p.input_data_source, "kind": "MODEL_ESTIMATE", "created_at": p.created_at,
    }


def anomaly(a: m.Anomaly) -> dict:
    return {
        "id": a.id, "region_id": a.region_id, "region_name": a.region.name,
        "disease_id": a.disease_id, "disease_name": a.disease.name,
        "record_date": a.record_date, "anomaly_score": round(a.anomaly_score, 4),
        "anomaly_type": a.anomaly_type, "observed_cases": a.observed_cases,
        "zscore": None if a.zscore is None else round(a.zscore, 3),
        "growth_4w": None if a.growth_4w is None else round(a.growth_4w, 3),
        "input_data_source": a.input_data_source, "created_at": a.created_at,
    }


def alert(a: m.Alert) -> dict:
    return {
        "id": a.id, "region_id": a.region_id, "region_name": a.region.name,
        "disease_id": a.disease_id, "disease_name": a.disease.name if a.disease else None,
        "severity": a.severity, "title": a.title, "message": a.message,
        "risk_score": a.risk_score, "as_of_date": a.as_of_date, "is_read": a.is_read,
        "is_resolved": a.is_resolved, "source": a.source,
        "input_data_source": a.input_data_source, "created_at": a.created_at,
    }
