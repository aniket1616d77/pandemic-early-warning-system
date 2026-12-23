# API documentation

Base URL: `http://127.0.0.1:8000`. Interactive Swagger UI: `/docs`; OpenAPI JSON: `/openapi.json`. All routes are under `/api`.

## Conventions
- JSON in/out. Lists are paged as `{ "items": [...], "total": n, "limit": n, "offset": n }`.
- Errors: `{"detail": "message"}`; validation errors (422): `{"detail": "Validation failed.", "errors": [{"field", "message"}]}`.
- Status codes: 200/201/204 success, 404 not found, 409 duplicate, 413 file too large, 415 unsupported file type, 422 invalid input, 500 server error (generic message; details only in the server log).
- Results carry `kind` (`OBSERVATION` / `MODEL_ESTIMATE`) and `input_data_source` so clients can distinguish simulated, uploaded and model-generated values.

## System
| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | API + database status, record counts, whether models exist |
| GET | `/api/system/info` | Versions, table counts, redacted DB URL, thresholds, limitations |
| GET / PUT | `/api/settings` | Alert thresholds `alert_high_threshold`, `alert_moderate_threshold` (must satisfy 0 < moderate < high <= 1) |
| GET | `/api/dashboard/summary` | KPIs and all chart series. Query: `region_id, disease_id, start, end` |

## Regions and diseases
| Method | Path | Notes |
|---|---|---|
| GET | `/api/regions` | `q, country, limit, offset` |
| POST | `/api/regions` | `name` (2-120), `country, latitude(-90..90), longitude(-180..180), population, population_density` -> 201 / 409 |
| GET / PUT / DELETE | `/api/regions/{id}` | DELETE cascades to its records, predictions, anomalies, alerts |
| GET | `/api/regions/{id}/assessment` | Regional risk assessment (`disease_id` optional): overall level, per-disease latest observation, prediction with contributors, anomaly status, trend, environment, last data update |
| GET / POST | `/api/diseases` | `q` filter; POST `name, category, description` |
| PUT / DELETE | `/api/diseases/{id}` | |

## Records
| Method | Path | Notes |
|---|---|---|
| GET | `/api/disease-records` | `region_id, disease_id, start, end, q, data_source, order, limit(<=5000), offset` |
| POST | `/api/disease-records` | `region_id, disease_id, record_date, reported_cases>=0` -> 409 if that week exists |
| PUT / DELETE | `/api/disease-records/{id}` | |
| GET / POST | `/api/environmental-records` | temperature -60..60, humidity 0..100, rainfall 0..2000 |

## Predictions, anomalies, model
| Method | Path | Description |
|---|---|---|
| GET | `/api/predictions` | Latest per series by default (`latest_only=false` for history). Filters: `region_id, disease_id, risk_level, q`. Sorted by risk score |
| POST | `/api/predictions` | Compute and **store** predictions (+ alerts if `generate_alerts`) for the whole DB or one region/disease |
| POST | `/api/analysis/run` | Same pipeline, used by the dashboard Refresh/Re-run buttons |
| GET | `/api/anomalies` | `region_id, disease_id, anomaly_type, start, end, min_score, q` |
| POST | `/api/anomalies/detect` | Re-run Isolation Forest (shares the pipeline) |
| GET | `/api/model/metrics` | `{trained, latest: {metrics, feature_importance, label_definition, disclaimer, ...}, history[]}` |
| POST | `/api/model/train` | Train on the DB, store metrics, refresh results. 422 if no data |
| POST | `/api/model/predict` | Ad-hoc estimate `{region_id, disease_id, as_of?, store?}`. 404 unknown/no data, 422 not enough history, 409 models missing |

Prediction object: `risk_level` (thresholded score), `model_class` (argmax of probabilities), `risk_score`, `p_low`, `p_moderate`, `p_high`,
`reported_cases`, `contributors[]`, `as_of_date`, `kind`, `input_data_source`.

## Alerts
| Method | Path | Description |
|---|---|---|
| GET | `/api/alerts` | `severity, is_read, is_resolved, region_id, disease_id, q, limit, offset` (newest first) |
| POST | `/api/alerts` | Manual alert `{region_id, disease_id?, severity, title, message}` |
| PUT | `/api/alerts/{id}` | Update `is_read, is_resolved, severity, message` |
| POST | `/api/alerts/mark-all-read` | |
| DELETE | `/api/alerts/{id}` | |

## Datasets
| Method | Path | Description |
|---|---|---|
| GET | `/api/datasets` | Upload history |
| GET | `/api/datasets/{id}` | Columns, missing values, validation notes, preview rows |
| POST | `/api/datasets/preview` | Multipart `file`. Validates and previews; **stores nothing** |
| POST | `/api/datasets/upload` | Multipart `file`; `run_analysis=true` by default. Saves processed records and refreshes results |
| POST | `/api/datasets/load-sample` | Loads the bundled **simulated** data set |
| DELETE | `/api/datasets/{id}` | Removes the dataset, the records it contributed (`delete_records=true`) and derived results for series left without data |

Upload checks: `.csv` extension, content type, size (`MAX_UPLOAD_MB`), no binary content, required columns, parseable dates,
non-negative counts, duplicates (last kept).

## Users
`POST /api/users` (password >= 8 chars, stored as salted PBKDF2-HMAC-SHA256; hashes are never returned) and `GET /api/users`.
There is no login or token check on other endpoints: this is a local prototype.
