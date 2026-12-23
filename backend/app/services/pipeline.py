"""Analysis pipeline: DB records -> features -> anomalies + risk predictions -> alerts."""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.app import models as m
from backend.app.services import alerts as alert_svc
from backend.app.services.settings_service import get_thresholds
from ml.prediction.predict import (
    _contributors,
    clear_cache,
    load_bundle,
    model_exists,
    predict_frame,
    score_to_label,
)
from ml.preprocessing.preprocess import build_features, clean
from ml.training.anomaly import ANOMALY_MODEL_PATH, add_peer_ratio, detect, load_anomaly_model


class ModelNotTrainedError(RuntimeError):
    pass


def load_frame(db: Session) -> pd.DataFrame:
    """Load all stored observations as a raw modelling table (observed values only)."""
    stmt = (
        select(
            m.DiseaseRecord.record_date.label("date"), m.Region.name.label("region"),
            m.Region.country, m.Region.latitude, m.Region.longitude, m.Region.population,
            m.Region.population_density, m.Disease.name.label("disease"),
            m.DiseaseRecord.reported_cases, m.DiseaseRecord.data_source,
            m.DiseaseRecord.region_id, m.DiseaseRecord.disease_id,
        )
        .join(m.Region, m.Region.id == m.DiseaseRecord.region_id)
        .join(m.Disease, m.Disease.id == m.DiseaseRecord.disease_id)
    )
    rows = db.execute(stmt).all()
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows, columns=[c.key for c in stmt.selected_columns])
    env = pd.DataFrame(
        db.execute(select(m.EnvironmentalRecord.region_id, m.EnvironmentalRecord.record_date.label("date"),
                          m.EnvironmentalRecord.temperature_c, m.EnvironmentalRecord.humidity_pct,
                          m.EnvironmentalRecord.rainfall_mm)).all(),
        columns=["region_id", "date", "temperature_c", "humidity_pct", "rainfall_mm"],
    )
    df["date"] = pd.to_datetime(df["date"])
    if env.empty:
        for c in ("temperature_c", "humidity_pct", "rainfall_mm"):
            df[c] = np.nan
    else:
        env["date"] = pd.to_datetime(env["date"])
        df = df.merge(env, on=["region_id", "date"], how="left")
    return df


def build_feature_frame(raw: pd.DataFrame) -> pd.DataFrame:
    cleaned, _ = clean(raw)
    return add_peer_ratio(build_features(cleaned))


def ensure_models() -> None:
    if not model_exists() or not ANOMALY_MODEL_PATH.exists():
        raise ModelNotTrainedError("Models are not trained yet. Run train_model.bat or POST /api/model/train.")


def _model_version() -> str:
    return load_bundle()["trained_at"][:19]


