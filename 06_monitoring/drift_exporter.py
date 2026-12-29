"""Publish the model layer as metrics, so Grafana can chart it next to the service metrics.

Reads data/prod_log.csv (written by traffic.py) with the checks from drift.py.
Run: python 06_monitoring/drift_exporter.py   (from the repo root)
"""

import time

import pandas as pd
from prometheus_client import Gauge, start_http_server

import drift

PSI = Gauge("model_psi", "PSI of an input against the reference period", ["feature"])
MAE = Gauge("model_mae", "Mean absolute error over the latest production log")
BASELINE = Gauge("model_mae_baseline", "Error measured while things were fine")


def update() -> None:
    raw = pd.read_csv(drift.RAW, parse_dates=["dteday"])
    reference = raw[raw["dteday"].between(*drift.REFERENCE)]
    log = pd.read_csv(drift.PROD_LOG)
    for column in drift.DRIFT_COLUMNS:
        PSI.labels(column).set(drift.psi(reference[column], log[column]))
    MAE.set((log["prediction"] - log["actual"]).abs().mean())
    BASELINE.set(drift.BASELINE_MAE)


if __name__ == "__main__":
    start_http_server(8001, addr="127.0.0.1")
    while True:
        if drift.PROD_LOG.exists():
            update()
        time.sleep(5)
