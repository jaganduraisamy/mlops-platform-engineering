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
    # TODO 1: pandas.read_csv has a parse_dates argument
    raise NotImplementedError


# TODO 2: list the column names the model may use. Read the column table in the README
# and leave out the label, anything that leaks it, the row number and the raw date.
FEATURES: list[str] = []


def split_features_target(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Return (X, y): the FEATURES columns and the TARGET column."""
    # TODO 3
    raise NotImplementedError


def time_split(df: pd.DataFrame, cutoff: str = "2012-07-01") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (train, test): rows before `cutoff`, then rows on or after it."""
    # TODO 4: filter on the dteday column
    raise NotImplementedError


def baseline_predict(train: pd.DataFrame, test: pd.DataFrame) -> pd.Series:
    """For each test row, predict the average `cnt` that its hour (`hr`) had in train.

    The result has the same index as `test`.
    """
    # TODO 5: groupby on train, then map onto test["hr"]
    raise NotImplementedError


def mae(actual: pd.Series, predicted) -> float:
    """Mean absolute error. Write it yourself, without sklearn.metrics."""
    # TODO 6
    raise NotImplementedError


def rmse(actual: pd.Series, predicted) -> float:
    """Root mean squared error. Write it yourself, without sklearn.metrics."""
    # TODO 7
    raise NotImplementedError


def train_tree(X: pd.DataFrame, y: pd.Series, max_depth: int | None) -> DecisionTreeRegressor:
    """Return a fitted tree. Use random_state=42 so every run gives the same model."""
    # TODO 8
    raise NotImplementedError


def compare_depths(train: pd.DataFrame, test: pd.DataFrame, depths: list[int]) -> dict[int, tuple[float, float]]:
    """Return {depth: (train MAE, test MAE)}, one tree per depth."""
    # TODO 9: reuse split_features_target, train_tree and mae
    raise NotImplementedError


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
