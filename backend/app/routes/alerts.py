from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from backend.app import models as m
from backend.app.database import get_db
from backend.app.schemas import AlertCreate, AlertOut, AlertUpdate, Page
from backend.app.utils import serializers as ser

router = APIRouter(prefix="/api/alerts", tags=["Alerts"])


@router.get("", response_model=Page[AlertOut])
def list_alerts(
    severity: str | None = Query(None, pattern="^(LOW|MODERATE|HIGH)$"),
    is_read: bool | None = None,
    is_resolved: bool | None = None,
    region_id: int | None = None,
    disease_id: int | None = None,
    q: str | None = None,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(m.Alert).join(m.Region)
    if severity:
        stmt = stmt.where(m.Alert.severity == severity)
    if is_read is not None:
        stmt = stmt.where(m.Alert.is_read.is_(is_read))
    if is_resolved is not None:
        stmt = stmt.where(m.Alert.is_resolved.is_(is_resolved))
    if region_id is not None:
        stmt = stmt.where(m.Alert.region_id == region_id)
    if disease_id is not None:
        stmt = stmt.where(m.Alert.disease_id == disease_id)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(m.Alert.title.ilike(like) | m.Alert.message.ilike(like) | m.Region.name.ilike(like))
    total = db.scalar(select(func.count()).select_from(stmt.with_only_columns(m.Alert.id).subquery())) or 0
    stmt = stmt.order_by(m.Alert.created_at.desc(), m.Alert.id.desc()).limit(limit).offset(offset)
    return {"items": [ser.alert(a) for a in db.scalars(stmt).unique()], "total": total,
            "limit": limit, "offset": offset}


@router.post("", response_model=AlertOut, status_code=status.HTTP_201_CREATED)
def create_alert(body: AlertCreate, db: Session = Depends(get_db)):
    if db.get(m.Region, body.region_id) is None:
        raise HTTPException(404, "Region not found.")
    if body.disease_id is not None and db.get(m.Disease, body.disease_id) is None:
        raise HTTPException(404, "Disease not found.")
    a = m.Alert(**body.model_dump(), source="MANUAL", input_data_source="MANUAL")
    db.add(a)
    db.commit()
    db.refresh(a)
    return ser.alert(a)


@router.post("/mark-all-read")
def mark_all_read(db: Session = Depends(get_db)):
    res = db.execute(update(m.Alert).where(m.Alert.is_read.is_(False)).values(is_read=True))
    db.commit()
    return {"updated": res.rowcount}


@router.put("/{alert_id}", response_model=AlertOut)
def update_alert(alert_id: int, body: AlertUpdate, db: Session = Depends(get_db)):
    a = db.get(m.Alert, alert_id)
    if a is None:
        raise HTTPException(404, "Alert not found.")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(a, k, v)
    db.commit()
    db.refresh(a)
    return ser.alert(a)


@router.delete("/{alert_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_alert(alert_id: int, db: Session = Depends(get_db)):
    a = db.get(m.Alert, alert_id)
    if a is None:
        raise HTTPException(404, "Alert not found.")
    db.delete(a)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
