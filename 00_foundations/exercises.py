"""Stage 00: build a first model. Fill the TODOs in order.

Check:  pytest 00_foundations -x
Run:    python 00_foundations/exercises.py
"""

from pathlib import Path

import pandas as pd
from sklearn.tree import DecisionTreeRegressor

DATA = Path(__file__).parents[1] / "data" / "hour.csv"
TARGET = "cnt"


def load_data(path: Path = DATA) -> pd.DataFrame:
    """Read the CSV, with `dteday` parsed as a date."""
    return pd.read_csv(path, parse_dates=["dteday"])


# TODO 2: list the column names the model may use. Read the column table in the README
# and leave out the label, anything that leaks it, the row number and the raw date.
FEATURES: list[str] = [
    "season",
    "yr",
    "mnth",
    "hr",
    "holiday",
    "weekday",
    "workingday",
    "weathersit",
    "temp",
    "atemp",
    "hum",
    "windspeed",
]


def split_features_target(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Return (X, y): the FEATURES columns and the TARGET column."""
    return df[FEATURES].copy(), df[TARGET].copy()


def time_split(df: pd.DataFrame, cutoff: str = "2012-07-01") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (train, test): rows before `cutoff`, then rows on or after it."""
    cutoff_date = pd.Timestamp(cutoff)
    train = df[df["dteday"] < cutoff_date].copy()
    test = df[df["dteday"] >= cutoff_date].copy()
    return train, test


def baseline_predict(train: pd.DataFrame, test: pd.DataFrame) -> pd.Series:
    """For each test row, predict the average `cnt` that its hour (`hr`) had in train.

    The result has the same index as `test`.
    """
    hourly_average = train.groupby("hr")[TARGET].mean()
    return test["hr"].map(hourly_average)


def mae(actual: pd.Series, predicted) -> float:
    """Mean absolute error. Write it yourself, without sklearn.metrics."""
    predicted = pd.Series(predicted, index=actual.index)
    return float((actual - predicted).abs().mean())


def rmse(actual: pd.Series, predicted) -> float:
    """Root mean squared error. Write it yourself, without sklearn.metrics."""
    predicted = pd.Series(predicted, index=actual.index)
    squared_errors = (actual - predicted) ** 2
    return float(squared_errors.mean() ** 0.5)


def train_tree(X: pd.DataFrame, y: pd.Series, max_depth: int | None) -> DecisionTreeRegressor:
    """Return a fitted tree. Use random_state=42 so every run gives the same model."""
    model = DecisionTreeRegressor(max_depth=max_depth, random_state=42)
    return model.fit(X, y)


def compare_depths(train: pd.DataFrame, test: pd.DataFrame, depths: list[int]) -> dict[int, tuple[float, float]]:
    """Return {depth: (train MAE, test MAE)}, one tree per depth."""
    X_train, y_train = split_features_target(train)
    X_test, y_test = split_features_target(test)
    results: dict[int, tuple[float, float]] = {}

    for depth in depths:
        model = train_tree(X_train, y_train, max_depth=depth)
        train_error = mae(y_train, model.predict(X_train))
        test_error = mae(y_test, model.predict(X_test))
        results[depth] = (train_error, test_error)

    return results


def main() -> None:
    train, test = time_split(load_data())
    print(f"train rows: {len(train)}, test rows: {len(test)}")

    predicted = baseline_predict(train, test)
    print(f"baseline  MAE {mae(test[TARGET], predicted):6.1f}  RMSE {rmse(test[TARGET], predicted):6.1f}")

    print("\ndepth  train MAE  test MAE")
    for depth, (train_error, test_error) in compare_depths(train, test, [2, 4, 6, 8, 10, 15, 20]).items():
        print(f"{depth:5}  {train_error:9.1f}  {test_error:8.1f}")


if __name__ == "__main__":
    main()
