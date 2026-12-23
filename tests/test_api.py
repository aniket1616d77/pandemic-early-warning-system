"""Backend REST API: status codes, validation, CRUD, uploads, dashboard consistency, ML endpoints."""
import io

import pytest


def csv_bytes(rows, header="date,region,disease,reported_cases,population,temperature_c,humidity_pct,rainfall_mm"):
    return (header + "\n" + "\n".join(rows) + "\n").encode()


def weekly_rows(region, disease, n=14, base=40):
    import datetime as dt

    start = dt.date(2025, 1, 6)
    return [f"{start + dt.timedelta(weeks=i)},{region},{disease},{base + i},500000,24.5,60,2.0" for i in range(n)]


# ---------------------------------------------------------------- health / docs
def test_health_reports_db_and_models(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    j = r.json()
    assert j["status"] == "ok" and j["database"]["connected"] is True
    assert j["database"]["disease_records"] > 0 and j["models"] == {"risk_model": True, "anomaly_model": True}


def test_openapi_docs_available(client):
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    for p in ["/api/health", "/api/dashboard/summary", "/api/regions", "/api/diseases", "/api/disease-records",
              "/api/predictions", "/api/anomalies", "/api/alerts", "/api/alerts/{alert_id}", "/api/model/metrics",
              "/api/model/train", "/api/model/predict", "/api/datasets/upload", "/api/datasets"]:
        assert p in paths, p


def test_cors_allows_frontend_origin(client):
    r = client.options("/api/health", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
    r = client.options("/api/health", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in r.headers


# ---------------------------------------------------------------------- regions
def test_region_crud_roundtrip(client):
    r = client.post("/api/regions", json={"name": "API Region", "country": "Testland", "population": 1000, "latitude": 10, "longitude": 20})
    assert r.status_code == 201
    rid = r.json()["id"]
    assert client.post("/api/regions", json={"name": "API Region"}).status_code == 409
    assert client.get(f"/api/regions/{rid}").json()["country"] == "Testland"
    assert client.put(f"/api/regions/{rid}", json={"population": 5000}).json()["population"] == 5000
    found = client.get("/api/regions", params={"q": "api reg"}).json()
    assert found["total"] == 1 and found["items"][0]["id"] == rid
    assert client.delete(f"/api/regions/{rid}").status_code == 204
    assert client.get(f"/api/regions/{rid}").status_code == 404
    assert client.delete(f"/api/regions/{rid}").status_code == 404


@pytest.mark.parametrize("body", [
    {"name": "x"}, {"name": "Valid", "latitude": 123}, {"name": "Valid", "population": -5}, {},
])
def test_region_validation_errors(client, body):
    r = client.post("/api/regions", json=body)
    assert r.status_code == 422 and r.json()["detail"] == "Validation failed." and r.json()["errors"]


def test_regions_pagination(client):
    page = client.get("/api/regions", params={"limit": 5, "offset": 0}).json()
    assert len(page["items"]) == 5 and page["total"] >= 12


# --------------------------------------------------------------------- diseases
def test_disease_crud(client):
    r = client.post("/api/diseases", json={"name": "Test Fever", "category": "Test"})
    assert r.status_code == 201
    did = r.json()["id"]
    assert client.post("/api/diseases", json={"name": "Test Fever"}).status_code == 409
    assert client.put(f"/api/diseases/{did}", json={"category": "Other"}).json()["category"] == "Other"
    assert any(d["id"] == did for d in client.get("/api/diseases", params={"q": "fever"}).json())
    assert client.delete(f"/api/diseases/{did}").status_code == 204
    assert client.put(f"/api/diseases/{did}", json={"category": "x"}).status_code == 404


# ---------------------------------------------------------------------- records
def test_disease_record_crud_and_filters(client):
    rid = client.post("/api/regions", json={"name": "Rec Region"}).json()["id"]
    did = client.post("/api/diseases", json={"name": "Rec Disease"}).json()["id"]
    body = {"region_id": rid, "disease_id": did, "record_date": "2025-03-03", "reported_cases": 12}
    r = client.post("/api/disease-records", json=body)
    assert r.status_code == 201 and r.json()["region_name"] == "Rec Region" and r.json()["data_source"] == "MANUAL"
    assert client.post("/api/disease-records", json=body).status_code == 409
    assert client.post("/api/disease-records", json={**body, "region_id": 99999}).status_code == 404
    assert client.post("/api/disease-records", json={**body, "reported_cases": -1}).status_code == 422
    rec_id = r.json()["id"]
    assert client.put(f"/api/disease-records/{rec_id}", json={"reported_cases": 15}).json()["reported_cases"] == 15
    lst = client.get("/api/disease-records", params={"region_id": rid, "start": "2025-03-01", "end": "2025-03-31"}).json()
    assert lst["total"] == 1 and lst["items"][0]["reported_cases"] == 15
    assert client.get("/api/disease-records", params={"region_id": rid, "start": "2026-01-01"}).json()["total"] == 0
    assert client.get("/api/disease-records", params={"q": "Rec Disease"}).json()["total"] == 1
    assert client.delete(f"/api/disease-records/{rec_id}").status_code == 204
    client.delete(f"/api/regions/{rid}")
    client.delete(f"/api/diseases/{did}")


def test_environmental_records(client):
    rid = client.post("/api/regions", json={"name": "Env Region"}).json()["id"]
    r = client.post("/api/environmental-records", json={"region_id": rid, "record_date": "2025-01-01", "temperature_c": 22, "humidity_pct": 55})
    assert r.status_code == 201
    assert client.post("/api/environmental-records", json={"region_id": rid, "record_date": "2025-01-01"}).status_code == 409
    assert client.post("/api/environmental-records", json={"region_id": rid, "record_date": "2025-01-02", "humidity_pct": 140}).status_code == 422
    assert client.get("/api/environmental-records", params={"region_id": rid}).json()["total"] == 1
    client.delete(f"/api/regions/{rid}")


# ---------------------------------------------------------------- dashboard
def test_dashboard_numbers_come_from_the_database(client):
    s = client.get("/api/dashboard/summary").json()
    k = s["kpis"]
    assert k["total_regions"] == client.get("/api/regions").json()["total"]
    assert k["total_records"] == client.get("/api/disease-records", params={"limit": 1}).json()["total"]
    assert k["detected_anomalies"] == client.get("/api/anomalies", params={"limit": 1}).json()["total"]
    assert k["high_risk_regions"] + k["moderate_risk_regions"] + k["low_risk_regions"] == k["total_regions"]
    assert sum(d["value"] for d in s["risk_distribution_regions"]) == k["total_regions"]
    assert s["simulated_data_in_use"] is True and "SYNTHETIC" in str(s["data_sources"])
    assert s["cases_over_time"] and s["environment_trends"] and s["disease_comparison_monthly"]
    weekly_total = sum(e["total"] for e in s["cases_over_time"])
    assert weekly_total == sum(c["cases"] for c in s["cases_by_region"])


def test_dashboard_filters_change_results(client):
    all_ = client.get("/api/dashboard/summary").json()["kpis"]["total_records"]
    reg = client.get("/api/regions").json()["items"][0]["id"]
    one = client.get("/api/dashboard/summary", params={"region_id": reg}).json()["kpis"]["total_records"]
    assert 0 < one < all_
    none = client.get("/api/dashboard/summary", params={"start": "2099-01-01"}).json()
    assert none["kpis"]["total_records"] == 0 and none["cases_over_time"] == []


def test_dashboard_rejects_inverted_date_range(client):
    assert client.get("/api/dashboard/summary", params={"start": "2025-02-01", "end": "2025-01-01"}).status_code == 422


# ---------------------------------------------------------- predictions / anomalies
def test_predictions_listing_and_filters(client):
    j = client.get("/api/predictions").json()
    assert j["total"] == 36
    first = j["items"][0]
    assert first["kind"] == "MODEL_ESTIMATE" and first["input_data_source"] == "SYNTHETIC_DEMO"
    scores = [p["risk_score"] for p in j["items"]]
    assert scores == sorted(scores, reverse=True) and all(0 <= s <= 1 for s in scores)
    high = client.get("/api/predictions", params={"risk_level": "HIGH"}).json()
    assert all(p["risk_level"] == "HIGH" for p in high["items"])
    assert client.get("/api/predictions", params={"risk_level": "BOGUS"}).status_code == 422


def test_run_predictions_stores_and_is_idempotent(client):
    before = client.get("/api/predictions", params={"latest_only": False, "limit": 2000}).json()["total"]
    r = client.post("/api/predictions", json={})
    assert r.status_code == 200 and r.json()["predictions_stored"] == 36
    after = client.get("/api/predictions", params={"latest_only": False, "limit": 2000}).json()["total"]
    assert after == before  # replaced, not duplicated
    assert client.post("/api/predictions", json={"region_id": 99999}).status_code == 404


def test_anomalies_listing(client):
    j = client.get("/api/anomalies", params={"limit": 50}).json()
    assert j["total"] > 0
    assert all(a["anomaly_type"] in ("ABNORMAL_INCREASE", "ABNORMAL_DECREASE") and 0 <= a["anomaly_score"] <= 1 for a in j["items"])
    inc = client.get("/api/anomalies", params={"anomaly_type": "ABNORMAL_INCREASE", "min_score": 0.5}).json()
    assert all(a["anomaly_type"] == "ABNORMAL_INCREASE" and a["anomaly_score"] >= 0.5 for a in inc["items"])
    assert client.get("/api/anomalies", params={"anomaly_type": "x"}).status_code == 422
    assert client.post("/api/anomalies/detect", json={}).status_code == 200


def test_region_assessment(client):
    rid = client.get("/api/regions").json()["items"][0]["id"]
    a = client.get(f"/api/regions/{rid}/assessment").json()
    assert a["overall"]["risk_level"] in ("LOW", "MODERATE", "HIGH") and a["last_data_update"]
    assert a["diseases"] and "disclaimer" in a and a["data_sources"][0]["code"] == "SYNTHETIC_DEMO"
    d = a["diseases"][0]
    assert d["latest_observation"]["kind"] == "OBSERVATION" and d["prediction"]["kind"] == "MODEL_ESTIMATE"
    assert d["trend"] and {"latest_week_flagged", "flags_last_4_weeks"} <= set(d["anomaly_status"])
    assert client.get("/api/regions/99999/assessment").status_code == 404


# -------------------------------------------------------------------- model
def test_model_metrics_and_adhoc_predict(client):
    m = client.get("/api/model/metrics").json()
    assert m["trained"] and 0 <= m["latest"]["metrics"]["accuracy"] <= 1 and m["latest"]["synthetic_only"] is True
    assert m["history"] and m["history"][0]["is_active"] is True
    reg = client.get("/api/regions").json()["items"][0]["id"]
    dis = client.get("/api/diseases").json()[0]["id"]
    r = client.post("/api/model/predict", json={"region_id": reg, "disease_id": dis})
    assert r.status_code == 200
    j = r.json()
    assert j["kind"] == "MODEL_ESTIMATE" and j["stored"] is False and abs(j["p_low"] + j["p_moderate"] + j["p_high"] - 1) < 1e-3
    # as-of an earlier week with enough history works and reports that week
    mid = client.post("/api/model/predict", json={"region_id": reg, "disease_id": dis, "as_of": "2023-06-01"})
    assert mid.status_code == 200 and mid.json()["as_of_date"] <= "2023-06-01"
    # only 2 weeks of history -> features cannot be computed yet
    assert client.post("/api/model/predict", json={"region_id": reg, "disease_id": dis, "as_of": "2022-01-10"}).status_code == 422
    # before the data starts
    assert client.post("/api/model/predict", json={"region_id": reg, "disease_id": dis, "as_of": "2020-01-01"}).status_code == 404
    assert client.post("/api/model/predict", json={"region_id": 99999, "disease_id": dis}).status_code == 404
    assert client.post("/api/model/predict", json={"region_id": reg}).status_code == 422


def test_model_train_endpoint_retrains_and_records_history(client):
    before = len(client.get("/api/model/metrics").json()["history"])
    r = client.post("/api/model/train")
    assert r.status_code == 200 and r.json()["training"]["metrics"]["accuracy"] > 0 and r.json()["analysis"]["predictions_stored"] == 36
    hist = client.get("/api/model/metrics").json()["history"]
    assert len(hist) == before + 1 and sum(h["is_active"] for h in hist) == 1


# ------------------------------------------------------------------- alerts
def test_auto_alerts_exist_and_use_cautious_wording(client):
    j = client.get("/api/alerts", params={"limit": 200}).json()
    assert j["total"] > 0
    for a in j["items"]:
        assert a["severity"] in ("MODERATE", "HIGH") and a["source"] == "AUTO"
        assert "not a diagnosis" in a["message"] and "simulated" in a["message"].lower()
        assert a["message"].startswith(("HIGH RISK ALERT:", "MODERATE RISK:"))


def test_alert_lifecycle(client):
    rid = client.get("/api/regions").json()["items"][0]["id"]
    r = client.post("/api/alerts", json={"region_id": rid, "severity": "HIGH", "title": "Manual test", "message": "Created by test"})
    assert r.status_code == 201
    a = r.json()
    assert a["is_read"] is False and a["source"] == "MANUAL"
    up = client.put(f"/api/alerts/{a['id']}", json={"is_read": True})
    assert up.status_code == 200 and up.json()["is_read"] is True
    assert client.put(f"/api/alerts/{a['id']}", json={"is_resolved": True}).json()["is_resolved"] is True
    assert client.put(f"/api/alerts/{a['id']}", json={"severity": "EXTREME"}).status_code == 422
    assert client.put("/api/alerts/999999", json={"is_read": True}).status_code == 404
    assert client.post("/api/alerts", json={"region_id": 99999, "severity": "LOW", "title": "abc", "message": "abc"}).status_code == 404
    assert client.post("/api/alerts", json={"region_id": rid, "severity": "LOW", "title": "a", "message": "b"}).status_code == 422
    found = client.get("/api/alerts", params={"q": "Manual test", "is_resolved": True}).json()
    assert found["total"] == 1
    assert client.delete(f"/api/alerts/{a['id']}").status_code == 204


def test_mark_all_read(client):
    r = client.post("/api/alerts/mark-all-read")
    assert r.status_code == 200
    assert client.get("/api/alerts", params={"is_read": False}).json()["total"] == 0


def test_thresholds_drive_alert_generation(client):
    base = client.get("/api/settings").json()
    assert client.put("/api/settings", json={"alert_high_threshold": 0.2, "alert_moderate_threshold": 0.5}).status_code == 422
    assert client.put("/api/settings", json={"alert_high_threshold": 1.5}).status_code == 422
    # very low thresholds -> nearly everything becomes an alert
    assert client.put("/api/settings", json={"alert_high_threshold": 0.3, "alert_moderate_threshold": 0.05}).status_code == 200
    run = client.post("/api/analysis/run", json={}).json()
    assert run["thresholds"]["alert_moderate_threshold"] == 0.05
    assert client.get("/api/alerts", params={"limit": 1}).json()["total"] >= 20
    client.put("/api/settings", json={"alert_high_threshold": base["alert_high_threshold"], "alert_moderate_threshold": base["alert_moderate_threshold"]})


# ------------------------------------------------------------------ datasets
def test_dataset_upload_flow(client):
    content = csv_bytes(weekly_rows("Upload Region", "Upload Disease"))
    pre = client.post("/api/datasets/preview", files={"file": ("u.csv", io.BytesIO(content), "text/csv")})
    assert pre.status_code == 200 and pre.json()["n_rows"] == 14 and pre.json()["valid"] is True and len(pre.json()["preview"]) == 10
    n_regions = client.get("/api/regions").json()["total"]
    assert client.get("/api/regions", params={"q": "Upload Region"}).json()["total"] == 0  # preview stores nothing

    up = client.post("/api/datasets/upload", files={"file": ("u.csv", io.BytesIO(content), "text/csv")})
    assert up.status_code == 201
    j = up.json()
    assert j["ingest"]["rows_saved"] == 14 and j["dataset"]["status"] == "processed"
    assert client.get("/api/regions").json()["total"] == n_regions + 1
    recs = client.get("/api/disease-records", params={"q": "Upload Region"}).json()
    assert recs["total"] == 14 and {r["data_source"] for r in recs["items"]} == {"UPLOADED"}
    ds = next(d for d in client.get("/api/datasets").json() if d["filename"] == "u.csv")
    detail = client.get(f"/api/datasets/{ds['id']}").json()
    assert detail["n_rows"] == 14 and "reported_cases" in detail["columns"] and detail["preview"]

    assert client.get("/api/predictions", params={"q": "Upload Region"}).json()["total"] == 1  # analysis ran on upload
    removed = client.delete(f"/api/datasets/{ds['id']}").json()
    assert removed["records_removed"] == 14 and removed["derived_results_removed"] >= 1
    # no model output may outlive the observations it was computed from
    assert client.get("/api/predictions", params={"q": "Upload Region"}).json()["total"] == 0
    assert client.get("/api/predictions").json()["total"] == 36
    assert client.get("/api/disease-records", params={"q": "Upload Region"}).json()["total"] == 0
    rid = client.get("/api/regions", params={"q": "Upload Region"}).json()["items"][0]["id"]
    client.delete(f"/api/regions/{rid}")
    client.delete("/api/datasets/999999")


@pytest.mark.parametrize("name,content,ctype,status", [
    ("data.txt", b"a,b\n1,2\n", "text/plain", 415),
    ("data.csv", b"", "text/csv", 422),
    ("data.csv", b"date,region\n2024-01-01,a\n", "text/csv", 422),            # missing required columns
    ("data.csv", b"date,region,disease,reported_cases\n", "text/csv", 422),   # header only
    ("data.csv", b"PK\x03\x04\x00\x00binary", "text/csv", 422),               # binary content
    ("data.csv", b"a,b\n1,2\n", "image/png", 415),
])
def test_dataset_upload_rejects_bad_files(client, name, content, ctype, status):
    r = client.post("/api/datasets/upload", files={"file": (name, io.BytesIO(content), ctype)})
    assert r.status_code == status, r.text


def test_dataset_upload_size_limit(client, monkeypatch):
    from backend.app.config import settings

    monkeypatch.setattr(settings, "max_upload_mb", 0)
    r = client.post("/api/datasets/upload", files={"file": ("big.csv", io.BytesIO(b"date,region,disease,reported_cases\n" + b"x" * 100), "text/csv")})
    assert r.status_code == 413


def test_upload_with_bad_rows_reports_skips(client):
    rows = weekly_rows("Messy Region", "Messy Disease", n=12)
    rows[3] = rows[3].replace(rows[3].split(",")[0], "not-a-date")
    rows[5] = rows[5].replace(",45,", ",-45,")
    pre = client.post("/api/datasets/preview", files={"file": ("m.csv", io.BytesIO(csv_bytes(rows)), "text/csv")}).json()
    assert pre["invalid_dates"] == 1 and pre["negative_cases"] == 1 and len(pre["problems"]) >= 2
    up = client.post("/api/datasets/upload", files={"file": ("m.csv", io.BytesIO(csv_bytes(rows)), "text/csv")})
    assert up.status_code == 201 and up.json()["ingest"]["rows_saved"] == 10
    ds = next(d for d in client.get("/api/datasets").json() if d["filename"] == "m.csv")
    client.delete(f"/api/datasets/{ds['id']}")
    rid = client.get("/api/regions", params={"q": "Messy Region"}).json()["items"][0]["id"]
    client.delete(f"/api/regions/{rid}")


# ------------------------------------------------------------- system / users
def test_system_info_hides_credentials(client):
    j = client.get("/api/system/info").json()
    assert j["database"]["table_counts"]["disease_records"] > 0 and j["models"]["risk_model_present"] is True
    assert "password" not in str(j["database"]["url"]).lower() or "***" in j["database"]["url"]
    assert j["limitations"]


def test_user_creation_never_returns_password_hash(client):
    r = client.post("/api/users", json={"username": "analyst_1", "password": "longenough1", "email": "a@example.com"})
    assert r.status_code == 201 and "password" not in r.text.lower()
    assert client.post("/api/users", json={"username": "analyst_1", "password": "longenough1"}).status_code == 409
    assert client.post("/api/users", json={"username": "bad name!", "password": "longenough1"}).status_code == 422
    assert client.post("/api/users", json={"username": "okname", "password": "short"}).status_code == 422
    assert "password_hash" not in client.get("/api/users").text


def test_unknown_route_is_404(client):
    assert client.get("/api/nope").status_code == 404
