"""Risk model training/prediction and Isolation Forest anomaly detection."""
import numpy as np
import pandas as pd
import pytest

from ml.prediction.predict import load_bundle, predict_raw, score_to_label
from ml.preprocessing.preprocess import HORIZON, prepare_modelling_frame
from ml.training.anomaly import ANOMALY_FEATURES, add_peer_ratio, detect, train_anomaly_model
from ml.training.train_model import chronological_split, train


@pytest.fixture(scope="module")
def trained(small_raw, tmp_path_factory):
    d = tmp_path_factory.mktemp("models")
    return train(raw=small_raw, save=True, model_dir=d), d


def test_training_returns_documented_metrics(trained):
    res, d = trained
    m = res["metrics"]
    for k in ("accuracy", "precision_macro", "recall_macro", "f1_macro", "confusion_matrix", "per_class"):
        assert k in m
    assert 0 <= m["accuracy"] <= 1 and np.array(m["confusion_matrix"]).shape == (3, 3)
    assert sum(map(sum, m["confusion_matrix"])) == res["n_test"]
    assert (d / "risk_random_forest.joblib").exists() and (d / "metrics.json").exists()
    assert (d / "anomaly_isolation_forest.joblib").exists() and (d / "confusion_matrix.png").exists()


def test_simulated_data_is_flagged_as_not_real_performance(trained):
    res, _ = trained
    assert res["synthetic_only"] is True and "SYNTHETIC" in res["disclaimer"]
    assert res["data_provenance"] == ["SYNTHETIC_DEMO"]


def test_split_is_chronological_with_embargo(small_raw):
    frame, _ = prepare_modelling_frame(small_raw)
    lab = frame.dropna(subset=["risk_label", "lag_4", "roll_std_8"])
    tr, te, cutoff = chronological_split(lab)
    assert tr["date"].max() < te["date"].min()
    assert (te["date"].min() - tr["date"].max()).days >= HORIZON * 7  # labels never overlap the test period


def test_training_needs_enough_history(small_raw):
    short = small_raw[small_raw["date"] < "2022-03-01"]
    with pytest.raises(ValueError):
        train(raw=short, save=False)


def test_training_rejects_missing_columns():
    with pytest.raises(ValueError, match="Missing required"):
        train(raw=pd.DataFrame({"date": ["2024-01-01"], "x": [1]}), save=False)


def test_predict_raw_outputs_valid_probabilities(small_raw, client):  # client fixture guarantees a trained model
    p = predict_raw(small_raw)
    assert len(p) == 36  # 12 regions x 3 diseases, one latest row each
    probs = p[["p_low", "p_moderate", "p_high"]].to_numpy()
    assert np.allclose(probs.sum(axis=1), 1, atol=1e-6)
    assert p["risk_score"].between(0, 1).all()
    assert set(p["risk_label_pred"]) <= {"LOW", "MODERATE", "HIGH"}
    assert all(len(c) == 3 for c in p["contributors"])
    expected = probs[:, 1] * 0.5 + probs[:, 2]
    assert np.allclose(p["risk_score"], expected)


def test_prediction_changes_with_a_case_surge(small_raw, client):
    s = small_raw[(small_raw["region"] == "Delhi NCT") & (small_raw["disease"] == "Dengue")].copy()
    quiet = s.copy()
    quiet["reported_cases"] = 200
    surge = quiet.copy()
    surge.iloc[-3:, surge.columns.get_loc("reported_cases")] = [500, 900, 1600]
    q = predict_raw(quiet).iloc[0]["risk_score"]
    h = predict_raw(surge).iloc[0]["risk_score"]
    assert h > q + 0.2


def test_score_to_label_thresholds():
    assert score_to_label(0.65, 0.6, 0.3) == "HIGH"
    assert score_to_label(0.6, 0.6, 0.3) == "HIGH"
    assert score_to_label(0.45, 0.6, 0.3) == "MODERATE"
    assert score_to_label(0.1, 0.6, 0.3) == "LOW"
    assert score_to_label(0.45, 0.4, 0.2) == "HIGH"  # configurable


def test_load_bundle_missing_file_gives_clear_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="Train it first"):
        load_bundle(tmp_path / "nope.joblib")


# ------------------------------------------------------------------ anomalies
@pytest.fixture(scope="module")
def anomaly_setup(small_raw, tmp_path_factory):
    frame, _ = prepare_modelling_frame(small_raw)
    frame = add_peer_ratio(frame)
    bundle = train_anomaly_model(frame, save=True, path=tmp_path_factory.mktemp("a") / "iso.joblib")
    return frame, bundle


def test_anomaly_scores_are_normalised_and_contamination_respected(anomaly_setup):
    frame, bundle = anomaly_setup
    out = detect(frame, bundle)
    scored = out.dropna(subset=["anomaly_score"])
    assert scored["anomaly_score"].between(0, 1).all()
    rate = scored["is_anomaly"].mean()
    assert 0.01 < rate < 0.06  # contamination=0.03
    assert set(scored.loc[scored["is_anomaly"], "anomaly_type"]) <= {"ABNORMAL_INCREASE", "ABNORMAL_DECREASE"}


def test_injected_spike_is_flagged_as_abnormal_increase(small_raw, anomaly_setup):
    _, bundle = anomaly_setup
    s = small_raw.copy()
    mask = (s["region"] == "Kerala - Kochi") & (s["disease"] == "Dengue")
    s.loc[mask, "reported_cases"] = 30
    last = s[mask].index[-1]
    s.loc[last, "reported_cases"] = 3000
    frame, _ = prepare_modelling_frame(s)
    out = detect(add_peer_ratio(frame), bundle)
    row = out[(out["region"] == "Kerala - Kochi") & (out["disease"] == "Dengue")].sort_values("date").iloc[-1]
    assert bool(row["is_anomaly"]) and row["anomaly_type"] == "ABNORMAL_INCREASE" and row["anomaly_score"] > 0.8


def test_steady_series_is_not_flagged(small_raw, anomaly_setup):
    _, bundle = anomaly_setup
    s = small_raw.copy()
    mask = (s["region"] == "Kerala - Kochi") & (s["disease"] == "Dengue")
    s.loc[mask, "reported_cases"] = 40
    frame, _ = prepare_modelling_frame(s)
    out = detect(add_peer_ratio(frame), bundle)
    sub = out[(out["region"] == "Kerala - Kochi") & (out["disease"] == "Dengue")].dropna(subset=["anomaly_score"])
    assert sub["is_anomaly"].mean() < 0.1


def test_anomaly_feature_list_is_stable():
    assert ANOMALY_FEATURES == ["zscore_8w", "growth_1w", "growth_4w", "trend_slope_4w", "peer_log_ratio"]