def run_pipeline(db: Session, region_id: int | None = None, disease_id: int | None = None,
                 generate_alerts: bool = True) -> dict:
    """Run anomaly detection + risk prediction (+ alerts) and persist the results.

    Features are always computed on the full data set (the peer-ratio feature
    compares regions), then results are limited to the requested scope.
    """
    ensure_models()
    raw = load_frame(db)
    if raw.empty:
        return {"series_analyzed": 0, "anomalies_stored": 0, "predictions_stored": 0,
                "alerts_created": 0, "alerts_updated": 0, "skipped_series": 0,
                "message": "No disease records in the database yet."}

    # name -> id maps (ids are not preserved through regularisation)
    region_map = {r.name: r for r in db.scalars(select(m.Region))}
    disease_map = {d.name: d for d in db.scalars(select(m.Disease))}
    source_by_series = raw.groupby(["region", "disease"])["data_source"].agg(lambda s: s.iloc[-1]).to_dict()

    feats = build_feature_frame(raw.drop(columns=["region_id", "disease_id"]))
    feats["region_id"] = feats["region"].map(lambda n: region_map[n].id)
    feats["disease_id"] = feats["disease"].map(lambda n: disease_map[n].id)
    in_scope = pd.Series(True, index=feats.index)
    if region_id is not None:
        in_scope &= feats["region_id"] == region_id
    if disease_id is not None:
        in_scope &= feats["disease_id"] == disease_id
    n_series = feats.loc[in_scope].groupby(["region_id", "disease_id"]).ngroups

    # ---------------- anomalies
    scored = detect(feats, load_anomaly_model())
    scored = scored.loc[in_scope.reindex(scored.index, fill_value=False)]
    flagged = scored[scored["is_anomaly"].fillna(False)].copy()

    del_stmt = delete(m.Anomaly)
    if region_id is not None:
        del_stmt = del_stmt.where(m.Anomaly.region_id == region_id)
    if disease_id is not None:
        del_stmt = del_stmt.where(m.Anomaly.disease_id == disease_id)
    db.execute(del_stmt)
    db.bulk_insert_mappings(m.Anomaly, [
        {
            "region_id": int(r.region_id), "disease_id": int(r.disease_id),
            "record_date": r.date.date(), "anomaly_score": float(r.anomaly_score),
            "anomaly_type": r.anomaly_type, "observed_cases": int(r.reported_cases),
            "zscore": float(r.zscore_8w), "growth_4w": float(r.growth_4w),
            "input_data_source": source_by_series.get((r.region, r.disease), "UNKNOWN"),
        }
        for r in flagged.itertuples()
    ])
    latest_anom = {
        (int(r.region_id), int(r.disease_id), r.date): r.anomaly_type
        for r in flagged.itertuples()
    }

    # ---------------- predictions (latest week of each series)
    bundle = load_bundle()
    thr = get_thresholds(db)
    latest = feats.loc[in_scope].sort_values("date").groupby(["region_id", "disease_id"], as_index=False).tail(1)
    preds = predict_frame(latest, bundle, explain=False)
    skipped = n_series - len(preds)
    n_pred = n_alert_new = n_alert_upd = 0
    version = _model_version()
    for _, r in preds.iterrows():
        reg, dis = region_map[r["region"]], disease_map[r["disease"]]
        as_of = r["date"].date()
        db.execute(delete(m.Prediction).where(
            m.Prediction.region_id == reg.id, m.Prediction.disease_id == dis.id,
            m.Prediction.as_of_date == as_of))
        level = score_to_label(r["risk_score"], thr["alert_high_threshold"], thr["alert_moderate_threshold"])
        src = source_by_series.get((r["region"], r["disease"]), "UNKNOWN")
        db.add(m.Prediction(
            region_id=reg.id, disease_id=dis.id, as_of_date=as_of, risk_level=level,
            model_class=r["risk_label_pred"], risk_score=float(r["risk_score"]), p_low=float(r["p_low"]),
            p_moderate=float(r["p_moderate"]), p_high=float(r["p_high"]),
            reported_cases=int(r["reported_cases"]),
            contributors=_contributors(bundle, r), input_data_source=src, model_version=version,
        ))
        n_pred += 1
        if generate_alerts:
            is_up = latest_anom.get((reg.id, dis.id, r["date"])) == "ABNORMAL_INCREASE"
            sev = alert_svc.raise_to_at_least(level, "MODERATE") if is_up else level
            _, action = alert_svc.upsert_alert(
                db, region=reg, disease=dis, severity=sev, score=float(r["risk_score"]), as_of=as_of,
                cases=int(r["reported_cases"]), source_tag=src, anomaly=is_up)
            n_alert_new += action == "created"
            n_alert_upd += action == "updated"
    db.commit()
    return {
        "series_analyzed": int(n_series), "skipped_series": int(max(skipped, 0)),
        "anomalies_stored": int(len(flagged)), "predictions_stored": n_pred,
        "alerts_created": n_alert_new, "alerts_updated": n_alert_upd,
        "thresholds": thr,
    }


def predict_one(db: Session, region_id: int, disease_id: int, as_of: date | None = None) -> dict:
    """Ad-hoc prediction for a stored series (optionally 'as of' an earlier date). Not persisted."""
    ensure_models()
    region = db.get(m.Region, region_id)
    disease = db.get(m.Disease, disease_id)
    if region is None or disease is None:
        raise LookupError("Unknown region or disease.")
    raw = load_frame(db)
    if raw.empty:
        raise LookupError("No data available.")
    feats = build_feature_frame(raw.drop(columns=["region_id", "disease_id"]))
    s = feats[(feats["region"] == region.name) & (feats["disease"] == disease.name)]
    if as_of is not None:
        s = s[s["date"] <= pd.Timestamp(as_of)]
    if s.empty:
        raise LookupError("No records for this region/disease on or before the requested date.")
    bundle = load_bundle()
    preds = predict_frame(s.tail(1), bundle, explain=False)
    if preds.empty:
        raise ValueError("Not enough history yet (need about 8 weeks) to compute model features.")
    r = preds.iloc[0]
    thr = get_thresholds(db)
    src = raw[(raw["region_id"] == region_id) & (raw["disease_id"] == disease_id)]["data_source"].iloc[-1]
    return {
        "region_id": region_id, "region_name": region.name, "disease_id": disease_id,
        "disease_name": disease.name, "as_of_date": r["date"].date(),
        "risk_level": score_to_label(r["risk_score"], thr["alert_high_threshold"], thr["alert_moderate_threshold"]),
        "model_class": r["risk_label_pred"], "risk_score": round(float(r["risk_score"]), 4),
        "p_low": round(float(r["p_low"]), 4), "p_moderate": round(float(r["p_moderate"]), 4),
        "p_high": round(float(r["p_high"]), 4), "reported_cases": int(r["reported_cases"]),
        "contributors": _contributors(bundle, r), "input_data_source": src,
        "kind": "MODEL_ESTIMATE", "stored": False,
    }


def reload_models() -> None:
    clear_cache()
