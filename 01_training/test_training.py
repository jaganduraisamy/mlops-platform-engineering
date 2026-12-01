"""Self-check for training.py. Small made-up rows, except the last test."""

import numpy as np
import optuna
import pandas as pd
import pytest

import training as tr


def make_rows(start: str, hours: int) -> pd.DataFrame:
    """Made-up hourly data where demand depends only on the hour."""
    stamps = pd.date_range(start, periods=hours, freq="h")
    df = pd.DataFrame({column: np.ones(hours) for column in tr.FEATURES})
    df["dteday"] = stamps.normalize()
    df["hr"] = stamps.hour
    df["cnt"] = df["hr"] * 10
    return df


def test_split_three():
    df = pd.DataFrame(
        {"dteday": pd.to_datetime(["2012-03-31", "2012-04-01", "2012-06-30", "2012-07-01"])}
    )
    train, val, test = tr.split_three(df)
    assert list(train.index) == [0]
    assert list(val.index) == [1, 2]
    assert list(test.index) == [3]


def test_train_model():
    model = tr.train_model(make_rows("2011-01-01", 480), max_iter=7)
    assert model.max_iter == 7
    assert model.random_state == 42
    assert model.early_stopping is False
    assert list(model.feature_names_in_) == tr.FEATURES


def test_score():
    rows = make_rows("2011-01-01", 480)
    model = tr.train_model(rows)
    assert tr.score(model, rows) == pytest.approx(tr.mae(rows["cnt"], model.predict(rows[tr.FEATURES])))


def test_objective():
    rows = make_rows("2011-01-01", 480)
    trial = optuna.trial.FixedTrial({"learning_rate": 0.1, "max_iter": 50, "max_leaf_nodes": 31})
    assert 0 <= tr.objective(trial, rows, rows) < 20


def test_tune():
    rows = make_rows("2011-01-01", 480)
    best = tr.tune(rows, rows, n_trials=3)
    assert set(best) == {"learning_rate", "max_iter", "max_leaf_nodes"}
    assert best == tr.tune(rows, rows, n_trials=3)  # seeded, so repeatable


def test_final_score_trains_on_train_and_validation():
    train = make_rows("2011-01-01", 240)
    val = make_rows("2011-02-01", 240)
    val["cnt"] += 100
    # Test rows behave like the average of both parts.
    test = make_rows("2011-03-01", 240)
    test["cnt"] += 50
    assert tr.final_score(train, val, test, {"max_iter": 100}) < 5


def test_hourly_profile():
    rows = pd.DataFrame({"hr": [8, 8, 8, 9], "workingday": [0, 1, 1, 1], "cnt": [5, 10, 30, 7]})
    profile = tr.hourly_profile(rows)
    assert profile.loc[8, 0] == 5
    assert profile.loc[8, 1] == 20
    assert profile.loc[9, 1] == 7


def test_add_features():
    rows = pd.DataFrame({"hr": [8, 8, 12, 18], "workingday": [1, 0, 1, 1]})
    out = tr.add_features(rows)
    assert list(out["rush_hour"]) == [1, 0, 0, 1]
    assert "rush_hour" not in rows.columns


@pytest.mark.skipif(not tr.DATA.exists(), reason="run 00_foundations/download_data.py first")
def test_rush_hour_helps():
    train, val, _ = tr.split_three(tr.load_data())
    better = tr.val_mae_with(tr.add_features(train), tr.add_features(val), tr.FEATURES + ["rush_hour"])
    assert better < tr.val_mae_with(train, val, tr.FEATURES)


@pytest.mark.skipif(not tr.DATA.exists(), reason="run 00_foundations/download_data.py first")
def test_boosting_beats_baseline():
    train, val, _ = tr.split_three(tr.load_data())
    assert tr.score(tr.train_model(train), val) < tr.baseline_mae(train, val)
