"""Stage 05: the whole loop as steps you can run one at a time. Fill the TODOs in order.

Check:  pytest 05_pipelines -x
Run:    python 05_pipelines/pipeline.py run          (every step, in order)
        python 05_pipelines/pipeline.py train --learning-rate 0.05 --max-iter 300
Steps:  clean, validate, train, gate, export, run

Each step is its own command so an orchestrator (Airflow, in dags/bike_dag.py) can run, retry and
watch them one by one. The steps reuse your earlier stages: 02 clean and validate, 01 and 03 train
and register, 04 export.
"""

import argparse
import sys
from pathlib import Path

import mlflow
import pandas as pd

ROOT = Path(__file__).parents[1]
for stage in ["01_training", "02_data", "03_registry", "04_serving"]:
    sys.path.insert(0, str(ROOT / stage))
import clean as cl  # noqa: E402
import registry as rg  # noqa: E402
import serve as sv  # noqa: E402
import training as tr  # noqa: E402
import validate as va  # noqa: E402

CLEAN = cl.CLEAN
DEFAULT_PARAMS = {"learning_rate": 0.1, "max_iter": 200}


# Given: step 1, rebuild the clean file from raw (stage 02).
def clean_data() -> None:
    raw = pd.read_csv(cl.RAW, parse_dates=["dteday"])
    print(f"saved {cl.write_clean(cl.clean(raw))}")


def check_data(path: Path = CLEAN) -> None:
    """Step 2: stop the pipeline when the clean data breaks a rule.

    Run va.failures on the CSV at `path`. If it returns problems, print them and call
    sys.exit(1) (a non-zero exit is how an orchestrator learns the step failed). Otherwise print
    "data check passed".
    """
    problems = va.failures(pd.read_csv(path))
    if problems:
        print("data check FAILED:")
        for problem in problems:
            print(f"  {problem}")
        sys.exit(1)
    print("data check passed")


def train_candidate(params: dict, path: Path = CLEAN) -> int:
    """Step 3: train a new model and add it to the registry as a new version. Do NOT promote it.

    Load the data with tr.load_data(path), split with tr.split_three, record one run with
    rg.train_and_log(train, val, params, "pipeline"), register it with rg.register(run_id).
    Return the new version number.
    """
    train, val, _ = tr.split_three(tr.load_data(path))
    run_id = rg.train_and_log(train, val, params, "pipeline")
    return rg.register(run_id)


def latest_version(name: str = rg.MODEL_NAME) -> int:
    """The highest version number registered under `name`.

    MlflowClient().search_model_versions(f"name='{name}'") returns the versions; each has a
    `.version`, as an int or a string depending on the MLflow version, so convert it with int().
    """
    versions = rg.MlflowClient().search_model_versions(f"name='{name}'")
    return max(int(v.version) for v in versions)


def val_mae(version: int, val: pd.DataFrame, name: str = rg.MODEL_NAME) -> float:
    """MAE on `val` of one registered version.

    Load it with mlflow.sklearn.load_model(f"models:/{name}/{version}") and score with tr.score.
    """
    model = mlflow.sklearn.load_model(f"models:/{name}/{version}")
    return tr.score(model, val)


def promote_if_better(val: pd.DataFrame, name: str = rg.MODEL_NAME) -> bool:
    """Step 4, the gate: promote the newest version only if it beats the current champion.

    candidate = latest_version(name). The champion is the version the alias points at:
    int(rg.MlflowClient().get_model_version_by_alias(name, rg.ALIAS).version). When no alias
    exists yet, that call raises mlflow.exceptions.MlflowException: then there is no champion,
    so promote the candidate. Otherwise promote (rg.promote) only when the candidate's
    val_mae is strictly lower than the champion's.

    Print what you decided and both MAE values. Return True if you promoted, else False.
    """
    candidate = latest_version(name)
    try:
        champion = int(rg.MlflowClient().get_model_version_by_alias(name, rg.ALIAS).version)
    except mlflow.exceptions.MlflowException:  # no alias yet: nothing to beat
        rg.promote(name, candidate)
        print(f"no champion yet: promoted version {candidate}")
        return True

    new, old = val_mae(candidate, val, name), val_mae(champion, val, name)
    if new < old:
        rg.promote(name, candidate)
        print(f"promoted version {candidate} (MAE {new:.1f}) over champion {champion} (MAE {old:.1f})")
        return True
    print(f"kept champion {champion} (MAE {old:.1f}); candidate {candidate} is not better (MAE {new:.1f})")
    return False


# Given: step 5, copy the champion out for the Docker image (stage 04).
def export_model() -> None:
    print(f"exported to {sv.export_champion()}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=["clean", "validate", "train", "gate", "export", "run"])
    parser.add_argument("--learning-rate", type=float, default=DEFAULT_PARAMS["learning_rate"])
    parser.add_argument("--max-iter", type=int, default=DEFAULT_PARAMS["max_iter"])
    args = parser.parse_args()
    params = {"learning_rate": args.learning_rate, "max_iter": args.max_iter}

    rg.setup()
    steps = {
        "clean": clean_data,
        "validate": check_data,
        "train": lambda: print(f"registered version {train_candidate(params)}"),
        "gate": lambda: promote_if_better(tr.split_three(tr.load_data(CLEAN))[1]),
        "export": export_model,
    }
    for name in steps if args.step == "run" else [args.step]:
        print(f"--- {name}")
        steps[name]()


if __name__ == "__main__":
    main()
