# Roadmap

Understand how a model is built, then run it as a platform engineer, from laptop to a local Kubernetes cluster. Every tool is taught from the basics.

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
| [`08_governance`](08_governance/README.md) | Access, secrets, privacy, retention, lineage, model card, GDPR, HIPAA, PCI | Notes and checks |

## C. Kubernetes (local kind cluster)

| Stage | Concepts | Tools |
|---|---|---|
| [`09_k8s_deploy`](09_k8s_deploy/README.md) | MLflow and the model API on a cluster, resources, probes, autoscaling, traces, SLOs and error budgets | kind, Helm, Kustomize, HPA, OpenTelemetry, Pyrra |
| [`10_k8s_release`](10_k8s_release/README.md) | GitOps, canary a new model, roll back on bad metrics | Argo CD, Argo Rollouts |
| [`11_kubeflow`](11_kubeflow/README.md) | The stage 05 loop as a Kubernetes pipeline, compared with Airflow | Kubeflow Pipelines (standalone) |
| [`12_kserve`](12_kserve/README.md) | Serve from the registry, compare with your own API | KServe |
| [`13_predictive_scaling`](13_predictive_scaling/README.md) | Seasonality, forecast load, scale before the peak, compare with HPA alone | Prophet, HPA, k6 |

## D. Cloud (optional)

Needs your own GCP account and costs money. Vertex AI and Gemini are paid, closed services: the one exception to the open-source rule.

| Stage | Concepts | Tools |
|---|---|---|
| [`14_vertex_ai`](14_vertex_ai/README.md) | Train, register, deploy the same model, then delete everything | Vertex AI, Vertex AI Pipelines, Gemini, ADK, OpenTofu |

## E. LLMOps

An extension: MLOps does not require an LLM. May later move to a separate AI agent repo.

| Stage | Concepts | Tools |
|---|---|---|
| [`15_llm_gateway`](15_llm_gateway/README.md) | Local model, routing, per-team keys, token and cost limits | Ollama, LiteLLM |
| [`16_rag_agents`](16_rag_agents/README.md) | Embeddings, vector search, RAG over these notes, agent with an MCP tool | LangGraph (Python), MCP, Chroma |
| [`17_llm_observability`](17_llm_observability/README.md) | Traces, tokens, cost, quality tests | OpenLIT, OpenTelemetry |

## Not covered

- Deep learning and GPU training practice
- A survey of model families: may become a separate repo
- Full Kubeflow platform (notebooks, dashboard, Katib): heavy for a laptop
- Paid or account-bound products, apart from the optional cloud stage
- Service mesh, Vault, chaos testing: platform topics

## Licences

- Grafana and k6 are AGPL-3.0: fine to use unmodified; read the licence before modifying and offering them as a service
- LiteLLM is MIT apart from its `enterprise/` folder, which is not used here
- Ollama is MIT, but each model has its own licence: pick an Apache-2.0 model
- OpenTofu is used instead of Terraform, whose licence is no longer open source
- Docker Engine is open source; Docker Desktop has its own terms. Colima is an open-source option on macOS
- GitHub Actions is a hosted service, not an open-source tool

## Reading

- [Google Machine Learning Crash Course](https://developers.google.com/machine-learning/crash-course)
- [MLOps Zoomcamp syllabus](https://github.com/DataTalksClub/mlops-zoomcamp)
- [MLflow model registry workflows](https://mlflow.org/docs/latest/ml/model-registry/workflow.html)
