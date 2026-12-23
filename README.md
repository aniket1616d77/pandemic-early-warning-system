# AI-Based Pandemic Early Warning System

A research-oriented **decision-support prototype** for infectious-disease surveillance. It stores weekly case counts and
environmental data, flags unusual disease activity (Isolation Forest), estimates short-term outbreak risk
(Random Forest: LOW / MODERATE / HIGH), raises alerts, and presents everything in a React dashboard.

> **Read this first**
> - It does **not** diagnose disease and does **not** predict a pandemic with certainty.
> - The bundled sample data is **simulated** (every row is tagged `SYNTHETIC_DEMO`, and the UI says so). Model scores on
>   it are **not** real-world performance.
> - Risk labels are rule-derived from case-count growth; they are not epidemiological outbreak declarations.

SDG alignment: **SDG 3 - Good Health and Well-being** (target 3.d: early warning and risk management of health risks).

---

## 1. Problem statement
Outbreaks are usually noticed after case counts have already risen sharply. Surveillance staff face many regions and
diseases at once, with noisy, delayed reports. A system that highlights *where the data looks unusual* and *which regions
are trending toward higher activity* can help prioritise attention.

## 2. Objectives
1. Store and validate surveillance, environmental and regional data in a database.
2. Detect abnormal increases / decreases and unusual regional patterns (Isolation Forest).
3. Estimate a 3-level outbreak-risk category per region and disease (Random Forest, leakage-free, time-aware validation).
4. Generate configurable alerts with history and read/unread tracking.
5. Provide an interactive dashboard, dataset upload and model-performance reporting.
6. Be honest about provenance: observations, simulated data and model estimates are always labelled differently.

## 3. Existing vs proposed system
| Existing practice | This prototype |
|---|---|
| Manual review of weekly spreadsheets / bulletins | Automated screening of every region-disease series each time data changes |
| Fixed case-count thresholds | Relative signals: deviation from the series' own baseline, growth, and comparison to peer regions |
| Single-number reports | Risk class **plus** probabilities, contributing indicators and anomaly status |
| Opaque "AI" scores | Documented label rule, leakage tests, baselines, cross-validation spread, explicit limitations |

## 4. Technology stack
| Layer | Technology |
|---|---|
| Frontend | React 18, Vite, Tailwind CSS, Recharts, Axios, React Router, Lucide icons |
| Backend | Python, FastAPI, Pydantic v2, SQLAlchemy 2, Uvicorn |
| Database | **SQLite by default (via SQLAlchemy)**; any SQLAlchemy URL (e.g. PostgreSQL) via `DATABASE_URL` |
| ML | Pandas, NumPy, scikit-learn (Isolation Forest, Random Forest), Joblib, Matplotlib, Seaborn |
| Tests | pytest (+ FastAPI TestClient), Vitest |

**Database decision.** The brief asked for MongoDB with a working SQLite fallback, and also for SQLAlchemy. SQLAlchemy is a
SQL toolkit and does not talk to MongoDB, so the project uses the SQLite option the brief allows, with foreign keys,
unique constraints and cascades. It needs no installation on Windows. Because access goes through SQLAlchemy, switching to
PostgreSQL is a one-line `.env` change. A MongoDB backend is **not** implemented.

## 5. System architecture
```
React dashboard (Vite, :5173)  --/api proxy-->  FastAPI (:8000)  --SQLAlchemy-->  SQLite (pews.db)
                                                    |
                                                    +--> ml/  (preprocessing, training, prediction, Joblib models)
```
Details: [docs/architecture.md](docs/architecture.md).

## 6. Modules
| # | Module | Where |
|---|---|---|
| 1 | Data collection (CSV upload, bundled simulated sample) | `backend/app/routes/datasets.py`, `ml/datasets/` |
| 2 | Preprocessing (validation, duplicates, gaps, outliers, encoding, selection) | `ml/preprocessing/preprocess.py` |
| 3 | Exploratory analysis (cases over time, regional, seasonal, environment) | Dashboard: Overview, Surveillance, Historical Trends |
| 4 | Anomaly detection (Isolation Forest) | `ml/training/anomaly.py` |
| 5 | Risk prediction (Random Forest) | `ml/training/train_model.py`, `ml/prediction/predict.py` |
| 6 | Regional risk assessment | `GET /api/regions/{id}/assessment`, page *Regional Risk* |
| 7 | Alerts | `backend/app/services/alerts.py`, page *Alerts* |
| 8 | Dashboard (10 pages) | `frontend/src/pages/` |

