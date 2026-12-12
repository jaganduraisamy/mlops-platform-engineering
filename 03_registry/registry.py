"""Stage 03: track runs and version models with MLflow. Fill the TODOs in order.

Check:  pytest 03_registry -x
Run:    python 03_registry/registry.py     (from the repo root)
"""

import sys
from pathlib import Path

import mlflow
import mlflow.sklearn
from mlflow import MlflowClient

# Reuse stage 01: data loading, the split, and the model.
sys.path.insert(0, str(Path(__file__).parents[1] / "01_training"))
import training as tr  # noqa: E402

TRACKING_URI = "sqlite:///mlflow.db"  # a database file in the folder you run from
EXPERIMENT = "bike-demand"
MODEL_NAME = "bike-demand-model"
ALIAS = "champion"  # the alias that means "the version in production"

# MLflow saves sklearn models in the safe `skops` format, which refuses types it has not vetted.
# We trained this model ourselves, so we trust this one type that HistGradientBoosting uses.
TRUSTED_TYPES = ["sklearn.ensemble._hist_gradient_boosting.predictor.TreePredictor"]


# Given: point MLflow at the database and pick the experiment (created if missing).
def setup(uri: str = TRACKING_URI, experiment: str = EXPERIMENT) -> None:
    mlflow.set_tracking_uri(uri)
    mlflow.set_experiment(experiment)


def train_and_log(train, val, params: dict, run_name: str) -> str:
    """Train a model, record it as one MLflow run, and return the run id.

    Inside `with mlflow.start_run(run_name=run_name) as run:`
      - log the settings:    mlflow.log_params(params)
      - log the result:      mlflow.log_metric("val_mae", ...)   (MAE on `val`, use tr.score)
      - save the model:      mlflow.sklearn.log_model(model, name="model")
    Train with tr.train_model(train, **params). The run id is `run.info.run_id`.
    """
    with mlflow.start_run(run_name=run_name) as run:
        model = tr.train_model(train, **params)
        mlflow.log_params(params)
        mlflow.log_metric("val_mae", tr.score(model, val))
        mlflow.sklearn.log_model(model, name="model", skops_trusted_types=TRUSTED_TYPES)
        return run.info.run_id


def best_run(experiment: str = EXPERIMENT) -> str:
    """Return the run id of the run with the lowest `val_mae` in `experiment`.

    mlflow.search_runs(experiment_names=[...], order_by=["metrics.val_mae ASC"], max_results=1)
    returns a DataFrame with one row per run and a `run_id` column.
    """
    runs = mlflow.search_runs(
        experiment_names=[experiment], order_by=["metrics.val_mae ASC"], max_results=1
    )
    return runs.iloc[0]["run_id"]


def register(run_id: str, name: str = MODEL_NAME) -> int:
    """Add the model saved by run `run_id` to the registry as a new version of `name`.

    mlflow.register_model(f"runs:/{run_id}/model", name) returns a ModelVersion;
    its `.version` is a string. Return it as an int.
    """
    return int(mlflow.register_model(f"runs:/{run_id}/model", name).version)


def promote(name: str, version: int, alias: str = ALIAS) -> None:
    """Point `alias` at `version`. An alias is a movable label on one version.

    MlflowClient().set_registered_model_alias(name, alias, version)
    """
    MlflowClient().set_registered_model_alias(name, alias, version)


def load_champion(name: str = MODEL_NAME):
    """Load the model that the `champion` alias points at.

    mlflow.sklearn.load_model(f"models:/{name}@{ALIAS}")
    """
    return mlflow.sklearn.load_model(f"models:/{name}@{ALIAS}")


def rollback(name: str = MODEL_NAME) -> int:
    """Move `champion` back to the version just before the current one. Return that version.

    MlflowClient().get_model_version_by_alias(name, ALIAS).version is the current one (an int or a string, depending on the MLflow version).
    """
    current = int(MlflowClient().get_model_version_by_alias(name, ALIAS).version)
    promote(name, current - 1)
    return current - 1


def main() -> None:
    setup()
    train, val, test = tr.split_three(tr.load_data())

    # Three attempts, each one run.
    attempts = [
        {"learning_rate": 0.3, "max_iter": 50},
        {"learning_rate": 0.1, "max_iter": 200},
        {"learning_rate": 0.05, "max_iter": 300, "max_leaf_nodes": 64},
    ]
    for i, params in enumerate(attempts):
        train_and_log(train, val, params, f"attempt-{i}")

    # Register the best and put it in production.
    v1 = register(best_run())
    promote(MODEL_NAME, v1)
    print(f"version {v1} is champion, test MAE {tr.score(load_champion(), test):.1f}")

    # A new candidate arrives and goes live.
    run_id = train_and_log(train, val, {"learning_rate": 0.02, "max_iter": 100}, "attempt-3")
    v2 = register(run_id)
    promote(MODEL_NAME, v2)
    print(f"version {v2} is champion, test MAE {tr.score(load_champion(), test):.1f}")

    # It is worse. Roll back.
    print(f"rolled back to version {rollback()}, test MAE {tr.score(load_champion(), test):.1f}")


if __name__ == "__main__":
    main()
