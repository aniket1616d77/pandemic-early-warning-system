"""Database layer: ORM CRUD, constraints, cascades, ingestion (insert/upsert), security helpers."""
from datetime import date

import pandas as pd
import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from backend.app import models as m
from backend.app.database import SessionLocal
from backend.app.services import ingestion
from backend.app.utils.security import hash_password, verify_password


@pytest.fixture()
def db(client):  # client fixture creates the tables
    s = SessionLocal()
    yield s
    s.rollback()
    s.close()


def test_region_crud_and_timestamps(db):
    r = m.Region(name="DB Test Region", country="X", population=10)
    db.add(r)
    db.commit()
    assert r.id and r.created_at and r.updated_at
    r.population = 20
    db.commit()
    assert db.get(m.Region, r.id).population == 20
    db.delete(r)
    db.commit()
    assert db.get(m.Region, r.id) is None


def test_unique_region_name(db):
    db.add(m.Region(name="Dup Region"))
    db.commit()
    db.add(m.Region(name="Dup Region"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    db.query(m.Region).filter_by(name="Dup Region").delete()
    db.commit()


def test_deleting_region_cascades_to_records_and_alerts(db):
    r = m.Region(name="Cascade Region")
    d = m.Disease(name="Cascade Disease")
    db.add_all([r, d])
    db.commit()
    db.add(m.DiseaseRecord(region_id=r.id, disease_id=d.id, record_date=date(2024, 1, 1), reported_cases=5))
    db.add(m.Alert(region_id=r.id, severity="LOW", title="t", message="m"))
    db.commit()
    db.delete(r)
    db.commit()
    assert db.scalar(select(func.count(m.DiseaseRecord.id)).where(m.DiseaseRecord.region_id == r.id)) == 0
    assert db.scalar(select(func.count(m.Alert.id)).where(m.Alert.region_id == r.id)) == 0
    db.delete(d)
    db.commit()


def test_unique_record_per_region_disease_date(db):
    r, d = m.Region(name="Uniq R"), m.Disease(name="Uniq D")
    db.add_all([r, d])
    db.commit()
    db.add(m.DiseaseRecord(region_id=r.id, disease_id=d.id, record_date=date(2024, 1, 1), reported_cases=1))
    db.commit()
    db.add(m.DiseaseRecord(region_id=r.id, disease_id=d.id, record_date=date(2024, 1, 1), reported_cases=2))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    db.delete(db.get(m.Region, r.id))
    db.delete(db.get(m.Disease, d.id))
    db.commit()


def _raw(cases=(10, 20, 30), region="Ing Region"):
    return pd.DataFrame({
        "date": ["2024-01-01", "2024-01-08", "2024-01-15"], "region": region, "disease": "Ing Disease",
        "reported_cases": cases, "population": 1000, "temperature_c": [20.0, 21.0, 22.0],
        "humidity_pct": 50.0, "rainfall_mm": 1.0,
    })


def test_ingest_inserts_then_upserts_without_duplicates(db):
    first = ingestion.ingest_dataframe(db, _raw(), default_source="UPLOADED")
    assert first["rows_inserted"] == 3 and first["rows_updated"] == 0 and first["regions_created"] == 1
    second = ingestion.ingest_dataframe(db, _raw(cases=(11, 21, 31)), default_source="UPLOADED")
    assert second["rows_inserted"] == 0 and second["rows_updated"] == 3
    reg = db.scalar(select(m.Region).where(m.Region.name == "Ing Region"))
    cases = sorted(c for (c,) in db.execute(select(m.DiseaseRecord.reported_cases).where(m.DiseaseRecord.region_id == reg.id)))
    assert cases == [11, 21, 31]
    assert db.scalar(select(func.count(m.EnvironmentalRecord.id)).where(m.EnvironmentalRecord.region_id == reg.id)) == 3
    assert {r.data_source for r in db.scalars(select(m.DiseaseRecord).where(m.DiseaseRecord.region_id == reg.id)).unique()} == {"UPLOADED"}
    db.delete(reg)
    db.commit()


def test_ingest_does_not_store_missing_case_counts(db):
    raw = _raw(cases=(10, None, 30), region="Gap Region")
    res = ingestion.ingest_dataframe(db, raw)
    assert res["rows_saved"] == 2  # nothing is invented
    db.delete(db.scalar(select(m.Region).where(m.Region.name == "Gap Region")))
    db.commit()


def test_ingest_rejects_empty_after_validation(db):
    bad = _raw(cases=(-1, -2, -3), region="Neg Region")
    with pytest.raises(ValueError):
        ingestion.ingest_dataframe(db, bad)


def test_inspect_reports_problems():
    raw = pd.DataFrame({"date": ["2024-01-01", "bad"], "region": ["a", "a"], "disease": ["d", "d"],
                        "reported_cases": [1, -5], "extra": [1, 2]})
    info = ingestion.inspect(raw)
    assert info["valid"] and info["invalid_dates"] == 1 and info["negative_cases"] == 1
    assert info["unknown_columns"] == ["extra"]
    assert ingestion.inspect(pd.DataFrame({"date": [1], "region": ["a"]}))["valid"] is False


def test_read_csv_bytes_errors():
    with pytest.raises(ValueError, match="empty"):
        ingestion.read_csv_bytes(b"   ")
    with pytest.raises(ValueError, match="no data rows"):
        ingestion.read_csv_bytes(b"date,region,disease,reported_cases\n")
    with pytest.raises(ValueError, match="comma-separated"):
        ingestion.read_csv_bytes(b"justonecolumn\n1\n2\n")


def test_password_hashing():
    h = hash_password("S3cret-pass!")
    assert "S3cret" not in h and h != hash_password("S3cret-pass!")  # salted
    assert verify_password("S3cret-pass!", h) and not verify_password("wrong", h)
    assert not verify_password("x", "garbage")


def test_relative_sqlite_path_is_anchored_to_project_root(monkeypatch, tmp_path):
    """Starting the server from another folder must not create a second, empty database."""
    from backend.app.config import PROJECT_ROOT, Settings

    monkeypatch.chdir(tmp_path)
    s = Settings(database_url="sqlite:///./pews.db")
    assert s.database_url == f"sqlite:///{(PROJECT_ROOT / 'pews.db').as_posix()}"
    assert Settings(database_url="sqlite:///:memory:").database_url == "sqlite:///:memory:"
    absolute = f"sqlite:///{(tmp_path / 'x.db').as_posix()}"
    assert Settings(database_url=absolute).database_url == absolute
    assert Settings(database_url="postgresql+psycopg2://u:p@h/db").database_url.startswith("postgresql")
