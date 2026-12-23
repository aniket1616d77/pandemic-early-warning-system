# Architecture

## Overview
```
 Browser                         FastAPI app (backend/app)                          Storage
 -------                         --------------------------                         -------
 React pages  --axios /api-->    routes/  (HTTP, validation, status codes)
 (Vite proxy)                      |
                                   v
                                 services/ ingestion  pipeline  analytics  alerts  model_service  seed
                                   |            |
                                   |            +--> ml/ preprocessing -> features -> IsolationForest / RandomForest
                                   v                       ^ joblib models in ml/saved_models
                                 SQLAlchemy ORM  ------------------------------->  SQLite (pews.db)
```

## Layers
| Layer | Responsibility |
|---|---|
| `routes/` | Thin HTTP layer: parse/validate requests (Pydantic), map errors to status codes (404, 409, 413, 415, 422) |
| `services/ingestion.py` | CSV parsing, validation summary, upsert of regions, diseases, disease and environmental records |
| `services/pipeline.py` | Loads stored records -> cleans -> features -> anomaly detection + risk prediction -> stores results -> alerts |
| `services/analytics.py` | Read-side aggregates for the dashboard and the regional assessment |
| `services/alerts.py` | Alert wording and idempotent create/update of automatic alerts |
| `services/model_service.py` | Train from the database, store metrics history |
| `services/seed.py` | First-run bootstrap with the simulated sample |
| `ml/` | Framework-free ML code (usable from the CLI without the API) |

## Main data flows
**Upload:** `POST /api/datasets/upload` -> validate file (extension, content type, size, binary check) -> parse -> `inspect()` ->
`ingest_dataframe()` (clean without imputation, upsert) -> `run_pipeline()` -> response with counts and analysis summary.

**Analysis (`run_pipeline`):**
1. Load all observations from the DB (+ environmental join).
2. `clean()` re-inserts missing weeks and interpolates gaps of up to 2 weeks *in memory only*; the DB keeps observed values.
3. `build_features()` + peer-region ratio (computed on the full data, so regions can be compared).
4. Isolation Forest scores every usable row; flagged rows replace the stored anomalies for the scope.
5. Random Forest scores the latest week of every series; predictions are stored (one per series and date, replaced on re-run).
6. For each prediction an alert is created/updated if the thresholded severity is MODERATE or HIGH (an abnormal-increase flag
   raises LOW to MODERATE). Alerts are unique per (region, disease, week, AUTO) so re-running never duplicates them.

**Training:** `POST /api/model/train` trains on the DB contents, writes models + `metrics.json`, records a `model_metrics` row
(previous rows become inactive), clears the in-process model cache and re-runs the analysis.

## Provenance model
Each stored row has `data_source`. Predictions, anomalies and alerts copy the source of the data they were computed from
(`input_data_source`). API payloads mark `kind: OBSERVATION` vs `kind: MODEL_ESTIMATE`; the UI shows matching badges and a banner
whenever simulated data is in use.

## Design decisions
- **SQLite via SQLAlchemy** - zero-install on Windows, real constraints/cascades, portable to PostgreSQL by URL.
- **Observed values only in the DB** - imputation happens at analysis time, so no invented numbers are ever stored or shown as cases.
- **Dev proxy instead of CORS** - the Vite server forwards `/api`; CORS is still configured (explicit origins) for other setups.
- **Models cached in process** keyed by file modification time; re-training invalidates the cache.
- **Auto-seed on empty DB** - one command gives a working demo; set `AUTO_SEED=false` to disable.
