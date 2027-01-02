# mlops-platform-engineering

Learning MLOps from the basics, with open-source tools: build a model, then run it, from laptop to a local Kubernetes cluster. Plan: [ROADMAP.md](ROADMAP.md).

Learning project, not production code.

## Running example

Predict hourly bike rental demand. The data is not stored in Git.

## Data credit

[Bike Sharing dataset](https://archive.ics.uci.edu/dataset/275/bike+sharing+dataset), Hadi Fanaee-T, UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## Setup

Needs Python 3.12. Each stage has its own `requirements.txt`, added when the stage starts.

```bash
python3.12 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -r 00_foundations/requirements.txt
```

Later stages add their own tools:

- Stage 04 needs Docker and [k6](https://k6.io) installed on your machine (`brew install k6`).
- Stage 05 runs Airflow in a second environment, `.venv-airflow`, because its packages conflict with the project's. The README of the stage has the steps.
- The CI workflow in `.github/workflows/ci.yml` runs the stage tests on GitHub.
- Stage 07 has its own environment, `.venv-07`, because Feast does not support pandas 3 yet. It runs Kafka and Redis with `docker-compose` (start the container runtime first, for example `colima start`). The README of the stage has the steps.
- Stage 08 is plain Python, except an optional part that runs Marquez (Docker) and the Airflow OpenLineage provider in `.venv-airflow`. Its README has the steps.
- Stage 09 needs `kubectl`, `helm` and a local kind cluster (it uses its own namespace, `mlops`). MLflow alone uses about 2 GB of memory. The README of the stage has the steps.
