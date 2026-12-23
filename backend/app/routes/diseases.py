from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app import models as m
from backend.app.database import get_db
from backend.app.schemas import DiseaseCreate, DiseaseOut, DiseaseUpdate

router = APIRouter(prefix="/api/diseases", tags=["Diseases"])


@router.get("", response_model=list[DiseaseOut])
def list_diseases(q: str | None = Query(None), db: Session = Depends(get_db)):
    stmt = select(m.Disease)
    if q:
        stmt = stmt.where(m.Disease.name.ilike(f"%{q.strip()}%"))
    return db.scalars(stmt.order_by(m.Disease.name)).all()


@router.post("", response_model=DiseaseOut, status_code=status.HTTP_201_CREATED)
def create_disease(body: DiseaseCreate, db: Session = Depends(get_db)):
    d = m.Disease(**body.model_dump())
    db.add(d)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, f"Disease '{body.name}' already exists.")
    return d


@router.put("/{disease_id}", response_model=DiseaseOut)
def update_disease(disease_id: int, body: DiseaseUpdate, db: Session = Depends(get_db)):
    d = db.get(m.Disease, disease_id)
    if d is None:
        raise HTTPException(404, "Disease not found.")
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(d, k, v)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Another disease already uses that name.")
    return d


@router.delete("/{disease_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_disease(disease_id: int, db: Session = Depends(get_db)):
    d = db.get(m.Disease, disease_id)
    if d is None:
        raise HTTPException(404, "Disease not found.")
    db.delete(d)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
