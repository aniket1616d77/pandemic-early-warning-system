"""Pydantic request/response schemas."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator

T = TypeVar("T")
Severity = Literal["LOW", "MODERATE", "HIGH"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int


# ---- Regions ---------------------------------------------------------------
class RegionBase(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    country: str = Field(default="Unknown", max_length=80)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    population: int | None = Field(default=None, ge=0)
    population_density: float | None = Field(default=None, ge=0)

    @field_validator("name")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("name must have at least 2 characters")
        return v


class RegionCreate(RegionBase):
    pass


class RegionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    country: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    population: int | None = Field(default=None, ge=0)
    population_density: float | None = Field(default=None, ge=0)


class RegionOut(RegionBase, ORM):
    id: int
    created_at: datetime
    updated_at: datetime


# ---- Diseases --------------------------------------------------------------
class DiseaseBase(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    category: str | None = Field(default=None, max_length=60)
    description: str | None = None


class DiseaseCreate(DiseaseBase):
    pass


class DiseaseUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    category: str | None = None
    description: str | None = None


class DiseaseOut(DiseaseBase, ORM):
    id: int
    created_at: datetime


# ---- Disease / environmental records ---------------------------------------
class DiseaseRecordCreate(BaseModel):
    region_id: int
    disease_id: int
    record_date: date
    reported_cases: int = Field(ge=0, le=100_000_000)
    data_source: str = Field(default="MANUAL", max_length=40)


class DiseaseRecordUpdate(BaseModel):
    record_date: date | None = None
    reported_cases: int | None = Field(default=None, ge=0, le=100_000_000)
    data_source: str | None = None


class DiseaseRecordOut(BaseModel):
    id: int
    region_id: int
    region_name: str
    disease_id: int
    disease_name: str
    record_date: date
    reported_cases: int
    data_source: str
    dataset_id: int | None
    created_at: datetime


class EnvironmentalRecordCreate(BaseModel):
    region_id: int
    record_date: date
    temperature_c: float | None = Field(default=None, ge=-60, le=60)
    humidity_pct: float | None = Field(default=None, ge=0, le=100)
    rainfall_mm: float | None = Field(default=None, ge=0, le=2000)
    data_source: str = Field(default="MANUAL", max_length=40)


class EnvironmentalRecordOut(BaseModel):
    id: int
    region_id: int
    region_name: str
    record_date: date
    temperature_c: float | None
    humidity_pct: float | None
    rainfall_mm: float | None
    data_source: str


# ---- Predictions / anomalies ----------------------------------------------
class PredictionOut(BaseModel):
    id: int
    region_id: int
    region_name: str
    disease_id: int
    disease_name: str
    as_of_date: date
    risk_level: Severity
    model_class: Severity
    risk_score: float
    p_low: float
    p_moderate: float
    p_high: float
    reported_cases: int | None
    contributors: list[dict[str, Any]]
    input_data_source: str
    kind: str = "MODEL_ESTIMATE"
    created_at: datetime


class PredictionRunRequest(BaseModel):
    region_id: int | None = None
    disease_id: int | None = None
    generate_alerts: bool = True


class ModelPredictRequest(BaseModel):
    region_id: int
    disease_id: int
    as_of: date | None = Field(default=None, description="Use stored data up to this date (default: latest).")
    store: bool = False


class AnomalyOut(BaseModel):
    id: int
    region_id: int
    region_name: str
    disease_id: int
    disease_name: str
    record_date: date
    anomaly_score: float
    anomaly_type: str
    observed_cases: int | None
    zscore: float | None
    growth_4w: float | None
    input_data_source: str
    created_at: datetime


# ---- Alerts ----------------------------------------------------------------
class AlertCreate(BaseModel):
    region_id: int
    disease_id: int | None = None
    severity: Severity
    title: str = Field(min_length=3, max_length=160)
    message: str = Field(min_length=3, max_length=2000)
    risk_score: float | None = Field(default=None, ge=0, le=1)


class AlertUpdate(BaseModel):
    is_read: bool | None = None
    is_resolved: bool | None = None
    severity: Severity | None = None
    message: str | None = Field(default=None, min_length=3, max_length=2000)


class AlertOut(BaseModel):
    id: int
    region_id: int
    region_name: str
    disease_id: int | None
    disease_name: str | None
    severity: Severity
    title: str
    message: str
    risk_score: float | None
    as_of_date: date | None
    is_read: bool
    is_resolved: bool
    source: str
    input_data_source: str
    created_at: datetime


# ---- Datasets --------------------------------------------------------------
class DatasetOut(ORM):
    id: int
    filename: str
    data_source: str
    n_rows: int
    n_columns: int
    n_rows_saved: int
    status: str
    uploaded_at: datetime


class DatasetDetail(DatasetOut):
    columns: list[str]
    missing_values: dict[str, int]
    validation: dict[str, Any]
    preview: list[dict[str, Any]]


# ---- Users / settings -------------------------------------------------------
class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=60, pattern=r"^[A-Za-z0-9_.-]+$")
    email: str | None = Field(default=None, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["viewer", "analyst", "admin"] = "analyst"


class UserOut(ORM):
    id: int
    username: str
    email: str | None
    role: str
    created_at: datetime


class SettingsOut(BaseModel):
    alert_high_threshold: float
    alert_moderate_threshold: float


class SettingsUpdate(BaseModel):
    alert_high_threshold: float | None = Field(default=None, gt=0, le=1)
    alert_moderate_threshold: float | None = Field(default=None, gt=0, le=1)
