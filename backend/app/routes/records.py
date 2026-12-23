from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app import models as m
from backend.app.database import get_db
from backend.app.schemas import (
    DiseaseRecordCreate,
    DiseaseRecordOut,
    DiseaseRecordUpdate,
    EnvironmentalRecordCreate,
    EnvironmentalRecordOut,
    Page,
)
from backend.app.utils import serializers as ser

router = APIRouter(prefix="/api", tags=["Records"])


@router.get("/disease-records", response_model=Page[DiseaseRecordOut])
def list_disease_records(
    region_id: int | None = None,
    disease_id: int | None = None,
    start: date | None = None,
    end: date | None = None,
    q: str | None = Query(None, description="Search region or disease name"),
    data_source: str | None = None,
    order: str = Query("desc", pattern="^(asc|desc)$"),
    limit: int = Query(100, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(m.DiseaseRecord).join(m.Region).join(m.Disease)
    if region_id is not None:
        stmt = stmt.where(m.DiseaseRecord.region_id == region_id)
    if disease_id is not None:
        stmt = stmt.where(m.DiseaseRecord.disease_id == disease_id)
    if start:
        stmt = stmt.where(m.DiseaseRecord.record_date >= start)
    if end:
        stmt = stmt.where(m.DiseaseRecord.record_date <= end)
    if data_source:
        stmt = stmt.where(m.DiseaseRecord.data_source == data_source)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(m.Region.name.ilike(like) | m.Disease.name.ilike(like))
    total = db.scalar(select(func.count()).select_from(stmt.with_only_columns(m.DiseaseRecord.id).subquery())) or 0
    col = m.DiseaseRecord.record_date
    stmt = stmt.order_by(col.desc() if order == "desc" else col.asc(), m.DiseaseRecord.id).limit(limit).offset(offset)
    items = [ser.disease_record(r) for r in db.scalars(stmt).unique()]
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.post("/disease-records", response_model=DiseaseRecordOut, status_code=status.HTTP_201_CREATED)
def create_disease_record(body: DiseaseRecordCreate, db: Session = Depends(get_db)):
    if db.get(m.Region, body.region_id) is None:
        raise HTTPException(404, "Region not found.")
    if db.get(m.Disease, body.disease_id) is None:
        raise HTTPException(404, "Disease not found.")
    rec = m.DiseaseRecord(**body.model_dump())
    db.add(rec)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "A record for this region, disease and date already exists. Use PUT to change it.")
    db.refresh(rec)
    return ser.disease_record(rec)


@router.put("/disease-records/{record_id}", response_model=DiseaseRecordOut)
def update_disease_record(record_id: int, body: DiseaseRecordUpdate, db: Session = Depends(get_db)):
    rec = db.get(m.DiseaseRecord, record_id)
    if rec is None:
        raise HTTPException(404, "Record not found.")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(rec, k, v)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Another record already exists for that date.")
    return ser.disease_record(rec)


@router.delete("/disease-records/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_disease_record(record_id: int, db: Session = Depends(get_db)):
    rec = db.get(m.DiseaseRecord, record_id)
    if rec is None:
        raise HTTPException(404, "Record not found.")
    db.delete(rec)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/environmental-records", response_model=Page[EnvironmentalRecordOut])
def list_environmental_records(
    region_id: int | None = None,
    start: date | None = None,
    end: date | None = None,
    limit: int = Query(100, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(m.EnvironmentalRecord)
    if region_id is not None:
        stmt = stmt.where(m.EnvironmentalRecord.region_id == region_id)
    if start:
        stmt = stmt.where(m.EnvironmentalRecord.record_date >= start)
    if end:
        stmt = stmt.where(m.EnvironmentalRecord.record_date <= end)
    total = db.scalar(select(func.count()).select_from(stmt.with_only_columns(m.EnvironmentalRecord.id).subquery())) or 0
    stmt = stmt.order_by(m.EnvironmentalRecord.record_date.desc()).limit(limit).offset(offset)
    return {"items": [ser.env_record(r) for r in db.scalars(stmt).unique()], "total": total,
            "limit": limit, "offset": offset}


@router.post("/environmental-records", response_model=EnvironmentalRecordOut, status_code=status.HTTP_201_CREATED)
def create_environmental_record(body: EnvironmentalRecordCreate, db: Session = Depends(get_db)):
    if db.get(m.Region, body.region_id) is None:
        raise HTTPException(404, "Region not found.")
    rec = m.EnvironmentalRecord(**body.model_dump())
    db.add(rec)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An environmental record for this region and date already exists.")
    db.refresh(rec)
    return ser.env_record(rec)
