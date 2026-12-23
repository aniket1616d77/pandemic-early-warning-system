"""Automatic alert generation from stored predictions / anomalies.

Severity = threshold class of the model risk score (configurable), raised to at
least MODERATE when the latest week was flagged as an abnormal increase by the
Isolation Forest. LOW produces no alert (it would only add noise) but its
wording is used by the regional assessment.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import models as m

STATUS_TEXT = {
    "HIGH": "HIGH RISK ALERT: Unusual disease activity detected in the selected region.",
    "MODERATE": "MODERATE RISK: Increasing disease activity observed. Further monitoring recommended.",
    "LOW": "LOW RISK: No significant abnormal pattern detected in the available data.",
}
SYNTHETIC_NOTE = " (Based on simulated demonstration data, not real surveillance.)"
ORDER = {"LOW": 0, "MODERATE": 1, "HIGH": 2}


def alert_message(severity: str, region: str, disease: str, score: float, cases: int | None,
                  synthetic: bool, anomaly: bool) -> tuple[str, str]:
    title = f"{severity} risk - {disease} - {region}"
    parts = [STATUS_TEXT[severity]]
    detail = f"Model risk score {score:.2f}"
    if cases is not None:
        detail += f"; {cases} reported cases in the latest week"
    if anomaly:
        detail += "; the latest week was flagged as an abnormal increase"
    parts.append(detail + ". This is a statistical estimate, not a diagnosis or confirmed outbreak.")
    msg = " ".join(parts) + (SYNTHETIC_NOTE if synthetic else "")
    return title, msg


def upsert_alert(db: Session, *, region: m.Region, disease: m.Disease, severity: str, score: float,
                 as_of, cases: int | None, source_tag: str, anomaly: bool) -> tuple[m.Alert | None, str]:
    """Create (or update in place) the AUTO alert for a series/date. Returns (alert, action)."""
    if severity == "LOW":
        return None, "skipped"
    synthetic = source_tag == "SYNTHETIC_DEMO"
    title, msg = alert_message(severity, region.name, disease.name, score, cases, synthetic, anomaly)
    existing = db.scalar(
        select(m.Alert).where(
            m.Alert.region_id == region.id, m.Alert.disease_id == disease.id,
            m.Alert.as_of_date == as_of, m.Alert.source == "AUTO",
        )
    )
    if existing is None:
        a = m.Alert(region_id=region.id, disease_id=disease.id, severity=severity, title=title,
                    message=msg, risk_score=score, as_of_date=as_of, source="AUTO",
                    input_data_source=source_tag)
        db.add(a)
        return a, "created"
    if existing.severity != severity:
        existing.severity, existing.title, existing.message = severity, title, msg
        existing.risk_score = score
        existing.is_read = False
        return existing, "updated"
    existing.risk_score = score
    return existing, "unchanged"


def raise_to_at_least(severity: str, floor: str) -> str:
    return severity if ORDER[severity] >= ORDER[floor] else floor