## 7. Database structure
Tables (see `backend/app/models/__init__.py`): `users`, `regions`, `diseases`, `disease_records`, `environmental_records`,
`predictions`, `anomalies`, `alerts`, `datasets`, `model_metrics`, `app_settings`.
Every record has timestamps; `disease_records` is unique per (region, disease, date); deleting a region cascades to its
records, predictions, anomalies and alerts. Rows carry a `data_source` (`SYNTHETIC_DEMO`, `UPLOADED`, `MANUAL`).

## 8. Machine-learning methodology (summary)
- **Label** (looks forward, never used as a feature): mean cases over the next 2 weeks vs the trailing 8-week mean.
  Ratio >= 1.3 -> MODERATE, >= 1.8 -> HIGH, only if the future mean is >= 20 cases; otherwise LOW.
- **Features** (24, all computed from weeks <= t): cases, incidence per 100k, lags, rolling mean/std, growth, z-score vs
  baseline, trend slope, temperature / humidity / rainfall and their 4-week change, population, density, seasonality, disease.
- **Validation:** chronological split (latest 25% of weeks = test) with a 2-week embargo, plus expanding-window time-series CV.
  A unit test proves that changing future data does not change past features.
- **Alert score:** `risk_score = P(MODERATE) x 0.5 + P(HIGH)`; thresholds (default 0.30 / 0.60) are editable in the UI.
- **Anomalies:** Isolation Forest on z-score, 1-week and 4-week growth, trend slope and ratio to the peer-region median.

Details and results: [docs/ml_methodology.md](docs/ml_methodology.md).

### Latest training result (on SIMULATED data - not real-world performance)
| Metric (hold-out, 1,368 rows) | Value |
|---|---|
| Accuracy | 0.788 (majority-class baseline 0.708) |
| Precision / Recall / F1 (macro) | 0.686 / 0.678 / 0.679 (simple growth-rule baseline F1 0.549) |
| Time-series CV macro-F1 | 0.520 +/- 0.121 over 4 folds |

The wide CV spread shows the score is unstable across time windows; do not over-interpret a single test number.
Re-training gives slightly different values only if the data changes (the seed is fixed).

## 9. Installation (Windows 10/11, PowerShell)
Prerequisites: **Python 3.10+** (tick "Add to PATH"), **Node.js 18+**. Then the whole workflow is:

1. Open the folder in VS Code.
2. **Double-click `install.bat`** (first time only).
3. **Double-click `run.bat`** - it starts both servers and opens the browser.
4. Open **http://localhost:5173** (if it did not open by itself). Double-click `stop.bat` when finished.

`install.bat` checks Python/Node versions, creates `.venv`, installs `backend\requirements-dev.txt`, runs `npm install`, creates `.env`,
initialises the database (loads the simulated sample and trains the models **only if the database is empty**; existing data is never
overwritten) and verifies that the packages import. Each script pauses and shows a clear message on success or failure.
From PowerShell the same scripts are run with:

```powershell
cd Pandemic_Early_Warning_System
.\install.bat
.\run.bat
.\stop.bat
```

If PowerShell blocks scripts, run once in that window: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.

