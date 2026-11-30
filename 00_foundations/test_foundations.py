"""Self-check for exercises.py. Small made-up rows, except the last test."""

import pandas as pd
import pytest

import exercises as ex


@pytest.fixture
def rows():
    """Four hours of made-up data with every column of hour.csv."""
    df = pd.DataFrame(
        {
            "instant": [1, 2, 3, 4],
            "dteday": pd.to_datetime(["2012-06-29", "2012-06-30", "2012-07-01", "2012-07-02"]),
            "hr": [8, 8, 8, 9],
            "casual": [1, 2, 3, 4],
            "registered": [9, 28, 47, 6],
            "cnt": [10, 30, 50, 10],
        }
    )
    for column in ["season", "yr", "mnth", "holiday", "weekday", "workingday", "weathersit"]:
        df[column] = 1
    for column in ["temp", "atemp", "hum", "windspeed"]:
        df[column] = 0.5
    return df


def test_load_data(tmp_path):
    path = tmp_path / "small.csv"
    path.write_text("dteday,cnt\n2011-01-01,16\n")
    df = ex.load_data(path)
    assert pd.api.types.is_datetime64_any_dtype(df["dteday"])


def test_features_do_not_leak():
    assert {"hr", "weekday", "temp", "weathersit"} <= set(ex.FEATURES)
    leaked = {"cnt", "casual", "registered"} & set(ex.FEATURES)
    assert not leaked, f"these give away the answer: {leaked}"
    assert not {"instant", "dteday"} & set(ex.FEATURES)


def test_split_features_target(rows):
    X, y = ex.split_features_target(rows)
    assert ex.FEATURES and list(X.columns) == ex.FEATURES
    assert list(y) == [10, 30, 50, 10]


def test_time_split(rows):
    train, test = ex.time_split(rows, "2012-07-01")
    assert list(train["instant"]) == [1, 2]
    assert list(test["instant"]) == [3, 4]


def test_baseline_uses_train_only(rows):
    train = rows.iloc[[0, 1, 3]]  # hour 8: 10 and 30, hour 9: 10
    test = rows.iloc[[2]]  # hour 8, real value 50
    predicted = ex.baseline_predict(train, test)
    assert list(predicted) == [20]
    assert list(predicted.index) == list(test.index)


def test_mae_and_rmse():
    actual = pd.Series([10, 20])
    assert ex.mae(actual, [13, 16]) == pytest.approx(3.5)
    assert ex.rmse(actual, [13, 16]) == pytest.approx(12.5**0.5)


def test_train_tree(rows):
    X, y = ex.split_features_target(rows)
    model = ex.train_tree(X, y, max_depth=2)
    assert model.get_depth() <= 2
    assert model.random_state == 42
    assert len(model.predict(X)) == len(y)


def test_compare_depths(rows):
    results = ex.compare_depths(rows.iloc[:2], rows.iloc[2:], [1, 2])
    assert list(results) == [1, 2]
    assert all(len(pair) == 2 for pair in results.values())


@pytest.mark.skipif(not ex.DATA.exists(), reason="run 00_foundations/download_data.py first")
def test_tree_beats_baseline_and_can_overfit():
    train, test = ex.time_split(ex.load_data())
    baseline = ex.mae(test["cnt"], ex.baseline_predict(train, test))
    results = ex.compare_depths(train, test, [10, 20])
    assert results[10][1] < baseline
    train_error, test_error = results[20]
    assert test_error > 3 * train_error  # memorised the training rows
