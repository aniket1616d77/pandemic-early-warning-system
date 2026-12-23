"""Runtime-configurable alert thresholds (persisted in the DB, defaulting to .env)."""
from __future__ import annotations

from sqlalchemy.orm import Session

from backend.app import models as m
from backend.app.config import settings


def get_thresholds(db: Session) -> dict[str, float]:
    out = {
        "alert_high_threshold": settings.alert_high_threshold,
        "alert_moderate_threshold": settings.alert_moderate_threshold,
    }
    for key in out:
        row = db.get(m.AppSetting, key)
        if row is not None:
            try:
                out[key] = float(row.value)
            except ValueError:
                pass
    return out


def set_thresholds(db: Session, high: float | None, moderate: float | None) -> dict[str, float]:
    cur = get_thresholds(db)
    new_high = cur["alert_high_threshold"] if high is None else high
    new_mod = cur["alert_moderate_threshold"] if moderate is None else moderate
    if not 0 < new_mod < new_high <= 1:
        raise ValueError("Thresholds must satisfy 0 < moderate < high <= 1.")
    for key, val in (("alert_high_threshold", new_high), ("alert_moderate_threshold", new_mod)):
        row = db.get(m.AppSetting, key)
        if row is None:
            db.add(m.AppSetting(key=key, value=str(val)))
        else:
            row.value = str(val)
    db.commit()
    return get_thresholds(db)
