# 05: Pipelines

Stages 01 to 04 each worked by hand: you ran a script, looked at the output, decided. A platform does this loop without you, on a schedule, and refuses to ship what is not good. This stage turns the loop into steps, orders them with Airflow, and guards the code with GitHub Actions.

## The loop

```
clean  ->  validate  ->  train  ->  gate  ->  export  ->  (build image)
stage 02   stage 02      stage 03   new      stage 04      stage 04
                                    here
```

| Step | What it does | Stops the run when |
|---|---|---|
| clean | raw to clean file | the script errors |
| validate | data rules (Great Expectations) | any rule fails, so no bad data reaches training |
| train | new model, registered as a new version, not promoted | the script errors |
| gate | **promote only if better** than the current champion | never fails: it decides, "no" is a valid answer |
| export | champion into the serving folder | no champion exists |

The gate fixes the gap you saw in stage 03, where a worse version 2 went live because nothing checked it. Both models are scored on the same validation rows, so the comparison is fair.

## Orchestration and Airflow

An **orchestrator** runs steps in order, retries them, runs them on a schedule, and shows what failed. [Apache Airflow](https://airflow.apache.org) describes this as a **DAG** (directed acyclic graph): tasks, plus arrows saying "this runs after that".

- A **task** is one unit of work. Here each task runs one `pipeline.py` step.
- `schedule="@daily"` runs the DAG every day. That is **continuous training**: the model is rebuilt as data arrives, without anyone starting it.
- `retries=1` tries a failed task once more, which covers temporary problems.
- `catchup=False` skips the days between `start_date` and now.

Airflow does not do the work. It only calls `pipeline.py`. Keeping the logic in plain functions you can test (this stage has tests) and the ordering in Airflow is the design to copy. Replace Airflow with another orchestrator, such as Kubeflow, and the steps stay the same.

A good step is **idempotent**: running it twice leaves the same result as running it once, so a retry is safe. `clean` is. `train` is not quite, since each run adds a version, which is why the gate decides what goes live.

## CI and CD with GitHub Actions

| | Triggered by | Question | Here |
|---|---|---|---|
| **CI** (continuous integration) | a change to the code | do the tests still pass? | job `test` |
| **CD** (continuous delivery) | a change that passed CI | can we build and ship it? | job `build-image` |
| **CT** (continuous training) | time, new data, or drift | is there a better model? | the Airflow DAG |

[GitHub Actions](https://docs.github.com/actions) runs the workflow in `.github/workflows/ci.yml` on GitHub's machines. Airflow answers to the clock and the data, Actions answers to code changes. A real platform needs both.

`build-image` is started by hand (Actions tab, "Run workflow"), because it downloads data and trains a model first. It builds the image but does not publish it.

## Exercise

Run from the repo root with the venv active. The pipeline uses the same registry (`mlflow.db`) as stages 03 and 04.

1. Install (adds nothing new beyond earlier stages, but gathers them):

```bash
pip install -r 05_pipelines/requirements.txt
```

2. Fill TODOs 1 to 5 in `pipeline.py`, in order. Check as you go:

```bash
pytest 05_pipelines -x
```

3. Run one step at a time and read each output:

```bash
python 05_pipelines/pipeline.py clean
python 05_pipelines/pipeline.py validate
python 05_pipelines/pipeline.py train
python 05_pipelines/pipeline.py gate
python 05_pipelines/pipeline.py export
```

4. Make the gate say no, then yes. A weak model must not go live; a stronger one must.

```bash
python 05_pipelines/pipeline.py train --learning-rate 0.01 --max-iter 20
python 05_pipelines/pipeline.py gate
python 05_pipelines/pipeline.py train --learning-rate 0.1 --max-iter 400
python 05_pipelines/pipeline.py gate
```

Check the champion in the MLflow UI (`mlflow ui --backend-store-uri sqlite:///mlflow.db`).

5. Break the data on purpose, as in stage 02, and see the pipeline stop before training:

```bash
python 05_pipelines/pipeline.py clean
```

Open `data/clean/hour.csv` and change one `hr` value to 25, then:

```bash
python 05_pipelines/pipeline.py validate; echo "exit code: $?"
```

It must print the failed rule and `exit code: 1`. Rebuild the file with `clean` again afterwards.

6. Fill TODO 6 in `dags/bike_dag.py`, then fill TODO 7 in `.github/workflows/ci.yml`.

7. Airflow. It needs its own virtual environment, because it brings many packages that conflict with the project's. The DAG calls the project's venv for the real work. Use Python 3.12, and check the install page of the Airflow docs, since the constraint link is tied to the version:

```bash
python3.12 -m venv .venv-airflow
source .venv-airflow/bin/activate
pip install "apache-airflow==3.4.1" --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.4.1/constraints-3.12.txt"
```

```bash
export AIRFLOW_HOME=$PWD/05_pipelines/airflow_home
export AIRFLOW__CORE__DAGS_FOLDER=$PWD/05_pipelines/dags
export AIRFLOW__CORE__LOAD_EXAMPLES=False
airflow dags list
airflow dags test bike_demand_pipeline
```

`dags test` runs the whole DAG once in your terminal. Then start the web UI:

```bash
airflow standalone
```

Open http://localhost:8080 and sign in as `admin`. The password is printed at startup, where it can scroll away under the logs. It is also saved in `05_pipelines/airflow_home/simple_auth_manager_passwords.json.generated`.

Click **Dags** in the left menu. A new DAG starts **paused**: switch it on, then trigger it, and watch the tasks turn green in order. If the list looks empty, wait 30 seconds, refresh, and clear any filter (set it to show all DAGs, not only active ones). The `export` lines only last for one terminal, so set them again in each new one. Stop with Ctrl+C, then run `deactivate`.

8. Push your work and look at the Actions tab on GitHub. `test` runs on every push. Start `build-image` by hand and read its log.

## Answer these before moving on

1. Why is the gate a step of its own, and why does it exit successfully when it says no?
2. Why does `validate` come before `train`, and what does a non-zero exit do to the DAG?
3. What is the difference between CI, CD and CT? Which tool covers which here?
4. Why keep the logic in `pipeline.py` and not inside the DAG file?
5. The gate compares on validation rows. What could go wrong if the candidate had been tuned on those same rows, and what extra check would you add before a real promotion?

## Not here

Triggering on new data or drift, rolling or canary releases (stage 10), a hosted Airflow (Cloud Composer, MWAA), secrets handling in CI (stage 08), publishing the image to a registry.
