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
