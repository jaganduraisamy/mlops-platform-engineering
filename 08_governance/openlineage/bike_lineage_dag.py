"""Stage 08, optional: the stage 05 DAG again, with the data each task reads and writes declared.

Airflow's OpenLineage provider sends an event when a task starts and when it ends. For a shell command
it cannot see what the command touches, so `inlets` (read) and `outlets` (written) say it. Marquez then
draws: raw data -> clean -> candidate model -> champion -> serving files. The `quality` task adds the numbers.

Run (see the README of the stage):  airflow dags test bike_demand_lineage
"""

from datetime import datetime
from pathlib import Path

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG, Asset

ROOT = Path(__file__).parents[2]
PYTHON = ROOT / ".venv" / "bin" / "python"

# The things the pipeline reads and writes. The name is what Marquez shows.
raw = Asset(name="raw_hour", uri=f"file://{ROOT}/data/hour.csv")
clean_data = Asset(name="clean_hour", uri=f"file://{ROOT}/data/clean/hour.csv")
# The MLflow registry is not a file, but OpenLineage only understands schemes such as file://, s3:// and
# postgres://. A made-up path inside mlflow.db keeps the models in the graph. An unknown scheme is dropped.
candidate = Asset(name="mlflow_candidate", uri=f"file://{ROOT}/mlflow.db/bike-demand-model/candidate")
champion = Asset(name="mlflow_champion", uri=f"file://{ROOT}/mlflow.db/bike-demand-model/champion")
serving_files = Asset(name="serving_model_files", uri=f"file://{ROOT}/04_serving/model")


def step(name: str, reads: list[Asset], writes: list[Asset]) -> BashOperator:
    return BashOperator(
        task_id=name,
        bash_command=f"cd {ROOT} && {PYTHON} 05_pipelines/pipeline.py {name}",
        inlets=reads,
        outlets=writes,
    )


with DAG(
    dag_id="bike_demand_lineage",
    schedule=None,  # started by hand: this DAG is for looking at lineage, not for retraining
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["mlops-course", "lineage"],
):
    clean = step("clean", [raw], [clean_data])
    validate = step("validate", [clean_data], [])
    # Not a pipeline.py step: it measures the clean data and sends the numbers to Marquez (quality_facets.py).
    quality = BashOperator(
        task_id="quality",
        bash_command=f"cd {ROOT} && {PYTHON} 08_governance/openlineage/quality_facets.py",
        inlets=[clean_data],
    )
    train = step("train", [clean_data], [candidate])
    gate = step("gate", [candidate], [champion])
    export = step("export", [champion], [serving_files])

    clean >> validate >> quality >> train >> gate >> export
