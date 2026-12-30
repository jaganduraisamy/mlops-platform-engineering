"""Stage 08, optional: send data quality and drift numbers to Marquez as OpenLineage facets.

Marquez does not measure data. It stores what a job reports. A **facet** is a named block of extra
metadata attached to a dataset in an event. This script measures the clean data (as Great Expectations
did in stage 02 and PSI did in stage 06) and reports the result, so the numbers sit next to the lineage.

Run (project venv, Marquez up):  python 08_governance/openlineage/quality_facets.py
"""

import json
import os
import sys
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parents[2]
CLEAN = ROOT / "data" / "clean" / "hour.csv"
PROD_LOG = ROOT / "data" / "prod_log.csv"
URL = os.environ.get("OPENLINEAGE_URL", "http://localhost:5050")
NAMESPACE = "bike-mlops"  # the namespace of the jobs, as set for Airflow
JOB = "bike_demand_lineage.quality"
PRODUCER = "https://github.com/mlops-platform-engineering/stage-08"  # says who sent it: any URL
SPEC = "https://openlineage.io/spec/facets/1-0-0/"


def facet(kind: str, **fields) -> dict:
    """Every facet carries who produced it and which schema describes it."""
    return {"_producer": PRODUCER, "_schemaURL": f"{SPEC}{kind}.json#/$defs/{kind}", **fields}


def schema_facet(df: pd.DataFrame) -> dict:
    fields = [{"name": name, "type": str(dtype)} for name, dtype in df.dtypes.items()]
    return {
        "_producer": PRODUCER,
        "_schemaURL": "https://openlineage.io/spec/facets/1-1-0/SchemaDatasetFacet.json#/$defs/SchemaDatasetFacet",
        "fields": fields,
    }


def quality_metrics(df: pd.DataFrame) -> dict:
    """Row count and, per numeric column, the counts and range: the standard 'data quality metrics' facet."""
    columns = {
        name: {
            "nullCount": int(df[name].isna().sum()),
            "distinctCount": int(df[name].nunique()),
            "count": int(df[name].count()),
            "min": float(df[name].min()),
            "max": float(df[name].max()),
            "sum": float(df[name].sum()),
        }
        for name in df.select_dtypes("number").columns
    }
    return facet("DataQualityMetricsInputDatasetFacet", rowCount=len(df), columnMetrics=columns)


def assertions(rules: list[str], failed: list[str]) -> dict:
    """One entry per rule, 'type:column' as in stage 02, passed or not: the 'data quality assertions' facet."""
    entries = []
    for rule in rules:
        kind, column = rule.split(":")
        entries.append({"assertion": kind, "column": column, "success": rule not in failed})
    return facet("DataQualityAssertionsDatasetFacet", assertions=entries)


def drift_facet(psi_by_column: dict[str, float], threshold: float = 0.25) -> dict:
    """There is no standard drift facet, so this one is custom (the name is ours, prefixed)."""
    return {
        "_producer": PRODUCER,
        "_schemaURL": f"{PRODUCER}/facets/DriftFacet.json",
        "psi": {name: round(value, 4) for name, value in psi_by_column.items()},
        "drifted": [name for name, value in psi_by_column.items() if value > threshold],
        "threshold": threshold,
    }


def dataset(path: Path, facets: dict | None = None, input_facets: dict | None = None) -> dict:
    # namespace "file" and the full path are how Airflow names the same file, so the graph connects.
    return {"namespace": "file", "name": str(path), "facets": facets or {}, "inputFacets": input_facets or {}}


def run_event(inputs: list[dict], now: datetime | None = None) -> dict:
    return {
        "eventType": "COMPLETE",
        "eventTime": (now or datetime.now(timezone.utc)).isoformat(),
        "run": {"runId": str(uuid.uuid4())},
        "job": {"namespace": NAMESPACE, "name": JOB},
        "inputs": inputs,
        "outputs": [],
        "producer": PRODUCER,
        "schemaURL": "https://openlineage.io/spec/2-0-2/OpenLineage.json#/$defs/RunEvent",
    }


def send(event: dict, url: str = URL) -> int:
    request = urllib.request.Request(
        f"{url}/api/v1/lineage", data=json.dumps(event).encode(), headers={"Content-Type": "application/json"}
    )
    return urllib.request.urlopen(request, timeout=10).status


def main() -> None:
    sys.path.insert(0, str(ROOT / "02_data"))
    import validate as va  # Great Expectations, the stage 02 rules

    df = pd.read_csv(CLEAN)
    failed = va.failures(df)
    rules = [f"{e.expectation_type}:{e.column}" for e in va.expectations()]
    inputs = [
        dataset(
            CLEAN,
            facets={"schema": schema_facet(df)},
            input_facets={"dataQualityMetrics": quality_metrics(df), "dataQualityAssertions": assertions(rules, failed)},
        )
    ]

    if PROD_LOG.exists():  # from stage 06: needs traffic.py to have run
        sys.path.insert(0, str(ROOT / "06_monitoring"))
        import drift as dr

        raw = pd.read_csv(dr.RAW, parse_dates=["dteday"])
        reference = raw[(raw["dteday"] >= dr.REFERENCE[0]) & (raw["dteday"] <= dr.REFERENCE[1])]
        log = pd.read_csv(PROD_LOG, parse_dates=["dteday"])
        psi = {name: dr.psi(reference[name], log[name]) for name in dr.DRIFT_COLUMNS}
        inputs.append(dataset(PROD_LOG, input_facets={"bike_drift": drift_facet(psi)}))
        print("drift (PSI):", {name: round(value, 3) for name, value in psi.items()})

    print(f"{len(df)} rows, rules failed: {failed or 'none'}")
    print("sent, status", send(run_event(inputs)))


if __name__ == "__main__":
    main()
