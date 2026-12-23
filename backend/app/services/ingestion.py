"""CSV parsing/validation and persistence of surveillance data into the database."""
from __future__ import annotations

import io
import math
from datetime import date

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import models as m
from ml.preprocessing.preprocess import REQUIRED_COLUMNS, clean

PREVIEW_ROWS = 10
EXPECTED_COLUMNS = [
    "date", "region", "disease", "reported_cases", "country", "latitude", "longitude",
    "population", "population_density", "temperature_c", "humidity_pct", "rainfall_mm", "data_source",
]


def _clean_value(v):
    if v is None:
        return None
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    if isinstance(v, pd.Timestamp):
        return v.strftime("%Y-%m-%d")
    if hasattr(v, "item"):
        return v.item()
    return v


def read_csv_bytes(content: bytes) -> pd.DataFrame:
    """Decode an uploaded CSV. Raises ValueError with a user-friendly message."""
    if not content.strip():
        raise ValueError("The uploaded file is empty.")
    last_err: Exception | None = None
    for enc in ("utf-8-sig", "latin-1"):
        try:
            df = pd.read_csv(io.BytesIO(content), encoding=enc)
            break
        except (UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
            last_err = exc
    else:
        raise ValueError(f"Could not parse the file as CSV: {last_err}")
    if df.empty:
        raise ValueError("The CSV has a header but no data rows.")
    if len(df.columns) < 2:
        raise ValueError("The file does not look like a comma-separated CSV (only one column found).")
    return df


def inspect(df: pd.DataFrame) -> dict:
    """Preview + validation summary without touching the database."""
    cols = [str(c).strip().lower() for c in df.columns]
    norm = df.copy()
    norm.columns = cols
    missing_required = [c for c in REQUIRED_COLUMNS if c not in cols]
    unknown = [c for c in cols if c not in EXPECTED_COLUMNS]
    missing_values = {c: int(v) for c, v in norm.isna().sum().items() if v > 0}

    problems: list[str] = []
    if missing_required:
        problems.append(f"Missing required column(s): {', '.join(missing_required)}")
    n_bad_dates = n_neg = 0
    if "date" in cols:
        n_bad_dates = int(pd.to_datetime(norm["date"], errors="coerce").isna().sum())
        if n_bad_dates:
            problems.append(f"{n_bad_dates} row(s) have an unparseable date and will be skipped.")
    if "reported_cases" in cols:
        cases = pd.to_numeric(norm["reported_cases"], errors="coerce")
        n_neg = int((cases < 0).sum())
        if n_neg:
            problems.append(f"{n_neg} row(s) have negative case counts and will be skipped.")
        if cases.isna().sum() > 0:
            problems.append(f"{int(cases.isna().sum())} row(s) have no usable case count and will not be stored.")
    n_dups = 0
    if all(c in cols for c in ("date", "region", "disease")):
        n_dups = int(norm.duplicated(subset=["date", "region", "disease"]).sum())
        if n_dups:
            problems.append(f"{n_dups} duplicate (date, region, disease) row(s); the last one is kept.")

    preview = [{k: _clean_value(v) for k, v in row.items()} for row in norm.head(PREVIEW_ROWS).to_dict("records")]
    return {
        "n_rows": int(len(df)),
        "n_columns": int(len(cols)),
        "columns": cols,
        "missing_required_columns": missing_required,
        "unknown_columns": unknown,
        "missing_values": missing_values,
        "invalid_dates": n_bad_dates,
        "negative_cases": n_neg,
        "duplicate_rows": n_dups,
        "problems": problems,
        "valid": not missing_required,
        "preview": preview,
    }


def _upsert_regions(db: Session, df: pd.DataFrame) -> tuple[dict[str, m.Region], int]:
    existing = {r.name: r for r in db.scalars(select(m.Region))}
    created = 0
    meta = df.groupby("region", sort=False).agg(
        country=("country", "first"), latitude=("latitude", "first"), longitude=("longitude", "first"),
        population=("population", "first"), population_density=("population_density", "first"),
    )
    for name, row in meta.iterrows():
        pop = None if pd.isna(row["population"]) else int(row["population"])
        dens = None if pd.isna(row["population_density"]) else float(row["population_density"])
        lat = None if pd.isna(row["latitude"]) else float(row["latitude"])
        lon = None if pd.isna(row["longitude"]) else float(row["longitude"])
        reg = existing.get(name)
        if reg is None:
            reg = m.Region(name=name, country=str(row["country"] or "Unknown"), latitude=lat,
                           longitude=lon, population=pop, population_density=dens)
            db.add(reg)
            existing[name] = reg
            created += 1
        else:  # only fill gaps, never overwrite curated values
            reg.population = reg.population if reg.population is not None else pop
            reg.population_density = reg.population_density if reg.population_density is not None else dens
            reg.latitude = reg.latitude if reg.latitude is not None else lat
            reg.longitude = reg.longitude if reg.longitude is not None else lon
    db.flush()
    return existing, created


def _upsert_diseases(db: Session, names: list[str]) -> tuple[dict[str, m.Disease], int]:
    existing = {d.name: d for d in db.scalars(select(m.Disease))}
    created = 0
    for n in names:
        if n not in existing:
            d = m.Disease(name=n)
            db.add(d)
            existing[n] = d
            created += 1
    db.flush()
    return existing, created


def ingest_dataframe(db: Session, raw: pd.DataFrame, dataset_id: int | None = None,
                     default_source: str = "UPLOADED") -> dict:
    """Validate, then persist a raw surveillance table. Returns counts.

    Only *observed* values are stored (no imputation). Existing records with
    the same (region, disease, date) are updated, new ones are inserted.
    """
    df, report = clean(raw, impute=False)
    if df.empty:
        raise ValueError("No valid rows remain after validation.")
    df["data_source"] = df["data_source"].replace({"UPLOADED": default_source}).fillna(default_source)

    regions, regions_created = _upsert_regions(db, df)
    diseases, diseases_created = _upsert_diseases(db, sorted(df["disease"].unique().tolist()))

    df["region_id"] = df["region"].map(lambda n: regions[n].id)
    df["disease_id"] = df["disease"].map(lambda n: diseases[n].id)
    df["record_date"] = df["date"].dt.date

    # ---- disease records
    pairs = set(zip(df["region_id"], df["disease_id"]))
    existing_ids: dict[tuple[int, int, date], int] = {}
    for rid, did in pairs:
        for rec in db.execute(
            select(m.DiseaseRecord.id, m.DiseaseRecord.record_date)
            .where(m.DiseaseRecord.region_id == rid, m.DiseaseRecord.disease_id == did)
        ):
            existing_ids[(rid, did, rec.record_date)] = rec.id

    inserts, updates = [], []
    for r in df.itertuples(index=False):
        key = (r.region_id, r.disease_id, r.record_date)
        payload = {"reported_cases": int(r.reported_cases), "data_source": r.data_source, "dataset_id": dataset_id}
        if key in existing_ids:
            updates.append({"id": existing_ids[key], **payload})
        else:
            inserts.append({"region_id": r.region_id, "disease_id": r.disease_id,
                            "record_date": r.record_date, **payload})
    if inserts:
        db.bulk_insert_mappings(m.DiseaseRecord, inserts)
    if updates:
        db.bulk_update_mappings(m.DiseaseRecord, updates)

    # ---- environmental records (one per region/date; mean across diseases)
    env_cols = ["temperature_c", "humidity_pct", "rainfall_mm"]
    env = df.groupby(["region_id", "record_date"], as_index=False).agg(
        {**{c: "mean" for c in env_cols}, "data_source": "first"}
    )
    env = env.dropna(subset=env_cols, how="all")
    env_existing = {
        (e.region_id, e.record_date): e.id
        for e in db.execute(select(m.EnvironmentalRecord.id, m.EnvironmentalRecord.region_id,
                                   m.EnvironmentalRecord.record_date)
                            .where(m.EnvironmentalRecord.region_id.in_({int(i) for i in env["region_id"].unique()})))
    }
    env_ins, env_upd = [], []
    for r in env.itertuples(index=False):
        vals = {c: (None if pd.isna(getattr(r, c)) else float(getattr(r, c))) for c in env_cols}
        key = (int(r.region_id), r.record_date)
        if key in env_existing:
            env_upd.append({"id": env_existing[key], **vals, "data_source": r.data_source})
        else:
            env_ins.append({"region_id": int(r.region_id), "record_date": r.record_date, **vals,
                            "data_source": r.data_source, "dataset_id": dataset_id})
    if env_ins:
        db.bulk_insert_mappings(m.EnvironmentalRecord, env_ins)
    if env_upd:
        db.bulk_update_mappings(m.EnvironmentalRecord, env_upd)

    db.commit()
    return {
        "rows_inserted": len(inserts),
        "rows_updated": len(updates),
        "rows_saved": len(inserts) + len(updates),
        "regions_created": regions_created,
        "diseases_created": diseases_created,
        "environmental_rows": len(env_ins) + len(env_upd),
        "report": report.to_dict(),
    }
