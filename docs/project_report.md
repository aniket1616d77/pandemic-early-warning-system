# AI-Based Pandemic Early Warning System: Project Report

B.Tech (AI & Data Science) final-year project. Research-oriented decision-support prototype. SDG 3 - Good Health and Well-being.

## Abstract
Infectious-disease outbreaks are often recognised only after case counts have risen steeply. This project builds an end-to-end prototype that
screens weekly surveillance data from many regions and diseases, flags unusual activity with an Isolation Forest, estimates short-term outbreak risk
(LOW / MODERATE / HIGH) with a Random Forest, and surfaces results through alerts and an interactive dashboard backed by a relational database.
The evaluation protocol is deliberately conservative: forward-looking labels are kept strictly separate from features, validation is chronological with an
embargo, simple baselines are reported, and all results on the bundled **simulated** data are labelled as such. The system is a monitoring aid; it
does not diagnose disease and does not predict pandemics.

## 1. Introduction and motivation
Public-health teams monitor many diseases across many districts. Fixed thresholds on raw counts ignore size, seasonality and local baselines. Machine
learning can add relative, multi-signal screening, but only if it is evaluated without leakage and communicated honestly. SDG target 3.d (early warning and
risk management) motivates the work.

## 2. Problem statement
Given weekly reported cases and environmental context per region and disease, (a) identify weeks whose behaviour is unusual, and (b) estimate whether
activity over the next two weeks is likely to be materially above the recent baseline, then present both clearly to an analyst.

## 3. Objectives
See README section 2. In short: validated storage, anomaly detection, time-aware risk classification, configurable alerts, a transparent dashboard,
dataset upload, reproducible training and tests.

## 4. Literature context (background, not a systematic review)
Syndromic surveillance and aberration detection (e.g. CDC EARS, Farrington-style methods) flag counts exceeding seasonal baselines. Isolation Forest
(Liu, Ting, Zhou, 2008) isolates anomalies by random partitioning and needs no labels. Random Forests (Breiman, 2001) are robust tabular classifiers.
Digital and environmental signals (temperature, humidity, rainfall) are known drivers for vector- and water-borne disease. Open platforms such as
WHO FluNet and national bulletins provide the real data this prototype is designed to ingest. References should be verified and cited formally in the final submission.

## 5. Existing vs proposed system
See README section 3.

## 6. System design
Three-tier: React dashboard, FastAPI service layer, SQLite (SQLAlchemy) store, plus a separate `ml/` package used by both the CLI and the API.
See [architecture.md](architecture.md) for flows and design decisions, and [api_documentation.md](api_documentation.md) for endpoints.

### Database
Eleven tables; key integrity rules: unique (region, disease, date) records, unique region and disease names, cascading deletes, `data_source`
provenance on every observation and derived result, timestamps everywhere.

## 7. Methodology
Full detail in [ml_methodology.md](ml_methodology.md): preprocessing, label rule, 24 leakage-free features, Random Forest with chronological validation,
Isolation Forest, risk score and alert thresholds, explanations.

## 8. Implementation
- Backend: 7 route modules, 7 services; 42 operations over 28 paths covering CRUD, filtering, uploads, analysis, training, alerts and settings.
- Frontend: 10 pages (Overview, Disease Surveillance, Regional Risk, AI Predictions, Anomaly Detection, Historical Trends, Alerts, Dataset Management, Model
  Performance, System Information), global search, region/disease/date filters, refresh, loading/error/empty states, responsive layout.
- Every dashboard figure is computed from database queries; nothing is hard-coded.

## 9. Results
### 9.1 Model results (simulated data; hold-out 2024-03-25 to 2024-12-09, 1,368 rows)
| Metric | Value |
|---|---|
| Accuracy | 0.788 (majority baseline 0.708) |
| Macro precision / recall / F1 | 0.686 / 0.678 / 0.679 |
| Growth-rule baseline macro-F1 | 0.549 |
| Time-series CV macro-F1 | 0.520 +/- 0.121 |
Per class F1: LOW 0.890, MODERATE 0.526, HIGH 0.621. Confusion matrix `[[846,115,7],[75,150,33],[13,47,82]]`.
Most important features: deviation from baseline (z-score), 4-week growth, incidence per 100k, trend slope, seasonality, temperature.

**Interpretation.** The model beats both baselines on the simulated hold-out, but the margin over the majority class is modest and the CV spread is large.
Because the simulation and the label rule share the same growth dynamics, high scores here are expected and say little about real data.

### 9.2 Anomaly detection
165 of 5,472 scored series-weeks flagged (contamination 3%); 122 abnormal increases, 43 abnormal decreases. Unit tests confirm an injected spike is flagged
and a flat series is not.

### 9.3 System validation
74 automated backend/ML tests and 8 frontend unit tests pass. A headless-browser run exercised all 10 pages (no console errors), CSV upload with preview and
rejection of an invalid file, filters, search, alert read-state, dataset deletion, and phone-width layout. Details below.

## 10. Testing summary
| Area | Tests |
|---|---|
| Preprocessing, labels, **leakage** | 13 |
| ML training, prediction, anomaly detection | 13 |
| Database constraints, cascades, ingestion, password hashing, config paths | 11 |
| REST API (CRUD, validation, uploads, dashboard consistency, alerts, thresholds, model) | 37 |
| Frontend unit (formatters, error messages, provenance badges) | 8 |
Dashboard-vs-database consistency tests assert that KPI totals equal what the list endpoints return.

## 11. Ethical considerations
- No diagnosis, no individual data; aggregated counts only.
- Alert wording is cautious and states it is an estimate; simulated data is bannered on every page it appears.
- False alarms cost attention and false reassurance costs more; thresholds are editable and class probabilities are exposed.
- Real deployment would need expert-validated labels, governance, and evaluation against reporting delay and under-reporting.

## 12. Limitations
See README section 15. The most important: simulated data, rule-derived labels, aggregated weekly counts only, uncalibrated probabilities,
heuristic explanations, no authentication, SQLite rather than MongoDB.

## 13. Future scope
Real-data connectors, expert labels, calibration, SHAP, spatial/mobility features, nowcasting, authentication, PostgreSQL/MongoDB, notifications, prospective validation.

## 14. Conclusion
The prototype delivers a working, tested, end-to-end screening and alerting pipeline with honest provenance labelling and leakage-aware evaluation.
Its real-world value depends on replacing the simulated data with validated surveillance data and expert-defined outbreak labels.

## Viva preparation: likely questions
1. *Why can't you claim the model predicts outbreaks?* The labels are a growth rule on simulated data; the model learns that rule.
2. *How did you avoid leakage?* Features use only past weeks (tested), labels look forward, chronological split with embargo, no tuning on the test set.
3. *Why Isolation Forest?* Unlabeled, handles multi-signal relative features, cheap to retrain; contamination fixes the flag rate, which is a known caveat.
4. *Why SQLite, not MongoDB?* SQLAlchemy is relational; SQLite is zero-install and portable to PostgreSQL. MongoDB is future work.
5. *What does the CV spread (+/- 0.12) tell you?* Performance varies a lot across time windows; do not trust a single score.
6. *What would you do with real data?* Load via CSV, define labels with epidemiologists, retrain, recalibrate thresholds, evaluate prospectively.
