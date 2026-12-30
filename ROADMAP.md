# Roadmap

Understand how a model is built, then run it as a platform engineer, from laptop to a local Kubernetes cluster. The repo holds the core parts of MLOps and tools commonly used for them, and ends at stage 10.

## How each stage works

1. Read the stage README
2. Fill the TODOs in the starter files
3. Run the self-check tests
4. Review, then commit

Dependencies are added per stage, when the stage starts.

## A. ML basics

| Stage | Concepts | Tools |
|---|---|---|
| [`00_foundations`](00_foundations/README.md) | What MLOps is, how it differs from DevOps, roles, lifecycle; features, labels, train/test, overfitting, metrics | pandas, scikit-learn, pytest |
| [`01_training`](01_training/README.md) | Validation set, gradient boosting, hyperparameter tuning, exploring data, feature engineering, CPU vs GPU | scikit-learn, Optuna |

## B. MLOps on the laptop

| Stage | Concepts | Tools |
|---|---|---|
| [`02_data`](02_data/README.md) | Ingestion, ETL, raw and clean layers, cleaning, data validation, versioning | pandas, Great Expectations, DVC, pytest |
| [`03_registry`](03_registry/README.md) | Experiments, artifacts, model versions, promotion, rollback | MLflow |
| [`04_serving`](04_serving/README.md) | Online vs batch, version upgrades, load test | FastAPI, Docker, k6 |
| [`05_pipelines`](05_pipelines/README.md) | Orchestration, CI, CD, continuous training, promote only if better, full loop end to end | Airflow, GitHub Actions |
| [`06_monitoring`](06_monitoring/README.md) | Latency, errors, data drift, model drift, alerts, runbook | Prometheus, Grafana |
| [`07_features_streaming`](07_features_streaming/README.md) | Feature store, training/serving skew, streaming data | Feast, Redis, Kafka, Docker Compose |
| [`08_governance`](08_governance/README.md) | Model card, data and model lineage, secrets and access | MLflow tags, Great Expectations facets, a secret scan, a role policy, OpenLineage and Marquez (optional) |

## C. Kubernetes (local kind cluster)

| Stage | Concepts | Tools |
|---|---|---|
| [`09_k8s_deploy`](09_k8s_deploy/README.md) | MLflow and the model API on a cluster, resources, probes, autoscaling | kind, Helm, HPA |
| [`10_k8s_release`](10_k8s_release/README.md) | GitOps, canary a new model, roll back on bad metrics; closing check of the whole loop | Argo CD, Argo Rollouts |

**Closing check (end of stage 10):** take one change from data to a canary release, break it, and roll it back. Then draw the whole flow in the README.

## Not covered

- LLMOps, and running and benchmarking open models: a separate repo
- Kubeflow and KServe: they repeat what stages 05 and 04 teach
- Cloud platforms such as Vertex AI
- Data too big for one machine (Spark), predictive scaling
- Deep learning, GPU training, a survey of model families
- Service mesh, Vault, chaos testing: platform topics

## Licences

- Grafana and k6 are AGPL-3.0: fine to use unmodified; read the licence before modifying and offering them as a service
- Redis 8 is offered under AGPL-3.0 among other licences: the same note applies
- Docker Engine is open source; Docker Desktop has its own terms. Colima is an open-source option on macOS
- GitHub Actions is a hosted service, not an open-source tool

## Reading

- [Google Machine Learning Crash Course](https://developers.google.com/machine-learning/crash-course)
- [MLOps Zoomcamp syllabus](https://github.com/DataTalksClub/mlops-zoomcamp)
- [MLflow model registry workflows](https://mlflow.org/docs/latest/ml/model-registry/workflow.html)
