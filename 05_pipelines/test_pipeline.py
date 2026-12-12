"""Self-check for pipeline.py. Tiny made-up data and a throwaway MLflow database."""

import numpy as np
import pandas as pd
import pytest

import pipeline as pl

rg, tr = pl.rg, pl.tr


@pytest.fixture
def mlflow_tmp(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    rg.setup(f"sqlite:///{tmp_path}/mlflow.db", "test-exp")
    return tmp_path


def make_frame(n=400, seed=0):
    """Rows spread over 2011 and 2012 so the date split has all three parts."""
    rng = np.random.default_rng(seed)
    df = pd.DataFrame(rng.random((n, len(tr.FEATURES))), columns=tr.FEATURES)
    df["hr"] = rng.integers(0, 24, n)
    df["weathersit"] = 1  # a value the stage 02 rules accept
    df["dteday"] = pd.date_range("2011-01-01", "2012-12-31", periods=n).normalize()
    df["casual"], df["registered"] = 3, 7
    df["cnt"] = 10 + (df["temp"] * 100).round()  # follows temp, so a bigger model fits better
    return df


def test_check_data_passes_on_good_data(tmp_path, capsys):
    good = make_frame()
    good["cnt"] = 10
    path = tmp_path / "hour.csv"
    good.to_csv(path, index=False)
    pl.check_data(path)  # must not exit
    assert "passed" in capsys.readouterr().out


def test_check_data_exits_on_bad_data(tmp_path):
    bad = make_frame()
    bad["cnt"] = 10
    bad.loc[0, "hr"] = 25
    path = tmp_path / "hour.csv"
    bad.to_csv(path, index=False)
    with pytest.raises(SystemExit) as stop:
        pl.check_data(path)
    assert stop.value.code == 1


def test_train_candidate_registers_but_does_not_promote(mlflow_tmp):
    path = mlflow_tmp / "hour.csv"
    make_frame().to_csv(path, index=False)
    assert pl.train_candidate({"max_iter": 10}, path) == 1
    assert pl.train_candidate({"max_iter": 10}, path) == 2
    assert pl.latest_version("bike-demand-model") == 2
    with pytest.raises(pl.mlflow.exceptions.MlflowException):
        rg.MlflowClient().get_model_version_by_alias("bike-demand-model", rg.ALIAS)


def register_with(df, max_iter):
    train, val, _ = tr.split_three(df)
    return rg.register(rg.train_and_log(train, val, {"max_iter": max_iter}, "r"))


def champion():
    return int(rg.MlflowClient().get_model_version_by_alias("bike-demand-model", rg.ALIAS).version)


def test_gate_promotes_first_then_only_better(mlflow_tmp):
    df = make_frame()
    val = tr.split_three(df)[1]

    register_with(df, 1)  # version 1, very weak
    assert pl.promote_if_better(val) is True  # no champion yet
    assert champion() == 1

    register_with(df, 100)  # version 2, much better
    assert pl.promote_if_better(val) is True
    assert champion() == 2

    register_with(df, 1)  # version 3, weak again
    assert pl.promote_if_better(val) is False
    assert champion() == 2  # unchanged