### Manual equivalent
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
cd frontend; npm install; cd ..
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m backend.app.init_db
```

## 10. Train the model
```powershell
.\train_model.bat
# or
.\.venv\Scripts\python.exe -m ml.training.train_model            # bundled simulated sample
.\.venv\Scripts\python.exe -m ml.training.train_model --data path\to\your.csv
```
Saves `risk_random_forest.joblib`, `anomaly_isolation_forest.joblib`, `metrics.json`, `confusion_matrix.png` and
`feature_importance.png` to `ml\saved_models\` (takes ~10 s). Training is optional: **the backend trains automatically on first
start** if no models exist. You can also press *Re-train on database* on the Model Performance page.

## 11. Run
```powershell
.\run.bat
```
Opens two windows. Then browse to **http://localhost:5173** (API docs: **http://127.0.0.1:8000/docs**).

### Run backend and frontend separately
```powershell
# terminal 1 (project root)
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
# terminal 2
cd frontend
npm run dev
```
On the very first backend start (empty database) it loads the simulated sample (about 5,500 records), trains both models and
runs the analysis. This takes roughly 10-30 seconds (about 12 s in a clean test); the dashboard is ready when the log says *Application startup complete*.

## 12. Test
```powershell
.\test.bat        # 74 backend/ML tests (pytest) + 8 frontend unit tests (Vitest) + production build
```
Tests use a throw-away database and restore `ml\saved_models` afterwards, so they never touch your data or trained models.

## 13. Using your own data
Upload on **Dataset Management** (CSV, max 10 MB). Required columns: `date, region, disease, reported_cases`.
Optional: `country, latitude, longitude, population, population_density, temperature_c, humidity_pct, rainfall_mm, data_source`.
The page previews the file, lists missing values, duplicates and bad rows, and stores nothing until you press **Save**. Only observed
values are stored (no imputation in the database). After saving, predictions, anomalies and alerts are refreshed.
Use weekly data (one row per region, disease and week) with at least ~10 weeks of history per series.

**Sourcing real data.** This repository does not download real data: the build environment had no access to WHO or government
portals, and nothing was fabricated to fill the gap. Suitable public sources include WHO FluNet / FluID, your national or state
surveillance bulletins (e.g. IDSP in India), and ERA5 or Open-Meteo for weather. Convert them to the CSV layout above.
After loading real data, press **Re-train on database** and treat the new metrics as the ones that matter.

## 14. API
Interactive docs at `/docs`; summary in [docs/api_documentation.md](docs/api_documentation.md). Key endpoints:
`GET /api/health`, `GET /api/dashboard/summary`, `/api/regions`, `/api/diseases`, `/api/disease-records`, `/api/predictions`,
`/api/anomalies`, `/api/alerts` (`PUT /api/alerts/{id}`), `/api/model/metrics`, `POST /api/model/train`,
`POST /api/model/predict`, `POST /api/datasets/upload`, `GET /api/datasets`.

## 15. Limitations
- Bundled data is simulated; its labels come from the same simulation, so metrics are optimistic and say nothing about real outbreaks.
- Risk labels are a growth rule, not expert-validated outbreak declarations. The model learns to anticipate *that rule*.
- Aggregated weekly counts only; no individual-level, genomic or mobility data. Mobility datasets are not integrated.
- Region-level risk is the highest risk among its diseases (a documented simplification).
- Contributing indicators are a heuristic (global importance x how unusual the value is), not SHAP explanations.
- Reporting delays, under-reporting and changes in testing are not modelled.
- SQLite is single-writer; MongoDB is not supported. No login screen (a hashed-password `users` table and endpoint exist, but
  endpoints are not protected, so run it locally or behind a gateway).
- XGBoost (optional in the brief) and external weather APIs were not implemented. The `.bat`/`.ps1` scripts were written for Windows and
  checked by careful review (CRLF line endings, quoting, escaping) but could **not be executed** in the Linux build environment; every command
  they call (pip install, init_db, uvicorn, npm, pytest, vitest, build) was run there. If a script misbehaves on your PC, the manual commands above are equivalent.

## 15b. Future scope
Real data connectors (WHO/IDSP/ERA5), expert-defined outbreak labels, calibrated probabilities, SHAP explanations, spatial
neighbour features and mobility data, nowcasting for reporting delay, authentication and roles, PostgreSQL/MongoDB deployment,
e-mail/SMS notification, and prospective evaluation against real events.

## 16. SDG 3 alignment
Supports target **3.d** (strengthen capacity for early warning, risk reduction and management of national and global health
risks) and indirectly 3.3 (end epidemics of communicable diseases) by helping analysts notice rising activity sooner and
prioritise regions for closer monitoring.

## Project structure
```
Pandemic_Early_Warning_System/
  backend/app/        main.py config.py database.py  models/ schemas/ routes/ services/ utils/
  frontend/src/       pages/ components/ layouts/ hooks/ services/ utils/
  ml/                 datasets/ preprocessing/ training/ evaluation/ prediction/ saved_models/
  sample_data/        synthetic_surveillance_sample.csv   (SIMULATED)
  docs/               project_report.md architecture.md api_documentation.md ml_methodology.md
  tests/              conftest.py test_preprocessing.py test_ml.py test_database.py test_api.py
  scripts/            stop_servers.ps1 (used by stop.bat)
  .env.example  .gitignore  install.bat  run.bat  stop.bat  train_model.bat  test.bat
```

## Configuration (`.env`)
`DATABASE_URL`, `CORS_ORIGINS`, `MAX_UPLOAD_MB`, `ALERT_HIGH_THRESHOLD`, `ALERT_MODERATE_THRESHOLD`, `AUTO_SEED`.
No secrets are hard-coded; `.env` is git-ignored. Database passwords (if you use PostgreSQL) are masked in the UI.
