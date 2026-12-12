"""Stage 05: the Airflow DAG. Airflow only orders and watches the steps; the work is in pipeline.py.

A DAG (directed acyclic graph) is a set of tasks plus the order they must run in.
Check:  airflow dags test bike_demand_pipeline      (in the Airflow environment, see the README)
"""

from datetime import datetime
from pathlib import Path

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

ROOT = Path(__file__).parents[2]
PYTHON = ROOT / ".venv" / "bin" / "python"  # the project's venv, where pandas and MLflow live


def step(name: str) -> BashOperator:
    """One task = one pipeline.py step, run in the project venv."""
    return BashOperator(
        task_id=name,
        bash_command=f"cd {ROOT} && {PYTHON} 05_pipelines/pipeline.py {name}",
        retries=1,  # try once more if the step fails
    )


with DAG(
    dag_id="bike_demand_pipeline",
    schedule="@daily",  # continuous training: retrain every day
    start_date=datetime(2026, 1, 1),
    catchup=False,  # do not run for every day since start_date
    tags=["mlops-course"],
):
    clean, validate, train, gate, export = (step(n) for n in ["clean", "validate", "train", "gate", "export"])

    clean >> validate >> train >> gate >> export
