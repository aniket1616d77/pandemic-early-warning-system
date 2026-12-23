# Machine-learning methodology

## 1. Scope and honesty statement
The models are **prototypes**. With no labelled real-world outbreak data available offline, the risk labels are defined by a transparent
rule on reported case counts, and the bundled data is **simulated**. Metrics measured on it demonstrate that the pipeline works and avoids
leakage; they do **not** show that the system would detect real outbreaks.

## 2. Data
`date, region, disease, reported_cases` (weekly) plus optional population, density, temperature, humidity, rainfall.
Bundled sample (`ml/datasets/generate_sample_data.py`, seed 42): 12 regions x 3 diseases (influenza-like illness, dengue, acute
diarrhoeal disease) x 156 weeks. Counts are negative-binomial draws around seasonal baselines modulated by temperature, with 0-2 random
outbreak waves per series, about 1% missing reports, and two scripted rising waves at the end so the demo shows HIGH/MODERATE states.
Region names/populations/climate are approximate and used only for scale. Every row has `data_source = SYNTHETIC_DEMO`.

## 3. Preprocessing (`ml/preprocessing/preprocess.py`)
| Step | Implementation |
|---|---|
| Validation | required columns, header normalisation, parseable dates, numeric coercion |
| Duplicates | one row per (date, region, disease); last kept |
| Invalid values | negative counts dropped; temperature/humidity/rainfall clipped to physical limits |
| Missing values | absent weeks re-inserted; case gaps <= 2 weeks linearly interpolated; environmental/static columns forward/back filled, then median. Used for analysis only - the DB keeps observed values |
| Outliers | case spikes are the signal, so they are **not** winsorised; statistical outliers are flagged by the anomaly model instead |
| Encoding | one-hot disease; week-of-year as sin/cos |
| Normalisation | scale-free features (ratios, z-scores, per-100k); StandardScaler inside the anomaly model. Random Forest is scale-invariant |
| Selection | constant and near-duplicate (|r| > 0.98) features removed -> 24 features retained |

## 4. Risk label definition
For series *s* at week *t*:
`future = mean(cases[t+1 .. t+2])`, `baseline = mean(cases[t-7 .. t])`, `ratio = (future+1)/(baseline+1)`.
- HIGH if `ratio >= 1.8` and `future >= 20`
- MODERATE if `ratio >= 1.3` and `future >= 20`
- LOW otherwise; rows without a complete 2-week future window are unlabeled (scored, but never trained/tested on).
The minimum-count rule stops tiny counts from producing noisy "surges".

## 5. Features (24)
Current cases, incidence per 100k, lag 1/2/4, rolling mean 4/8, rolling std 8, 1- and 4-week growth, z-score vs the 8-week baseline,
4-week trend slope (normalised), temperature, humidity, rainfall, 4-week temperature and humidity change, log population, density,
week-of-year sin/cos, disease indicators. **All use weeks <= t.** `tests/test_preprocessing.py::test_no_data_leakage_features_ignore_the_future`
overwrites all data after week 25 with extreme values and asserts that every feature up to week 24 is unchanged.

## 6. Random Forest classifier (`ml/training/train_model.py`)
300 trees, max depth 12, min leaf 3, `class_weight="balanced_subsample"`, fixed seed. Hyper-parameters are fixed (no tuning on the test set).

**Validation**
- Chronological hold-out: latest 25% of dates are the test set; a 2-week **embargo** is removed from the end of training so no label window overlaps testing.
- Expanding-window time-series CV (4 folds) on the training period, also with the gap.
- Baselines reported: majority class (accuracy) and a plain 4-week-growth rule (macro-F1).
- The deployed model is re-fit on all labelled rows; reported metrics come from the hold-out run.

**Latest results (simulated data)**
| | LOW | MODERATE | HIGH |
|---|---|---|---|
| Precision | 0.906 | 0.481 | 0.672 |
| Recall | 0.874 | 0.581 | 0.577 |
| F1 | 0.890 | 0.526 | 0.621 |
| Support | 968 | 258 | 142 |

Accuracy 0.788 (majority baseline 0.708), macro-F1 0.679 (growth-rule baseline 0.549), CV macro-F1 0.520 +/- 0.121 (folds 0.35 / 0.67 / 0.59 / 0.47).
Confusion matrix (rows actual LOW/MOD/HIGH): `[[846,115,7],[75,150,33],[13,47,82]]`. Errors are mostly adjacent classes (LOW<->MODERATE).

**Uncertainty.** The class probabilities are raw Random Forest vote shares and are not calibrated. The large CV spread shows performance depends strongly on
the period tested. The MODERATE class is the weakest. A single run on one simulated data set cannot support claims about real surveillance.

## 7. Risk score and alerts
`risk_score = 0.5 x P(MODERATE) + 1.0 x P(HIGH)` in [0,1]. Defaults: >= 0.60 HIGH, >= 0.30 MODERATE (configurable). Checked on the simulated hold-out
with a model fitted on the training period only: the defaults give macro-F1 0.677 against the labels (plain argmax: 0.679; thresholds 0.50/0.25: 0.625; 0.45/0.20: 0.590),
so they cost almost nothing versus argmax while giving an ordinal score. Recalibrate on real data. (The deployed model is re-fitted on all labelled rows, so scoring
the hold-out with it would be optimistic and is not used for any reported number.)
Alerts use the thresholded level; an Isolation Forest "abnormal increase" flag raises LOW to MODERATE. Alert text is deliberately cautious and always
states that it is an estimate, not a diagnosis.

## 8. Isolation Forest anomaly detection (`ml/training/anomaly.py`)
Features: z-score vs the 8-week baseline, 1- and 4-week growth, trend slope, log ratio of the region's incidence to the median of all regions for the
same disease and week. 300 trees, contamination 3% (about 3% of series-weeks flagged by construction). Scores are `-score_samples` min-max scaled to
[0,1]. A flag is `ABNORMAL_INCREASE` if z-score > 0 and 4-week growth > 0, else `ABNORMAL_DECREASE` (which can mean a real decline or a reporting drop).
Tests inject a spike into an otherwise stable series and check it is flagged, and that a flat series is not.
Note that contamination fixes the flag rate, so the *count* of anomalies is not itself evidence of more outbreaks.

## 9. Explanations
"Contributing indicators" = features ranked by (global Random Forest importance) x (|z-score| of this series' value vs the training mean). It is a
heuristic that says which important features look unusual here; it is not a causal or SHAP explanation.

## 10. Reproducing
`python -m ml.training.train_model` (CLI) or **Re-train on database** in the UI. Fixed seeds make results repeatable on the same data.
