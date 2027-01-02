"""Self-check for the Helm chart. Needs the `helm` command, but no cluster: it only renders the templates."""

import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

CHART = Path(__file__).parent / "chart"

pytestmark = pytest.mark.skipif(shutil.which("helm") is None, reason="helm is not installed")


def render(*settings: str) -> list[dict]:
    """What `helm template` makes of the chart, as a list of Kubernetes objects."""
    args = [item for s in settings for item in ("--set", s)]
    out = subprocess.run(["helm", "template", "bike", str(CHART), *args], capture_output=True, text=True, check=True)
    return [doc for doc in yaml.safe_load_all(out.stdout) if doc]


def find(docs: list[dict], kind: str, name: str):
    return next((d for d in docs if d["kind"] == kind and d["metadata"]["name"] == name), None)


def api_container() -> dict:
    deployment = find(render(), "Deployment", "bike-api")
    return deployment["spec"]["template"]["spec"]["containers"][0]


def test_chart_is_valid():
    subprocess.run(["helm", "lint", str(CHART)], check=True, capture_output=True)


def test_resources():
    resources = api_container()["resources"]
    assert resources["requests"] == {"cpu": "100m", "memory": "256Mi"}
    assert resources["limits"]["memory"] == "512Mi"
    assert "cpu" not in resources["limits"]


def test_replicas_only_without_autoscaler():
    assert find(render(), "Deployment", "bike-api")["spec"]["replicas"] == 2
    assert "replicas" not in find(render("autoscaling.enabled=true"), "Deployment", "bike-api")["spec"]


def test_readiness_probe():
    probe = api_container()["readinessProbe"]
    assert probe["httpGet"] == {"path": "/health", "port": 8000}
    assert probe["initialDelaySeconds"] == 5 and probe["periodSeconds"] == 5


def test_liveness_probe_waits_longer_than_readiness():
    container = api_container()
    live, ready = container["livenessProbe"], container["readinessProbe"]
    assert live["httpGet"] == {"path": "/health", "port": 8000}
    assert live["initialDelaySeconds"] > ready["initialDelaySeconds"]
    assert live["failureThreshold"] == 3


def test_no_autoscaler_by_default():
    assert find(render(), "HorizontalPodAutoscaler", "bike-api") is None


def test_autoscaler():
    hpa = find(render("autoscaling.enabled=true", "autoscaling.maxReplicas=8"), "HorizontalPodAutoscaler", "bike-api")
    assert hpa["apiVersion"] == "autoscaling/v2"
    spec = hpa["spec"]
    assert spec["scaleTargetRef"] == {"apiVersion": "apps/v1", "kind": "Deployment", "name": "bike-api"}
    assert (spec["minReplicas"], spec["maxReplicas"]) == (1, 8)
    assert spec["metrics"] == [
        {"type": "Resource", "resource": {"name": "cpu", "target": {"type": "Utilization", "averageUtilization": 60}}}
    ]


def test_service_points_at_the_api_pods():
    docs = render()
    service = find(docs, "Service", "bike-api")
    pod_labels = find(docs, "Deployment", "bike-api")["spec"]["template"]["metadata"]["labels"]
    assert all(pod_labels[k] == v for k, v in service["spec"]["selector"].items())


def test_mlflow_keeps_its_data_on_a_volume():
    docs = render()
    deployment = find(docs, "Deployment", "bike-mlflow")
    assert deployment["spec"]["replicas"] == 1 and deployment["spec"]["strategy"]["type"] == "Recreate"
    assert find(docs, "PersistentVolumeClaim", "bike-mlflow-data")
