"""Read-side analytics: current predictions, regional assessment and dashboard aggregates."""
from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app import models as m
from backend.app.services.alerts import ORDER, STATUS_TEXT
from backend.app.utils import serializers as ser

SOURCE_LABELS = {
    "SYNTHETIC_DEMO": "Simulated demonstration data",
    "UPLOADED": "User-uploaded data",
    "MANUAL": "Manually entered record",
}
KIND_NOTE = (
    "Reported cases are observations from the stored data set. Risk level, risk score and anomaly flags "
    "are model-generated estimates, not diagnoses or confirmed outbreak declarations."
)


def source_label(src: str | None) -> str:
    return SOURCE_LABELS.get(src or "", src or "Unknown source")


def current_predictions(db: Session, region_id: int | None = None, disease_id: int | None = None) -> list[m.Prediction]:
    """Most recent stored prediction for every (region, disease) series."""
    stmt = select(m.Prediction)
    if region_id is not None:
        stmt = stmt.where(m.Prediction.region_id == region_id)
    if disease_id is not None:
        stmt = stmt.where(m.Prediction.disease_id == disease_id)
    stmt = stmt.order_by(m.Prediction.as_of_date.desc(), m.Prediction.id.desc())
    latest: dict[tuple[int, int], m.Prediction] = {}
    for p in db.scalars(stmt).unique():
        latest.setdefault((p.region_id, p.disease_id), p)
    return list(latest.values())


def region_levels(preds: list[m.Prediction]) -> dict[int, dict]:
    """Region-level risk = highest risk among its diseases (documented in the README)."""
    out: dict[int, dict] = {}
    for p in preds:
        cur = out.get(p.region_id)
        if cur is None or (ORDER[p.risk_level], p.risk_score) > (ORDER[cur["risk_level"]], cur["risk_score"]):
            out[p.region_id] = {"region_id": p.region_id, "region_name": p.region.name,
                                "risk_level": p.risk_level, "risk_score": round(p.risk_score, 4),
                                "driving_disease": p.disease.name, "as_of_date": p.as_of_date,
                                "input_data_source": p.input_data_source}
    return out


def region_assessment(db: Session, region_id: int, disease_id: int | None = None, trend_weeks: int = 52) -> dict:
    region = db.get(m.Region, region_id)
    if region is None:
        raise LookupError("Region not found.")
    preds = current_predictions(db, region_id, disease_id)

    disease_ids = {p.disease_id for p in preds}
    q = select(m.DiseaseRecord.disease_id).where(m.DiseaseRecord.region_id == region_id).distinct()
    if disease_id is not None:
        q = q.where(m.DiseaseRecord.disease_id == disease_id)
    disease_ids |= set(db.scalars(q))

    diseases = []
    last_update: date | None = None
    for did in sorted(disease_ids):
        dis = db.get(m.Disease, did)
        recs = list(db.scalars(
            select(m.DiseaseRecord).where(m.DiseaseRecord.region_id == region_id, m.DiseaseRecord.disease_id == did)
            .order_by(m.DiseaseRecord.record_date.desc()).limit(trend_weeks)
        ).unique())
        recs.reverse()
        anomalies = list(db.scalars(
            select(m.Anomaly).where(m.Anomaly.region_id == region_id, m.Anomaly.disease_id == did)
            .order_by(m.Anomaly.record_date.desc()).limit(50)
        ).unique())
        pred = next((p for p in preds if p.disease_id == did), None)
        latest_rec = recs[-1] if recs else None
        if latest_rec and (last_update is None or latest_rec.record_date > last_update):
            last_update = latest_rec.record_date
        recent_anoms = [a for a in anomalies if latest_rec and (latest_rec.record_date - a.record_date).days <= 28]
        latest_week_anom = next((a for a in anomalies if latest_rec and a.record_date == latest_rec.record_date), None)
        diseases.append({
            "disease_id": did, "disease_name": dis.name,
            "latest_observation": None if not latest_rec else {
                "kind": "OBSERVATION", "reported_cases": latest_rec.reported_cases,
                "record_date": latest_rec.record_date, "data_source": latest_rec.data_source,
                "source_label": source_label(latest_rec.data_source),
            },
            "prediction": None if pred is None else ser.prediction(pred),
            "anomaly_status": {
                "latest_week_flagged": latest_week_anom is not None,
                "latest_week_type": latest_week_anom.anomaly_type if latest_week_anom else None,
                "flags_last_4_weeks": len(recent_anoms),
                "latest_anomaly_score": round(latest_week_anom.anomaly_score, 3) if latest_week_anom else None,
            },
            "trend": [{"date": r.record_date, "cases": r.reported_cases} for r in recs],
            "anomaly_dates": [a.record_date for a in anomalies if recs and a.record_date >= recs[0].record_date],
        })

    env = db.scalars(select(m.EnvironmentalRecord).where(m.EnvironmentalRecord.region_id == region_id)
                     .order_by(m.EnvironmentalRecord.record_date.desc()).limit(trend_weeks)).unique().all()
    env_rows = [ser.env_record(e) for e in reversed(env)]

    level = "LOW"
    score = 0.0
    driving = None
    for d in diseases:
        p = d["prediction"]
        if p and (ORDER[p["risk_level"]], p["risk_score"]) > (ORDER[level], score):
            level, score, driving = p["risk_level"], p["risk_score"], d["disease_name"]
    last_run = max((p.created_at for p in preds), default=None)
    sources = sorted({d["latest_observation"]["data_source"] for d in diseases if d["latest_observation"]})
    return {
        "region": {"id": region.id, "name": region.name, "country": region.country,
                   "population": region.population, "population_density": region.population_density,
                   "latitude": region.latitude, "longitude": region.longitude},
        "overall": {"risk_level": level, "risk_score": round(score, 4), "driving_disease": driving,
                    "status_text": STATUS_TEXT[level], "has_predictions": bool(preds)},
        "diseases": diseases,
        "environment": env_rows,
        "last_data_update": last_update,
        "last_analysis_run": last_run,
        "data_sources": [{"code": s, "label": source_label(s)} for s in sources],
        "disclaimer": KIND_NOTE,
    }


