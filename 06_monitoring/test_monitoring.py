"""Self-check for monitored_api.py and drift.py. Tiny made-up data."""

import re

import joblib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.ensemble import HistGradientBoostingRegressor

import drift as dr
import monitored_api as mon

GOOD = dict(season=2, yr=1, mnth=6, hr=8, holiday=0, weekday=2, workingday=1,
            weathersit=1, temp=0.6, atemp=0.58, hum=0.5, windspeed=0.2)


@pytest.fixture
def client(tmp_path, monkeypatch):
    rng = np.random.default_rng(0)
    X = pd.DataFrame(rng.random((60, len(dr.FEATURES))), columns=dr.FEATURES)
    model = HistGradientBoostingRegressor(max_iter=10, random_state=0).fit(X, X["temp"] * 100)
    joblib.dump(model, tmp_path / "model.joblib")
    (tmp_path / "version.txt").write_text("1\n")
    monkeypatch.setenv("MODEL_DIR", str(tmp_path))
    with TestClient(mon.app) as c:
        yield c


def count(text, path, status):
    match = re.search(rf'api_requests_total\{{path="{path}",status="{status}"\}} ([0-9.]+)', text)
    return float(match.group(1)) if match else 0.0


def test_requests_and_latency_are_exposed(client):
    before = client.get("/metrics").text
    client.post("/predict", json=GOOD)
    client.post("/predict", json=GOOD)
    client.post("/predict", json={**GOOD, "hr": 25})  # refused: 422
    after = client.get("/metrics").text
    assert count(after, "/predict", "200") - count(before, "/predict", "200") == 2
    assert count(after, "/predict", "422") - count(before, "/predict", "422") == 1
    assert 'api_request_seconds_bucket{le="0.2",path="/predict"}' in after


def test_unknown_urls_share_one_label(client):
    client.get("/no-such-page-1")
    client.get("/no-such-page-2")
    text = client.get("/metrics").text
    assert 'path="unmatched"' in text
    assert "no-such-page" not in text  # no endless label values


@pytest.fixture
def frames():
    rng = np.random.default_rng(1)
    ref = pd.DataFrame({"temp": rng.random(2000), "hum": rng.random(2000)})
    cur = pd.DataFrame({"temp": rng.random(2000) * 0.5 + 0.5, "hum": rng.random(2000)})  # temp shifted up
    return ref, cur


def test_psi_is_small_for_same_data_and_large_for_shifted(frames):
    ref, cur = frames
    assert dr.psi(ref["hum"], cur["hum"]) < 0.1
    assert dr.psi(ref["temp"], cur["temp"]) > 0.25


def test_psi_survives_a_column_with_few_values():
    flag = pd.Series([0, 0, 1, 0, 1] * 100)
    assert dr.psi(flag, flag) == pytest.approx(0, abs=1e-9)


def test_drifted_columns_names_only_the_shifted_one(frames):
    ref, cur = frames
    assert dr.drifted_columns(ref, cur, ["temp", "hum"]) == ["temp"]


def make_log():
    return pd.DataFrame({
        "dteday": pd.to_datetime(["2012-07-03", "2012-07-20", "2012-08-05", "2012-08-06"]),
        "actual": [100, 100, 100, 100],
        "prediction": [90, 110, 50, 150],  # July errors 10 and 10, August errors 50 and 50
    })


def test_mae_by_month():
    mae = dr.mae_by_month(make_log())
    assert list(mae.round(1)) == [10.0, 50.0]
    assert [str(m) for m in mae.index] == ["2012-07", "2012-08"]


def test_bad_months():
    assert dr.bad_months(dr.mae_by_month(make_log()), baseline=20.0) == ["2012-08"]  # 50 > 1.5 * 20; 10 is not
