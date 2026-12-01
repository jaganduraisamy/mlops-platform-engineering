"""Stage 01: choose and tune a model. Fill the TODOs in order.

Check:  pytest 01_training -x
Run:    python 01_training/training.py
"""

import os
from pathlib import Path

# One thread: on this little data, many threads spend longer coordinating than computing.
# Must be set before scikit-learn is imported. See "CPU vs GPU" in the README.
os.environ.setdefault("OMP_NUM_THREADS", "1")

import optuna
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

DATA = Path(__file__).parents[1] / "data" / "hour.csv"
TARGET = "cnt"
FEATURES = [
    "season", "yr", "mnth", "hr", "holiday", "weekday",
    "workingday", "weathersit", "temp", "atemp", "hum", "windspeed",
]


# Given: you wrote these in stage 00.
def load_data(path: Path = DATA) -> pd.DataFrame:
    return pd.read_csv(path, parse_dates=["dteday"])


def mae(actual: pd.Series, predicted) -> float:
    return float((actual - predicted).abs().mean())


def baseline_mae(train: pd.DataFrame, other: pd.DataFrame) -> float:
    hourly_average = train.groupby("hr")[TARGET].mean()
    return mae(other[TARGET], other["hr"].map(hourly_average))


def split_three(
    df: pd.DataFrame, val_start: str = "2012-04-01", test_start: str = "2012-07-01"
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (train, validation, test) by `dteday`. Each start date belongs to the later part."""
    raise NotImplementedError  # TODO 1


def train_model(train: pd.DataFrame, **params) -> HistGradientBoostingRegressor:
    """Return a HistGradientBoostingRegressor fitted on FEATURES and TARGET.

    Pass `params` to the model. Also set random_state=42 (same result every run) and
    early_stopping=False (otherwise it holds back random rows on its own).
    """
    raise NotImplementedError  # TODO 2


def score(model: HistGradientBoostingRegressor, df: pd.DataFrame) -> float:
    """MAE of the model on the rows in `df`."""
    raise NotImplementedError  # TODO 3


def objective(trial: optuna.Trial, train: pd.DataFrame, val: pd.DataFrame) -> float:
    """One attempt: suggest settings, train on `train`, return the MAE on `val`.

    Suggest these, with these names:
      learning_rate   float, 0.01 to 0.3, log=True
      max_iter        int, 50 to 500
      max_leaf_nodes  int, 8 to 128
    """
    raise NotImplementedError  # TODO 4


def tune(train: pd.DataFrame, val: pd.DataFrame, n_trials: int = 30) -> dict:
    """Run a study that minimises `objective` and return the best settings.

    Use sampler=optuna.samplers.TPESampler(seed=42) so every run gives the same result.
    `study.optimize` takes a function of `trial` only.
    """
    raise NotImplementedError  # TODO 5


def final_score(train: pd.DataFrame, val: pd.DataFrame, test: pd.DataFrame, params: dict) -> float:
    """Retrain on train and validation together, return the MAE on test."""
    raise NotImplementedError  # TODO 6


def hourly_profile(train: pd.DataFrame) -> pd.DataFrame:
    """Average `cnt` per hour, split by day type.

    The result has one row per `hr` and one column per `workingday` value (0 and 1).
    """
    raise NotImplementedError  # TODO 7


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of `df` with a `rush_hour` column: 1 on working days at 7, 8, 17 and 18, else 0.

    Check that your table from `hourly_profile` agrees with these hours. Do not change `df`.
    """
    raise NotImplementedError  # TODO 8


# Given: train a default model on any list of columns.
def val_mae_with(train: pd.DataFrame, val: pd.DataFrame, columns: list[str]) -> float:
    model = HistGradientBoostingRegressor(random_state=42, early_stopping=False)
    model.fit(train[columns], train[TARGET])
    return mae(val[TARGET], model.predict(val[columns]))


def main() -> None:
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    train, val, test = split_three(load_data())
    print(f"rows: train {len(train)}, validation {len(val)}, test {len(test)}")

    print(f"validation MAE  baseline {baseline_mae(train, val):6.1f}")
    print(f"validation MAE  default  {score(train_model(train), val):6.1f}")

    print("\naverage rentals per hour (columns: workingday)")
    print(hourly_profile(train).round().to_string())
    with_feature = val_mae_with(add_features(train), add_features(val), FEATURES + ["rush_hour"])
    print(f"validation MAE  default + rush_hour {with_feature:6.1f}\n")

    best = tune(train, val)
    print(f"validation MAE  tuned    {score(train_model(train, **best), val):6.1f}")
    print(f"best settings: {best}")

    # Look at this only after you have finished choosing.
    print(f"test MAE        final    {final_score(train, val, test, best):6.1f}")


if __name__ == "__main__":
    main()
