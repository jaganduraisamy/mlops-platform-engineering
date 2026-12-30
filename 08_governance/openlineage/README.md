# 08 (optional): automatic lineage with OpenLineage and Marquez

`lineage.py` records lineage by hand: you tag a run. Here the pipeline reports it by itself.

| Piece | Job | Here |
|---|---|---|
| **OpenLineage** | A standard for events: "job X read dataset A and wrote dataset B, and it succeeded". | Airflow's OpenLineage provider sends them |
| **Marquez** | A server that stores the events and draws the graph. Any other OpenLineage backend (DataHub, OpenMetadata) could replace it. | three containers: Postgres, API, web UI |

```
Airflow task start/end --(OpenLineage events)--> Marquez API --> graph in the browser
```

## What you get, and what you do not

You get the order of jobs, which datasets each one read and wrote, run times and failures, and a graph you can click through. It answers "this file is wrong, what depends on it?" and "which jobs made the files in `04_serving/model`?".

You do not get quality or drift numbers unless a job sends them (see below). You do not get the data version or the commit. A graph says that `train` read `clean/hour.csv`, not which version of it. Hand tags (`lineage.py`) and automatic events (this) answer different questions, so a real platform uses both.

Airflow cannot see inside a shell command, so `bike_lineage_dag.py` declares what each task reads (`inlets`) and writes (`outlets`). OpenLineage only understands some URI schemes (`file://`, `s3://`, `postgres://` and a few more) and silently drops others, so the two MLflow models are written as `file://` paths. A real integration with an operator it knows (SQL, Spark, dbt) reads the datasets itself.

## Run it

From the repo root. Docker (Colima) must be running. Airflow runs in `.venv-airflow` (stage 05), and the pipeline steps run in the project venv as before.

1. Start Marquez. The first start pulls three images:

```bash
docker-compose -f 08_governance/openlineage/compose.yaml up -d
```

The ports are 5050 for the API (5000 is taken by AirPlay on macOS) and 3100 for the UI (3000 is Grafana from stage 06).

2. Add the provider to the Airflow environment (one time):

```bash
source .venv-airflow/bin/activate
pip install apache-airflow-providers-openlineage --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.4.1/constraints-3.12.txt"
```

3. Run the DAG once. It runs the real stage 05 steps, so it adds one training run to `mlflow.db`; the gate promotes only a strictly better model:

```bash
export AIRFLOW_HOME=$PWD/05_pipelines/airflow_home
export AIRFLOW__CORE__DAGS_FOLDER=$PWD/08_governance/openlineage
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__OPENLINEAGE__NAMESPACE=bike-mlops
export AIRFLOW__OPENLINEAGE__TRANSPORT='{"type":"http","url":"http://localhost:5050"}'
export NO_PROXY='*' OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES
airflow dags test bike_demand_lineage
```

The last two variables are for macOS. Without them the events are sent from a forked process that hangs: the run took 11 minutes and only the DAG-level event arrived. With them it takes about 25 seconds.

4. Open http://localhost:3100. Choose the namespace `bike-mlops` (jobs) or `file` (datasets). Click the dataset `04_serving/model`, then its lineage view, and follow the arrows back to `data/hour.csv`. Or ask the API:

```bash
python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:5050/api/v1/namespaces/bike-mlops/jobs').read()[:300])"
```

5. Break it on purpose: in `data/clean/hour.csv` change one `hr` to 25, run the DAG again, and find the failed `validate` run in the UI. Then run `python 05_pipelines/pipeline.py clean` to rebuild the file.

6. Clean up. `-v` also deletes the stored events:

```bash
docker-compose -f 08_governance/openlineage/compose.yaml down -v
```

## Quality and drift in Marquez

Marquez does not measure anything. It stores what a job reports, as **facets**: named blocks of metadata on a dataset. The graph alone says nothing about the data, so `quality_facets.py` (the `quality` task, after `validate`) measures the clean data and reports:

| Facet | Holds | Comes from |
|---|---|---|
| `schema` | the 18 columns and their types | the file |
| `dataQualityMetrics` | row count, and per number column: nulls, distinct values, min, max, sum | the file |
| `dataQualityAssertions` | the 7 rules of stage 02, each passed or not | Great Expectations (`02_data/validate.py`) |
| `bike_drift` (custom) | PSI per column and the columns above 0.25, on `data/prod_log.csv` | `06_monitoring/drift.py`, if `traffic.py` has run |

There is no standard drift facet, so that one is our own and Marquez simply stores it. Marquez also keeps one value per dataset version: it does not chart a number over time or alert. Time series and alerts stay in Prometheus and Grafana (stage 06). Marquez answers "which data, which job, which rule failed", and Grafana answers "is it getting worse".

Read them back from the API (the UI shows the schema fields on the dataset page; I did not check how it renders the facets, so use the API as the sure way):

```bash
python - <<'EOF'
import json, urllib.parse, urllib.request
from pathlib import Path
name = urllib.parse.quote(str(Path("data/clean/hour.csv").resolve()), safe="")
facets = json.load(urllib.request.urlopen(f"http://localhost:5050/api/v1/namespaces/file/datasets/{name}"))["facets"]
print(json.dumps(facets["dataQualityAssertions"]["assertions"], indent=1))
print(facets["dataQualityMetrics"]["rowCount"])
EOF
```

Change `prod_log` to see drift: `python 06_monitoring/traffic.py --n 1000 --shift-temp 0.3`, rerun the DAG, and read `bike_drift` on `data/prod_log.csv`. Break a rule (step 5) and see `success: false` on the assertion.

The tests of the facet builders need neither Marquez nor Airflow: `pytest 08_governance`.

## Notes

- If you change the URI of an asset that already ran, Airflow refuses the task ("inactive assets"). Give the asset a new `name`.
- Task events are sent a moment after the task ends, so wait a few seconds before reading the API.
- Not tested here: `airflow standalone` with the UI and a schedule, only `airflow dags test`.

## Answer these

1. What does the graph tell you that `lineage.py` does not, and the other way round?
2. A bug is found in `clean`. Which datasets and jobs are affected, and where do you read that?
3. Why do the tasks need `inlets` and `outlets` here, when a Spark or SQL task would not?
4. Drift is shown in Marquez and in Grafana. What does each one give you that the other does not?