def dashboard_summary(db: Session, region_id: int | None = None, disease_id: int | None = None,
                      start: date | None = None, end: date | None = None) -> dict:
    DR = m.DiseaseRecord

    def scoped(stmt):
        if region_id is not None:
            stmt = stmt.where(DR.region_id == region_id)
        if disease_id is not None:
            stmt = stmt.where(DR.disease_id == disease_id)
        if start is not None:
            stmt = stmt.where(DR.record_date >= start)
        if end is not None:
            stmt = stmt.where(DR.record_date <= end)
        return stmt

    total_records = db.scalar(scoped(select(func.count(DR.id)))) or 0
    total_regions = db.scalar(select(func.count(m.Region.id))) or 0
    date_min, date_max = db.execute(select(func.min(DR.record_date), func.max(DR.record_date))).one()

    preds = current_predictions(db, region_id, disease_id)
    levels = region_levels(preds)
    reg_counts = {"LOW": 0, "MODERATE": 0, "HIGH": 0}
    for v in levels.values():
        reg_counts[v["risk_level"]] += 1
    series_counts = {"LOW": 0, "MODERATE": 0, "HIGH": 0}
    for p in preds:
        series_counts[p.risk_level] += 1

    an_stmt = select(func.count(m.Anomaly.id))
    if region_id is not None:
        an_stmt = an_stmt.where(m.Anomaly.region_id == region_id)
    if disease_id is not None:
        an_stmt = an_stmt.where(m.Anomaly.disease_id == disease_id)
    if start is not None:
        an_stmt = an_stmt.where(m.Anomaly.record_date >= start)
    if end is not None:
        an_stmt = an_stmt.where(m.Anomaly.record_date <= end)
    n_anomalies = db.scalar(an_stmt) or 0

    al_stmt = select(func.count(m.Alert.id)).where(m.Alert.is_resolved.is_(False))
    unread_stmt = select(func.count(m.Alert.id)).where(m.Alert.is_resolved.is_(False), m.Alert.is_read.is_(False))
    if region_id is not None:
        al_stmt = al_stmt.where(m.Alert.region_id == region_id)
        unread_stmt = unread_stmt.where(m.Alert.region_id == region_id)
    if disease_id is not None:
        al_stmt = al_stmt.where(m.Alert.disease_id == disease_id)
        unread_stmt = unread_stmt.where(m.Alert.disease_id == disease_id)

    # ---- cases over time, per disease
    rows = db.execute(
        scoped(select(DR.record_date, m.Disease.name, func.sum(DR.reported_cases))
               .join(m.Disease, m.Disease.id == DR.disease_id))
        .group_by(DR.record_date, m.Disease.name).order_by(DR.record_date)
    ).all()
    by_date: dict[date, dict] = {}
    disease_names: set[str] = set()
    for d, name, n in rows:
        entry = by_date.setdefault(d, {"date": d, "total": 0})
        entry[name] = int(n)
        entry["total"] += int(n)
        disease_names.add(name)
    cases_over_time = list(by_date.values())

    # ---- anomaly graph (sum of cases + max anomaly score per date for the scope)
    an_rows = db.execute(
        select(m.Anomaly.record_date, func.max(m.Anomaly.anomaly_score), func.count(m.Anomaly.id))
        .where(*( [m.Anomaly.region_id == region_id] if region_id is not None else []),
               *( [m.Anomaly.disease_id == disease_id] if disease_id is not None else []))
        .group_by(m.Anomaly.record_date)
    ).all()
    an_by_date = {d: (float(s), int(c)) for d, s, c in an_rows}
    anomaly_series = []
    for e in cases_over_time:
        s, c = an_by_date.get(e["date"], (None, 0))
        anomaly_series.append({"date": e["date"], "cases": e["total"], "anomaly_score": s,
                               "anomaly_count": c, "cases_flagged": e["total"] if c else None})

    # ---- environment trends
    ER = m.EnvironmentalRecord
    env_stmt = select(ER.record_date, func.avg(ER.temperature_c), func.avg(ER.humidity_pct), func.avg(ER.rainfall_mm))
    if region_id is not None:
        env_stmt = env_stmt.where(ER.region_id == region_id)
    if start is not None:
        env_stmt = env_stmt.where(ER.record_date >= start)
    if end is not None:
        env_stmt = env_stmt.where(ER.record_date <= end)
    environment = [
        {"date": d, "temperature_c": None if t is None else round(float(t), 2),
         "humidity_pct": None if h is None else round(float(h), 2),
         "rainfall_mm": None if r is None else round(float(r), 2)}
        for d, t, h, r in db.execute(env_stmt.group_by(ER.record_date).order_by(ER.record_date)).all()
    ]

    # ---- cases by region (for the regional distribution chart)
    reg_rows = db.execute(
        scoped(select(m.Region.name, func.sum(DR.reported_cases)).join(m.Region, m.Region.id == DR.region_id))
        .group_by(m.Region.name).order_by(func.sum(DR.reported_cases).desc())
    ).all()
    cases_by_region = [{"region": n, "cases": int(c)} for n, c in reg_rows]

    # ---- monthly comparison per disease
    month = func.strftime("%Y-%m", DR.record_date) if db.bind.dialect.name == "sqlite" else func.to_char(DR.record_date, "YYYY-MM")
    cmp_rows = db.execute(
        scoped(select(month, m.Disease.name, func.sum(DR.reported_cases)).join(m.Disease, m.Disease.id == DR.disease_id))
        .group_by(month, m.Disease.name).order_by(month)
    ).all()
    cmp: dict[str, dict] = {}
    for mo, name, n in cmp_rows:
        cmp.setdefault(mo, {"month": mo})[name] = int(n)

    sources = [s for (s,) in db.execute(select(DR.data_source).distinct()).all()]
    return {
        "kpis": {
            "total_regions": total_regions,
            "total_records": total_records,
            "high_risk_regions": reg_counts["HIGH"],
            "moderate_risk_regions": reg_counts["MODERATE"],
            "low_risk_regions": reg_counts["LOW"],
            "detected_anomalies": n_anomalies,
            "active_alerts": db.scalar(al_stmt) or 0,
            "unread_alerts": db.scalar(unread_stmt) or 0,
        },
        "risk_distribution_regions": [{"name": k, "value": v} for k, v in reg_counts.items()],
        "risk_distribution_series": [{"name": k, "value": v} for k, v in series_counts.items()],
        "regional_risk": sorted(levels.values(), key=lambda v: (-ORDER[v["risk_level"]], -v["risk_score"])),
        "cases_over_time": cases_over_time,
        "disease_names": sorted(disease_names),
        "anomaly_series": anomaly_series,
        "environment_trends": environment,
        "cases_by_region": cases_by_region,
        "disease_comparison_monthly": list(cmp.values()),
        "data_range": {"start": date_min, "end": date_max},
        "data_sources": [{"code": s, "label": source_label(s)} for s in sources],
        "simulated_data_in_use": "SYNTHETIC_DEMO" in sources,
        "disclaimer": KIND_NOTE,
    }
