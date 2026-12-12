# 03: Tracking and registry

Stage 01 tried many settings and kept the best in your head. A platform needs that written down: which settings, which data, which score, which file. This stage records every attempt and keeps a numbered history of models you can promote and roll back.

## Experiment tracking

[MLflow](https://mlflow.org) stores attempts in a database:

| Term | Meaning |
|---|---|
| **Experiment** | a named group of attempts, here `bike-demand` |
| **Run** | one attempt |
| **Parameters** | the settings of a run (`learning_rate`, ...) |
| **Metrics** | the results of a run (`val_mae`) |
| **Artifacts** | files a run saves, such as the trained model |

You can then answer "which run produced this model, with what settings?" months later.

## Model registry

Runs are attempts. The **registry** is the list of models you intend to use:

- A **registered model** is a name, here `bike-demand-model`.
- Each registration adds a numbered **version** (1, 2, 3, ...). Versions never change.
- An **alias** is a movable label on one version. `champion` means "the version in production".

**Promotion** moves the alias to a newer version. **Rollback** moves it back. Nothing is retrained or copied, only the label moves. Consumers load `models:/bike-demand-model@champion` and get whatever champion points at, so a promotion or rollback needs no code change on their side. Stage 04 serves from this.

Older MLflow used fixed stages (Staging, Production). Aliases replaced them.

## Where things are stored

`TRACKING_URI = "sqlite:///mlflow.db"`: run records and the registry live in `mlflow.db`, in the folder you run from. Saved models go in `mlartifacts/`. Both are git-ignored. Run everything from the repo root so the files are always in the same place. Later stages replace this with an MLflow server on Kubernetes (stage 09).

## Exercise

Run from the repo root with the venv active. This stage uses the raw data (`data/hour.csv`) like stage 01.

1. Install (adds MLflow, a large download):

```bash
pip install -r 03_registry/requirements.txt
```

2. Fill the TODOs 1 to 6 in `registry.py`, in order. Check as you go:

```bash
pytest 03_registry -x
```

3. Run it:

```bash
python 03_registry/registry.py
```

You should see version 1 promoted, version 2 promoted, then a rollback to version 1.

4. Look at it in the MLflow UI, then open http://127.0.0.1:5000:

```bash
mlflow ui --backend-store-uri sqlite:///mlflow.db
```

Find the 4 runs and sort them by `val_mae`. Open the Models tab and look at the two versions and where the `champion` alias sits. Stop the UI with Ctrl+C.

5. Run `registry.py` a second time. Models now have versions 3 and 4. Check the Models tab to see why.

## Answer these before moving on

1. What does a run record that a plain script printout does not?
2. Why register a model instead of just keeping the file from the best run?
3. Why does a consumer load `@champion` and not `version 2`?
4. Rollback moved only a label. Why is that safer and faster than retraining the old model?
5. Version 2 here was worse than version 1 on validation, yet it was promoted. What check belongs before promotion, and which stage builds it?

## Not here

Serving the model (stage 04), promoting automatically only if better (stage 05), an MLflow server on Kubernetes (stage 09), model cards and approvals (stage 08).
