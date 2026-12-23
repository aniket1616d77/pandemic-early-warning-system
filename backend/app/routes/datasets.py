from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import models as m
from backend.app.config import settings
from backend.app.database import get_db
from backend.app.schemas import DatasetDetail, DatasetOut
from backend.app.services import ingestion, pipeline, seed

router = APIRouter(prefix="/api/datasets", tags=["Datasets"])

ALLOWED_CONTENT_TYPES = {
    "text/csv", "application/csv", "application/vnd.ms-excel", "text/plain", "application/octet-stream", "",
}


async def _read_validated(file: UploadFile) -> bytes:
    name = (file.filename or "").lower()
    if not name.endswith(".csv"):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only .csv files are supported.")
    if (file.content_type or "") not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, f"Unexpected content type '{file.content_type}'.")
    limit = settings.max_upload_mb * 1024 * 1024
    content = await file.read(limit + 1)
    if len(content) > limit:
        raise HTTPException(413, f"File exceeds the {settings.max_upload_mb} MB limit.")
    if b"\x00" in content[:4096]:
        raise HTTPException(422, "The file appears to be binary, not CSV text.")
    return content


@router.get("", response_model=list[DatasetOut])
def list_datasets(db: Session = Depends(get_db)):
    return db.scalars(select(m.Dataset).order_by(m.Dataset.uploaded_at.desc(), m.Dataset.id.desc())).all()


@router.get("/{dataset_id}", response_model=DatasetDetail)
def get_dataset(dataset_id: int, db: Session = Depends(get_db)):
    ds = db.get(m.Dataset, dataset_id)
    if ds is None:
        raise HTTPException(404, "Dataset not found.")
    return ds


@router.post("/preview")
async def preview_dataset(file: UploadFile = File(...)):
    """Validate a CSV and return a preview, column check and missing-value summary. Nothing is stored."""
    content = await _read_validated(file)
    try:
        df = ingestion.read_csv_bytes(content)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    return {"filename": file.filename, **ingestion.inspect(df)}


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    file: UploadFile = File(...),
    run_analysis: bool = Query(True, description="Refresh anomalies/predictions/alerts after saving"),
    db: Session = Depends(get_db),
):
    """Validate a CSV, save its processed records to the database and register it in dataset history."""
    content = await _read_validated(file)
    try:
        df = ingestion.read_csv_bytes(content)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    info = ingestion.inspect(df)
    if not info["valid"]:
        raise HTTPException(422, "; ".join(info["problems"]) or "Validation failed.")

    ds = m.Dataset(
        filename=file.filename, data_source="UPLOADED", n_rows=info["n_rows"], n_columns=info["n_columns"],
        columns=info["columns"], missing_values=info["missing_values"],
        validation={"problems": info["problems"], "unknown_columns": info["unknown_columns"]},
        preview=info["preview"], status="processing",
    )
    db.add(ds)
    db.flush()
    try:
        res = ingestion.ingest_dataframe(db, df, dataset_id=ds.id, default_source="UPLOADED")
    except ValueError as exc:
        db.rollback()
        raise HTTPException(422, str(exc))
    ds = db.get(m.Dataset, ds.id)
    ds.n_rows_saved = res["rows_saved"]
    ds.status = "processed"
    ds.validation = {**ds.validation, "ingest": {k: v for k, v in res.items() if k != "report"},
                     "cleaning": res["report"]}
    db.commit()

    analysis = None
    if run_analysis:
        try:
            analysis = pipeline.run_pipeline(db)
        except pipeline.ModelNotTrainedError:
            analysis = {"message": "Models are not trained yet; train them to generate predictions."}
    return {"dataset": DatasetDetail.model_validate(ds), "ingest": {k: v for k, v in res.items() if k != "report"},
            "cleaning": res["report"], "analysis": analysis}


@router.post("/load-sample", status_code=status.HTTP_201_CREATED)
def load_sample(db: Session = Depends(get_db)):
    """Load the bundled SYNTHETIC demonstration data set (clearly labelled as simulated)."""
    ds = seed.load_sample_dataset(db)
    try:
        analysis = pipeline.run_pipeline(db)
    except pipeline.ModelNotTrainedError:
        analysis = None
    return {"dataset": DatasetDetail.model_validate(ds), "analysis": analysis}


@router.delete("/{dataset_id}")
def delete_dataset(dataset_id: int, delete_records: bool = Query(True), db: Session = Depends(get_db)):
    """Remove a dataset from history; by default also removes the records it contributed."""
    ds = db.get(m.Dataset, dataset_id)
    if ds is None:
        raise HTTPException(404, "Dataset not found.")
    removed = 0
    orphaned = 0
    if delete_records:
        removed = db.query(m.DiseaseRecord).filter(m.DiseaseRecord.dataset_id == dataset_id).delete()
        db.query(m.EnvironmentalRecord).filter(m.EnvironmentalRecord.dataset_id == dataset_id).delete()
        # Derived results (predictions / anomalies / auto alerts) for series that no longer have ANY
        # observation would otherwise linger and be shown as if they were backed by data.
        for model in (m.Prediction, m.Anomaly, m.Alert):
            has_data = (
                db.query(m.DiseaseRecord.id)
                .filter(m.DiseaseRecord.region_id == model.region_id, m.DiseaseRecord.disease_id == model.disease_id)
                .exists()
            )
            q = db.query(model).filter(~has_data)
            if model is m.Alert:
                q = q.filter(m.Alert.source == "AUTO")
            orphaned += q.delete(synchronize_session=False)
    db.delete(ds)
    db.commit()
    return {"deleted": dataset_id, "records_removed": removed, "derived_results_removed": orphaned,
            "note": "Re-run the analysis (Refresh) to update predictions, anomalies and alerts for the remaining data."}
