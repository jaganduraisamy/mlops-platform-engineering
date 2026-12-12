"""Self-check for serve.py. A tiny model on made-up data, no MLflow except the export test."""

import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.ensemble import HistGradientBoostingRegressor

import serve as sv

GOOD = dict(season=2, yr=1, mnth=6, hr=8, holiday=0, weekday=2, workingday=1,
            weathersit=1, temp=0.6, atemp=0.58, hum=0.5, windspeed=0.2)


def tiny_model(seed=0):
    rng = np.random.default_rng(seed)
    X = pd.DataFrame(rng.random((60, len(sv.FEATURES))), columns=sv.FEATURES)
    return HistGradientBoostingRegressor(max_iter=10, random_state=seed).fit(X, X["temp"] * 100)


def save(folder, version, seed=0):
    folder.mkdir(parents=True, exist_ok=True)
    joblib.dump(tiny_model(seed), folder / "model.joblib")
    (folder / "version.txt").write_text(f"{version}\n")


@pytest.fixture
def model_dir(tmp_path):
    save(tmp_path / "model", "7")
    return tmp_path / "model"


@pytest.fixture
def client(model_dir, monkeypatch):
    monkeypatch.setenv("MODEL_DIR", str(model_dir))
    with TestClient(sv.app) as c:  # `with` runs the startup that loads the model
        yield c


def test_load_model_strips_the_version(model_dir):
    model, version = sv.load_model(model_dir)
    assert version == "7"
    assert hasattr(model, "predict")


def test_health_and_model(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/model").json() == {"version": "7"}


def test_predict(client):
    body = client.post("/predict", json=GOOD).json()
    assert isinstance(body["prediction"], float)
    assert body["model_version"] == "7"


def test_predict_rejects_impossible_hour(client):
    assert client.post("/predict", json={**GOOD, "hr": 25}).status_code == 422


def test_reload_picks_up_a_new_version(client, model_dir):
    save(model_dir, "8", seed=1)  # replace the files while the server runs
    assert client.post("/reload").json() == {"version": "8"}
    assert client.post("/predict", json=GOOD).json()["model_version"] == "8"


def test_batch_predict(tmp_path):
    rows = pd.DataFrame([GOOD, {**GOOD, "hr": 17}])
    rows.to_csv(tmp_path / "in.csv", index=False)
    n = sv.batch_predict(tmp_path / "in.csv", tmp_path / "out.csv", tiny_model())
    out = pd.read_csv(tmp_path / "out.csv")
    assert n == 2 and len(out) == 2
    assert "prediction" in out.columns and "Unnamed: 0" not in out.columns


def test_export_champion(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # MLflow files land in tmp_path
    sys.path.insert(0, str(Path(__file__).parents[1] / "03_registry"))
    import registry as rg

    rg.setup(f"sqlite:///{tmp_path}/mlflow.db", "test-exp")
    df = pd.DataFrame(np.random.default_rng(0).random((80, len(rg.tr.FEATURES))), columns=rg.tr.FEATURES)
    df[rg.tr.TARGET] = df["temp"] * 100
    run_id = rg.train_and_log(df.iloc[:60], df.iloc[60:], {"max_iter": 10}, "r")
    rg.promote("bike-demand-model", rg.register(run_id))

    dest = sv.export_champion(tmp_path / "out")
    model, version = sv.load_model(dest)
    assert version == "1"
    assert len(model.predict(df[sv.FEATURES])) == 80
