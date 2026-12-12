"""Self-check for registry.py. Tiny made-up data and a throwaway MLflow database."""

import numpy as np
import pandas as pd
import pytest

import registry as rg


@pytest.fixture
def mlflow_tmp(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # artifacts land in tmp_path/mlartifacts
    rg.setup(f"sqlite:///{tmp_path}/mlflow.db", "test-exp")
    return tmp_path


@pytest.fixture
def frames():
    rng = np.random.default_rng(0)
    df = pd.DataFrame(rng.random((120, len(rg.tr.FEATURES))), columns=rg.tr.FEATURES)
    df[rg.tr.TARGET] = df["temp"] * 100 + rng.random(120)
    return df.iloc[:80], df.iloc[80:]


def make_versions(frames, n):
    """Train, log and register n versions; return their version numbers."""
    train, val = frames
    out = []
    for i in range(n):
        run_id = rg.train_and_log(train, val, {"max_iter": 10 + 10 * i}, f"run-{i}")
        out.append(rg.register(run_id, "m"))
    return out


def test_train_and_log_records_params_and_metric(mlflow_tmp, frames):
    run_id = rg.train_and_log(*frames, {"max_iter": 20}, "r")
    run = rg.mlflow.get_run(run_id)
    assert run.data.params["max_iter"] == "20"
    assert run.data.metrics["val_mae"] >= 0


def test_best_run_has_lowest_mae(mlflow_tmp, frames):
    train, val = frames
    ids = [rg.train_and_log(train, val, {"max_iter": n}, f"r{n}") for n in (2, 50, 5)]
    maes = {i: rg.mlflow.get_run(i).data.metrics["val_mae"] for i in ids}
    assert rg.best_run("test-exp") == min(maes, key=maes.get)


def test_register_gives_increasing_versions(mlflow_tmp, frames):
    assert make_versions(frames, 2) == [1, 2]


def test_promote_and_load_champion(mlflow_tmp, frames):
    make_versions(frames, 2)
    rg.promote("m", 2)
    model = rg.load_champion("m")
    assert len(model.predict(frames[1][rg.tr.FEATURES])) == len(frames[1])
    assert int(rg.MlflowClient().get_model_version_by_alias("m", rg.ALIAS).version) == 2


def test_rollback_moves_champion_back(mlflow_tmp, frames):
    make_versions(frames, 2)
    rg.promote("m", 2)
    assert rg.rollback("m") == 1
    assert int(rg.MlflowClient().get_model_version_by_alias("m", rg.ALIAS).version) == 1
