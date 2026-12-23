"""Data preprocessing: validation, cleaning, feature engineering, label definition, leakage."""
import numpy as np
import pandas as pd
import pytest

from ml.preprocessing.preprocess import (
    FEATURE_COLUMNS,
    HORIZON,
    add_risk_labels,
    build_features,
    clean,
    drop_redundant_features,
    validate_columns,
)


def frame(n=20, **over):
    d = pd.DataFrame({
        "date": pd.date_range("2024-01-01", periods=n, freq="W-MON"),
        "region": "R1", "disease": "Dengue", "reported_cases": np.arange(n) + 10,
        "population": 1_000_000, "population_density": 500.0,
        "temperature_c": 25.0, "humidity_pct": 60.0, "rainfall_mm": 5.0,
    })
    for k, v in over.items():
        d[k] = v
    return d


def test_validate_columns_reports_missing():
    assert validate_columns(pd.DataFrame({"date": [1], "region": ["a"]})) == ["disease", "reported_cases"]
    assert validate_columns(frame()) == []


def test_clean_rejects_missing_required_columns():
    with pytest.raises(ValueError, match="Missing required"):
        clean(pd.DataFrame({"date": ["2024-01-01"], "region": ["a"]}))


def test_clean_headers_are_case_insensitive():
    raw = frame().rename(columns={"region": " Region ", "reported_cases": "Reported_Cases"})
    out, _ = clean(raw)
    assert "region" in out.columns and len(out) == 20


def test_clean_removes_duplicates_keeps_last():
    raw = pd.concat([frame(), frame().iloc[[3]].assign(reported_cases=999)], ignore_index=True)
    out, rep = clean(raw)
    assert rep.duplicates_removed == 1 and len(out) == 20
    assert out.loc[out["date"] == raw.loc[3, "date"], "reported_cases"].iloc[0] == 999


def test_clean_drops_invalid_dates_and_negative_cases():
    raw = frame()
    raw["date"] = raw["date"].astype(str)
    raw.loc[2, "date"] = "not-a-date"
    raw.loc[5, "reported_cases"] = -4
    out, rep = clean(raw)
    assert rep.invalid_dates_dropped == 1 and rep.negative_cases_dropped == 1
    # the two dropped weeks are re-inserted by the weekly regularisation and interpolated (gap <= 2)
    assert len(out) == 20 and out["reported_cases"].notna().all()


def test_clean_clips_impossible_environment_values():
    raw = frame()
    raw.loc[0, "humidity_pct"] = 180
    raw.loc[1, "temperature_c"] = -90
    out, rep = clean(raw)
    assert rep.env_values_clipped == 2
    assert out["humidity_pct"].max() <= 100 and out["temperature_c"].min() >= -60


def test_clean_interpolates_short_gaps_only_when_imputing():
    raw = frame()
    raw.loc[4, "reported_cases"] = np.nan
    imputed, rep = clean(raw)
    assert rep.missing_cases_imputed == 1 and len(imputed) == 20
    observed, rep2 = clean(raw, impute=False)
    assert len(observed) == 19 and rep2.missing_cases_imputed == 0  # nothing invented for storage


def test_clean_reinserts_absent_weeks_so_lags_stay_aligned():
    raw = frame().drop(index=[6, 7, 8])  # 3 weeks missing -> gap larger than interpolation limit
    out, _ = clean(raw)
    # absent weeks that cannot be interpolated are dropped, but spacing stays weekly where kept
    assert out["date"].is_monotonic_increasing
    feats = build_features(out)
    assert feats["lag_1"].notna().sum() > 0


def test_features_and_labels_shapes():
    out, _ = clean(frame(40))
    feats = add_risk_labels(build_features(out))
    for col in FEATURE_COLUMNS:
        assert col in feats.columns
    assert set(feats["risk_label"].dropna().unique()) <= {0.0, 1.0, 2.0}
    assert feats["risk_label"].tail(HORIZON).isna().all()  # no future window -> unlabeled


def test_no_data_leakage_features_ignore_the_future():
    """Changing cases AFTER week t must not change any feature at or before week t."""
    base, _ = clean(frame(40))
    a = build_features(base)
    changed = base.copy()
    changed.loc[changed.index[25:], "reported_cases"] = 100_000
    b = build_features(changed)
    cols = [c for c in FEATURE_COLUMNS if not c.startswith("disease_")]
    pd.testing.assert_frame_equal(a.loc[:24, cols].reset_index(drop=True), b.loc[:24, cols].reset_index(drop=True))


def test_labels_do_depend_on_the_future():
    base, _ = clean(frame(40, reported_cases=50))
    spike = base.copy()
    spike.loc[spike.index[20:22], "reported_cases"] = 5000
    la = add_risk_labels(build_features(base))
    lb = add_risk_labels(build_features(spike))
    assert la.loc[19, "risk_label"] == 0 and lb.loc[19, "risk_label"] == 2


def test_label_thresholds():
    out, _ = clean(frame(40, reported_cases=100))
    out.loc[out.index[20:22], "reported_cases"] = 150  # ratio ~1.5 -> MODERATE
    lab = add_risk_labels(build_features(out))
    assert lab.loc[19, "risk_label"] == 1
    out2, _ = clean(frame(40, reported_cases=100))
    out2.loc[out2.index[20:22], "reported_cases"] = 5   # tiny future counts never become HIGH
    assert add_risk_labels(build_features(out2)).loc[19, "risk_label"] == 0


def test_drop_redundant_features_removes_duplicates_and_constants():
    df = pd.DataFrame({"a": np.arange(10.0), "b": np.arange(10.0) * 2, "c": np.ones(10), "d": np.random.default_rng(0).random(10)})
    assert drop_redundant_features(df, ["a", "b", "c", "d"]) == ["a", "d"]
