from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app import models as m
from backend.app.database import get_db
from backend.app.schemas import Page, RegionCreate, RegionOut, RegionUpdate
from backend.app.services import analytics

router = APIRouter(prefix="/api/regions", tags=["Regions"])


@router.get("", response_model=Page[RegionOut])
def list_regions(
    q: str | None = Query(None, description="Search by name or country"),
    country: str | None = None,
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(m.Region)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(m.Region.name.ilike(like) | m.Region.country.ilike(like))
    if country:
        stmt = stmt.where(m.Region.country == country)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(stmt.order_by(m.Region.name).limit(limit).offset(offset)).all()
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.post("", response_model=RegionOut, status_code=status.HTTP_201_CREATED)
def create_region(body: RegionCreate, db: Session = Depends(get_db)):
    region = m.Region(**body.model_dump())
    db.add(region)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, f"A region named '{body.name}' already exists.")
    return region


@router.get("/{region_id}", response_model=RegionOut)
def get_region(region_id: int, db: Session = Depends(get_db)):
    region = db.get(m.Region, region_id)
    if region is None:
        raise HTTPException(404, "Region not found.")
    return region


@router.put("/{region_id}", response_model=RegionOut)
def update_region(region_id: int, body: RegionUpdate, db: Session = Depends(get_db)):
    region = db.get(m.Region, region_id)
    if region is None:
        raise HTTPException(404, "Region not found.")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(region, k, v)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Another region already uses that name.")
    return region


@router.delete("/{region_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_region(region_id: int, db: Session = Depends(get_db)):
    region = db.get(m.Region, region_id)
    if region is None:
        raise HTTPException(404, "Region not found.")
    db.delete(region)  # records, predictions, anomalies and alerts cascade at DB level
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{region_id}/assessment")
def region_assessment(region_id: int, disease_id: int | None = None, db: Session = Depends(get_db)):
    """Regional risk assessment: estimated risk, observations, trend, anomaly status, contributors."""
    try:
        return analytics.region_assessment(db, region_id, disease_id)
    except LookupError as exc:
        raise HTTPException(404, str(exc))
